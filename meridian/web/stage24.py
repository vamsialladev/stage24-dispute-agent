"""Routes: `/api/v1/stage24/...` and the pages under `/agents`. The rules live in the desk."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

from meridian import paths
from meridian.core import evidence, scenario
from meridian.core.approvals import Identity, require_role, require_tenant
from meridian.stages import s24_business_case, s24_metrics, s24_pipeline
from meridian.stages.s24_config import DISPUTE_AGENT, config
from meridian.stages.s24_desk import READERS, SimulatedCrash
from meridian.stages.s24_recovery import recover
from meridian.stages.shared import InvalidRequest, NotFound

if TYPE_CHECKING:
    from meridian.web.server import App

CASE = r"(CASE-\d{6})"
AGENT = r"(AGT-\d{6})"
OWNER_TENANT = config()["tenant"]
ON_A_CASE = "start|approve|decline|appeal|revise|execute|take|confirm|give-back"
PAGES = ("/agents", "/agents/queue", "/agents/registry", "/agents/recovery", "/agents/business-case")
BODIES = {"start": ((), ("agent_id",)),
          "approve": (("action_key", "payload_hash", "evidence_hash", "reason", "checked"), ()),
          "take": (("action_key",), ()), "confirm": (("action_key",), ()), "give-back": (("action_key", "reason"), ()),
          "mode": (("mode", "reason"), ()),
          "decline": (("action_key", "reason"), ()), "appeal": (("reason",), ()),
          "revise": (("action_key", "amount_minor", "reason"), ()),
          "execute": (("action_key", "amount_minor", "account_ref"), ("currency",)),
          "suspend": (("reason",), ()), "reinstate": (("reason",), ()), "retire": (("reason",), ()),
          "delegate": (("hours",), ())}
TEXT = ("action_key", "payload_hash", "evidence_hash", "mode", "reason", "account_ref", "currency", "agent_id")


def report(name: str, folder: str = "reports") -> Any:
    path = (paths.reports(24) if folder == "reports" else paths.exports(24)) / f"{name}.json"
    if not path.exists():
        raise NotFound("The Stage 24 reports are missing. Run `python -m meridian demo` first.")
    return json.loads(path.read_text(encoding="utf-8"))


def fields(body: dict[str, Any], action: str) -> dict[str, Any]:
    need, extra = BODIES[action]
    missing = [k for k in need if k not in body]
    unknown = sorted(set(body) - set(need) - set(extra))
    if missing or unknown:
        raise InvalidRequest("; ".join([f"missing {k}" for k in missing] + [f"unknown field {k}" for k in unknown]))
    for k in TEXT:
        if k in body and (not isinstance(body[k], str) or not 1 <= len(body[k]) <= 600):
            raise InvalidRequest(f"{k} must be text")
    return body


def money_pages(who: Identity) -> None:
    require_role(who, *READERS)
    require_tenant(who, OWNER_TENANT)


def own_operator(who: Identity) -> None:
    """The role alone is not enough: the provider, the clock and the allowance here belong to one division."""
    require_role(who, "operator")
    require_tenant(who, OWNER_TENANT)


def stored_scenario(app: App, scenario_id: str | None) -> dict[str, Any]:
    s = s24_business_case.store_scenario(app.db)
    if scenario_id is None or scenario_id == s["scenario_id"]:
        return s
    x = scenario.get(app.db, scenario_id)
    if x["parent_id"] != s["scenario_id"]:
        raise scenario.ScenarioError("that scenario belongs to another plan")
    return x


def compared(app: App, scenario_id: str | None) -> dict[str, Any]:
    s = stored_scenario(app, scenario_id)
    return {"scenario_id": s["scenario_id"], "parent_id": s["parent_id"], "assumptions": s["assumptions"],
            **s24_business_case.what_if(s["assumptions"]), "label": s24_business_case.LABEL}


def new_scenario(app: App, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    if set(body) != {"changes"} or not isinstance(body["changes"], dict):
        raise InvalidRequest("send changes as an object")
    base = stored_scenario(app, None)
    ranges = config()["business_case"]["ranges"]
    changes = {}
    for k, v in body["changes"].items():
        v = int(v) if isinstance(v, float) and v.is_integer() else v
        if k not in ranges:
            raise InvalidRequest(f"{k} cannot be changed here")
        if type(v) is not int or not 0 <= v <= (10000 if k.endswith("_bp") else 10_000_000):
            raise InvalidRequest(f"{k} must be a whole number of units, zero or more")
        if v != base["assumptions"][k]:
            changes[k] = v
    if not changes:
        return 200, compared(app, None)
    s = scenario.variant(app.db, base["scenario_id"], changes, app.desk.clock.now())
    return 201, compared(app, s["scenario_id"])


def _crash(point: str) -> None:
    """The next refund is paid, and then our worker dies before it can write that down."""
    if point == "after_provider":
        raise SimulatedCrash(point)


def simulate(app: App, who: Identity, body: dict[str, Any]) -> dict[str, Any]:
    """The demo's switches. A real provider has none of these."""
    desk, action = app.desk, body.get("action")
    if action == "provider_screen" and set(body) == {"action", "case_id"} and isinstance(body["case_id"], str):
        s24_pipeline.key_at_provider(desk, who, body["case_id"])  # whoever is sending this refund by hand
        return {"action": action, "provider_up": desk.provider.available, "now": desk.clock.now()}
    own_operator(who)
    if action in ("provider_down", "provider_up") and set(body) == {"action"}:
        desk.provider.switch(action == "provider_up")
    elif action == "advance" and set(body) == {"action", "hours"} and type(body["hours"]) is int \
            and 1 <= body["hours"] <= 72:
        desk.clock.tick(body["hours"] * 60)
        desk.registry.log(who.tenant, "simulated_time", who.user_id, {"hours": body["hours"]})
    elif action == "use_up_allowance" and set(body) == {"action"}:
        a = desk.registry.agent(DISPUTE_AGENT)
        left = max(0, a["monthly_allowance_minor"] - a["spent_minor"])
        desk.registry.charge(a, None, "simulated_spend", desk.registry.tick(), left)
    elif action == "crash_after_payment" and set(body) == {"action"}:
        desk.fault = _crash
    else:
        raise InvalidRequest("action must be provider_down, provider_up, use_up_allowance, crash_after_payment, "
                             "provider_screen with a case_id, or advance with 1 to 72 hours")
    return {"action": action, "provider_up": desk.provider.available, "now": desk.clock.now()}


def api(app: App, method: str, path: str, query: dict[str, str], body: dict[str, Any], who: Identity) \
        -> tuple[int, dict[str, Any]]:
    desk = app.desk
    if method == "GET":
        if path == "/cases":
            rows = [c for c in desk.list(who) if query.get("state") in (None, c["state"])]
            return 200, {"cases": rows, "count": len(rows), "writes_paused": desk.writes_paused(who.tenant)}
        if m := re.fullmatch(f"/cases/{CASE}", path):
            return 200, desk.view(who, m[1])
        if path == "/agents":
            require_role(who, *READERS)
            return 200, {"agents": desk.registry.agents(who.tenant)}
        if path == "/metrics":
            return 200, s24_metrics.workflow(desk, who)
        if path == "/business-case":
            money_pages(who)
            return 200, compared(app, query.get("scenario"))
    if method == "POST":
        with app.write_lock:
            if m := re.fullmatch(f"/cases/{CASE}/({ON_A_CASE})", path):
                out = getattr(desk, m[2].replace("-", "_"))(who, m[1], **fields(body, m[2]))
                return 200 if out["replayed"] else 201, out
            if m := re.fullmatch(f"/agents/{AGENT}/(suspend|reinstate|retire|delegate|mode)", path):
                act = desk.registry.set_mode if m[2] == "mode" else getattr(desk.registry, m[2])
                return 201, act(who, m[1], **fields(body, m[2]))
            if path == "/recover":
                if body:
                    raise InvalidRequest("recover takes no fields")
                own_operator(who)
                return 200, recover(desk, who)
            if path == "/simulate":
                return 200, simulate(app, who, body)
            if path == "/scenarios":
                money_pages(who)
                return new_scenario(app, body)
    raise NotFound("no such address")


def page(app: App, path: str, query: dict[str, str], who: Identity) -> str:
    desk, site = app.desk, app.agent_site
    require_role(who, *READERS)
    if m := re.fullmatch(f"/agents/case/{CASE}", path):
        return site.case(desk.view(who, m[1]), who)
    if path == "/agents/queue":
        return site.queue(desk.list(who), s24_metrics.workflow(desk, who), desk.writes_paused(who.tenant),
                          desk.provider.available, who,
                          [s for s in s24_metrics.spending(desk)["agents"]
                           if s["tenant"] == who.tenant and s["daily_limit_alert"]])
    if path not in PAGES:
        raise NotFound("There is no page at this address.")
    if path == "/agents/registry":
        mine = desk.registry.agents(who.tenant)
        ids = {a["agent_id"] for a in mine}
        return site.registry(mine, [r for r in s24_metrics.permissions(desk) if r["agent_id"] in ids],
                             s24_metrics.people_permissions(),
                             [s for s in s24_metrics.spending(desk)["agents"] if s["agent_id"] in ids], who)
    money_pages(who)
    if path == "/agents/recovery":
        return site.recovery(report("recovery_timeline"), report("recovery_drills"), report("acceptance"),
                             report("scenarios_observed"), who)
    if path == "/agents/business-case":
        saved = report("business_case")
        if "scenario" in query and query["scenario"] != saved["scenario_id"]:
            s = stored_scenario(app, query["scenario"])
            return site.business_case(saved, compared(app, s["scenario_id"]), s, who)
        return site.business_case(saved, who=who)
    now = desk.clock.now()
    ds = report("decisions", "exports")["records"]
    stale = frozenset(e["evidence_id"] for e in evidence.all_records(app.db, "EV-24")
                      if not evidence.is_current(e, now))
    return site.home(ds, report("workflow_metrics"), report("business_case"), who, stale)
