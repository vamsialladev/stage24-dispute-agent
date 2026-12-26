"""Stage 24 over HTTP: every rule holds in the server, whatever a page shows."""

from __future__ import annotations

import http.client
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from helpers import copy_db

from meridian.core.approvals import Identity
from meridian.stages import s24_pipeline, shared
from meridian.stages.s24_drills import bank_record
from meridian.web import server

API = "/api/v1/stage24"
A1, R1, R2, OP, RISK, H1, PM = ("u-analyst-1", "u-reviewer-1", "u-reviewer-2", "u-operator-1", "u-risk-1", "u-hosp-1",
                                "u-product-1")


class Client:
    def __init__(self, s):
        self.port, self.desk = s.server_address[1], s.RequestHandlerClass.app.desk

    def raw(self, method, path, body=None, headers=None):
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            con.request(method, path, body, headers or {})
            r = con.getresponse()
            return r.status, r.read().decode("utf-8"), dict(r.getheaders())
        finally:
            con.close()

    def get(self, path, user):
        s, text, _ = self.raw("GET", API + path, headers={"X-Meridian-User": user})
        return s, json.loads(text)

    def post(self, path, user, **body):
        s, text, _ = self.raw("POST", API + path, json.dumps(body),
                              {"X-Meridian-User": user, "Content-Type": "application/json"})
        return s, json.loads(text)

    def page(self, path, user):
        return self.raw("GET", path, headers={"Cookie": f"persona={user}"})

    def request(self, case):
        return self.get(f"/cases/{case}", A1)[1]["request"]

    def approve(self, case, user, **changed):
        v = self.get(f"/cases/{case}", A1)[1]
        q = v["request"]
        return self.post(f"/cases/{case}/approve", user, **{
            "action_key": q["action_key"], "payload_hash": q["payload_hash"],
            "evidence_hash": v["evidence_hash"], "reason": "Checked the bank",
            "checked": True, **changed})

    def execute(self, case, user=A1, **changed):
        q = self.request(case)
        return self.post(f"/cases/{case}/execute", user, **{
            "action_key": q["action_key"], "amount_minor": q["payload"]["amount_minor"],
            "account_ref": q["payload"]["account_ref"], **changed})


def running(db):
    s = server.make_server(db)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def stop(s):
    s.shutdown()
    s.server_close()
    s.RequestHandlerClass.app.desk.provider.close()
    s.RequestHandlerClass.app.db.close()


@pytest.fixture
def api(demo_run, tmp_path):
    """The start of a working day: disputes have arrived, agents are registered, nobody has started."""
    db = copy_db(demo_run[2], tmp_path / "day.db")
    s24_pipeline.fresh(db)
    s = running(db)
    c = Client(s)
    assert c.post("/agents/AGT-240001/delegate", A1, hours=48)[0] == 201
    yield c
    stop(s)


@pytest.fixture
def played(demo24_run, tmp_path, monkeypatch):
    """After the demo, with its reports."""
    monkeypatch.setenv("MERIDIAN_OUT", str(demo24_run[1]))
    s = running(copy_db(demo24_run[2], tmp_path / "played.db"))
    yield Client(s)
    stop(s)


@pytest.fixture
def case(api):
    c = next(x["case_id"] for x in api.get("/cases", A1)[1]["cases"]
             if x["reason"] == "no_settlement_found" and x["value_minor"] < 100000)
    assert api.post(f"/cases/{c}/start", A1)[0] == 201
    return c


def test_refund_over_http_from_start_to_replay(api, case):
    s, body = api.execute(case)
    assert s == 403 and body["error"]["code"] and "Await human approval" in body["error"]["message"]
    assert api.approve(case, A1)[0] == 403  # the person who asked may not approve
    assert api.approve(case, R1)[0] == 201 and api.approve(case, R1)[0] == 200
    s, first = api.execute(case)
    assert s == 201 and first["state"] == "settled" and not first["replayed"]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda _: api.execute(case), range(16)))
    assert {s for s, _ in got} == {200} and {b["receipt_id"] for _, b in got} == {first["receipt_id"]}
    assert api.desk.provider.refund_calls == 1
    s, body = api.execute(case, amount_minor=1)
    assert s == 409 and body["error"]["code"] == "action_key_conflict"


def test_first_execution_raced_over_http_pays_once(api, case):
    api.approve(case, R1)
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda _: api.execute(case), range(8)))
    assert sorted(s for s, _ in got) == [200] * 7 + [201]
    assert len({b["receipt_id"] for _, b in got}) == 1 and api.desk.provider.refund_calls == 1


def test_stage_24_status_codes(api, case):
    assert api.raw("GET", f"{API}/cases")[0] == 401
    assert api.get("/cases", "u-cust-1")[0] == 403
    assert api.get(f"/cases/{case}", H1)[0] == 403 and api.post(f"/cases/{case}/start", H1)[0] == 403
    assert api.get("/cases/CASE-999999", A1)[0] == 404 and api.get("/nothing", A1)[0] == 404
    assert api.approve(case, R1, payload_hash="0" * 64)[0] == 403  # stale
    assert api.approve(case, R1, checked=False)[0] == 400
    for path, body in ((f"/cases/{case}/execute", {}), (f"/cases/{case}/execute", {
            "action_key": f"refund:{case}", "amount_minor": "12", "account_ref": "x"}), (f"/cases/{case}/start", {
                "extra": 1}), ("/agents/AGT-240001/delegate", {"hours": 0}), ("/recover", {"force": True})):
        user = OP if path == "/recover" else A1
        assert api.post(path, user, **body)[0] == 400, (path, body)
    s, text, _ = api.raw("POST", f"{API}/cases/{case}/start", "{", {"X-Meridian-User": A1,
                                                                     "Content-Type": "application/json"})
    assert s == 400 and "Traceback" not in text
    assert api.desk.provider.refund_calls == 0


def test_expired_stale_and_suspended_are_403(api, case):
    api.approve(case, R1)
    assert api.post("/agents/AGT-240001/suspend", H1, reason="not mine to stop")[0] == 403
    assert api.post("/agents/AGT-240001/suspend", A1, reason="Something looks wrong")[0] == 201
    s, body = api.execute(case)
    assert s == 403 and "Suspended by owner" in body["error"]["message"]
    assert api.post("/agents/AGT-240001/reinstate", OP, reason="please let it work")[0] == 403
    assert api.post("/agents/AGT-240001/reinstate", RISK, reason="Reviewed, no fault")[0] == 201
    assert api.post("/simulate", OP, action="advance", hours=36)[0] == 200
    s, body = api.execute(case)
    assert s == 403 and "Approval expired" in body["error"]["message"]


def test_outage_over_http_pauses_writes_and_recovers(api, case):
    api.approve(case, R1)
    assert api.post("/simulate", A1, action="provider_down")[0] == 403
    api.post("/simulate", OP, action="provider_down")
    s, body = api.execute(case)
    assert s == 503 and body["error"]["code"] == "writes_paused"
    assert api.get("/cases?state=writes_paused", A1)[1]["count"] == 1
    assert api.get(f"/cases/{case}", A1)[0] == 200 and api.post("/recover", OP)[0] == 503
    api.post("/simulate", OP, action="provider_up")
    assert api.execute(case)[0] == 503 and api.post("/recover", A1)[0] == 403
    s, got = api.post("/recover", OP)
    assert s == 200 and got["sent_again"] == [case] and got["duplicate_effects"] == 0


def test_crash_after_payment_over_http_is_recorded_from_the_receipt(api, case):
    api.approve(case, R1)
    api.post("/simulate", OP, action="crash_after_payment")
    s, body = api.execute(case)
    assert s == 502 and "may have been paid" in body["error"]["message"]
    seen = api.get(f"/cases/{case}", A1)[1]
    assert seen["state"] == "refund_started" and seen["receipt"] is None
    api.post("/simulate", OP, action="provider_down")
    api.post("/simulate", OP, action="advance", hours=24)
    api.post("/simulate", OP, action="provider_up")
    s, got = api.post("/recover", OP)
    assert s == 200 and got["recovered_from_receipt"] == [case] and got["sent_again"] == []
    desk = api.desk
    assert api.get(f"/cases/{case}", A1)[1]["receipt"]["source"] == "receipt_after_crash"
    assert api.execute(case)[0] == 200 and len(desk.provider.receipts("t-fins")) == 1


def test_allowance_over_http(api, case):
    api.approve(case, R1)
    api.post("/simulate", OP, action="use_up_allowance")
    s, body = api.execute(case)
    assert s == 403 and "Budget exceeded" in body["error"]["message"] and api.desk.provider.refund_calls == 0


def test_agents_page_loads_after_the_allowance_is_used_up(api, case):
    api.post("/simulate", OP, action="use_up_allowance")
    s, html, _ = api.page("/agents/registry", OP)
    assert s == 200 and "Loyalty reader" not in html  # and it lists this division's agents only
    assert api.get("/metrics", OP)[0] == 200


def test_metrics_and_agents_stay_in_their_division(played):
    a, h = (played.get("/metrics", u)[1] for u in (OP, H1))
    assert a["started"] == 53 and h["started"] == 8
    assert {x["tenant"] for x in played.get("/agents", H1)[1]["agents"]} == {"t-hosp"}
    assert played.get("/business-case", H1)[0] == 403


@pytest.mark.parametrize("tenant", ["t-hosp", "t-group"])
def test_an_operator_of_another_division_cannot_recover_or_use_the_switches(api, monkeypatch, tenant):
    outsider = Identity("u-operator-9", "Operator elsewhere", "operator", tenant)
    everyone = {**shared.identities(), outsider.user_id: outsider}
    monkeypatch.setattr(shared, "identities", lambda: everyone)
    desk = api.desk
    desk.provider.switch(False)

    def state():
        return (desk.provider.available, desk.clock.now(), desk.fault, desk.registry.agent("AGT-240001")["spent_minor"],
                [tuple(r) for r in desk.db.rows("SELECT * FROM agent_events ORDER BY rowid")])

    before = state()
    for body in ({"action": "provider_up"}, {"action": "provider_down"}, {"action": "advance", "hours": 72},
                 {"action": "use_up_allowance"}, {"action": "crash_after_payment"}):
        assert api.post("/simulate", outsider.user_id, **body)[0] == 403
    assert api.post("/recover", outsider.user_id)[0] == 403
    assert state() == before
    assert api.post("/simulate", OP, action="provider_up")[0] == 200  # the division's own operator still can
    assert api.post("/recover", OP)[0] == 200


def test_business_case_variant_over_http(played):
    base = played.get("/business-case", PM)[1]
    s, v = played.post("/scenarios", PM, changes={"monthly_disputes": 600})
    assert s == 201 and v["parent_id"] == base["scenario_id"] and v["options"]["agent_drafts"]["monthly_gain_minor"] < 0
    assert played.get("/business-case", PM)[1] == base
    assert played.post("/scenarios", PM, changes={})[0] == 200
    for bad in ({"monthly_disputes": -1}, {"monthly_disputes": 1.5}, {"secret": 1}, {"reviewer_miss_bp": 10001}):
        assert played.post("/scenarios", PM, changes=bad)[0] == 400
    s, text, h = played.page(f"/agents/business-case.csv?scenario={v['scenario_id']}", PM)
    assert s == 200 and text.count("\n") == 5 and "attachment" in h["Content-Disposition"]
    assert played.page("/agents/business-case?scenario=SCN-NOPE", PM)[0] in (400, 404)


def test_agent_pages_load_for_the_right_person(played):
    pages = ("/agents", "/agents/queue", "/agents/registry", "/agents/recovery", "/agents/business-case",
             "/agents/case/CASE-000002")
    for path in pages:
        for user in (A1, R1, OP, RISK, PM):
            s, text, _ = played.page(path, user)
            assert s == 200 and "Fictional company, synthetic data" in text, (path, user)
        assert played.page(path, "u-cust-1")[0] == 403
    assert played.page("/agents/queue", H1)[0] == 200 and played.page("/agents/registry", H1)[0] == 200
    for path in ("/agents", "/agents/recovery", "/agents/business-case", "/agents/case/CASE-000002"):
        assert played.page(path, H1)[0] == 403
    assert played.page("/agents/nothing", OP)[0] == 404
    assert "CASE-240" in played.page("/agents/queue", H1)[1] and "CASE-000" not in played.page("/agents/queue", H1)[1]


def test_persona_switch_lands_on_a_page_that_person_may_open(played):
    for user, extra, want in ((OP, "", "/agents/queue"), (H1, "", "/agents/queue"), (R1, "", "/agents"),
                              (R1, "&next=/agents/queue", "/agents/queue"), (R1, "&next=//evil.test", "/agents")):
        s, _, h = played.raw("POST", "/session", f"user_id={user}{extra}",
                             {"Content-Type": "application/x-www-form-urlencoded"})
        assert s == 303 and h["Location"] == want
        assert played.page(want, user)[0] == 200


def test_text_from_a_person_is_escaped_on_the_page(api, case):
    api.post(f"/cases/{case}/decline", R1, action_key=f"refund:{case}", reason="<script>alert(1)</script> no")
    page = api.page(f"/agents/case/{case}", R1)[1]
    assert "<script>alert" not in page and "&lt;script&gt;" in page


def test_drafting_only_over_http(api, case):
    """The agent proposes, a person approves, and a person sends it on the provider's screen."""
    mode = "/agents/AGT-240001/mode"
    assert api.post(mode, OP, mode="drafts_only", reason="Before the pilot")[1]["mode"] == "drafts_only"
    assert api.post(mode, OP, mode="may_send", reason="Let it send")[0] == 403
    assert api.post(mode, RISK, mode="autonomous", reason="Let it go")[0] == 400
    key = {"action_key": f"refund:{case}"}
    s, body = api.post(f"/cases/{case}/take", A1, **key)
    assert s == 403 and "Await human approval" in body["error"]["message"]
    api.approve(case, R1)
    s, body = api.execute(case)
    assert s == 403 and "This agent only drafts" in body["error"]["message"] and api.desk.provider.refund_calls == 0
    assert api.post("/simulate", A1, action="provider_screen", case_id=case)[0] == 409  # say it first, then send
    assert api.post(f"/cases/{case}/take", A1, **key)[0] == 201 and api.post(f"/cases/{case}/take", OP, **key)[0] == 409
    assert api.post(f"/cases/{case}/confirm", A1, **key)[0] == 409  # nothing at the provider yet
    assert api.post("/simulate", A1, action="provider_screen", case_id=case)[0] == 200
    s, got = api.post(f"/cases/{case}/confirm", A1, **key)
    assert s == 201 and got["source"] == "sent_by_hand" and api.post(f"/cases/{case}/confirm", A1, **key)[0] == 200
    assert api.post(f"/cases/{case}/take", H1, **key)[0] == 403 and len(api.desk.provider.receipts("t-fins")) == 1


def test_give_back_over_http(api, case):
    api.approve(case, R1)
    key = {"action_key": f"refund:{case}"}
    api.post(f"/cases/{case}/take", A1, **key)
    assert api.post(f"/cases/{case}/give-back", A1, **key)[0] == 400  # a reason is needed
    s, got = api.post(f"/cases/{case}/give-back", A1, **key, reason="Called away")
    assert s == 201 and got["state"] == "approved" and api.execute(case)[0] == 201


def test_records_that_change_end_the_approval_over_http(api, case):
    old = api.get(f"/cases/{case}", A1)[1]["evidence_hash"]
    api.approve(case, R1)
    bank_record(api.desk, case, "B", 100, payee=api.get(f"/cases/{case}", A1)[1]["settlements"]["payment"]["payee"])
    s, body = api.execute(case)
    assert s == 403 and "records changed after the approval" in body["error"]["message"]
    assert "no longer counts" in api.page(f"/agents/case/{case}", R2)[1]
    assert api.approve(case, R2, evidence_hash=old)[0] == 403
    assert api.approve(case, R2)[0] == 201 and api.execute(case)[0] == 201


def test_daily_limit_over_http(api, monkeypatch):
    """Real cases against this test's own limit of $5,000. People are warned at 80%. The refund that would pass the
    limit waits, and a person may send it. The setting is read again for each refund, so a new value counts at once."""
    monkeypatch.setenv("MERIDIAN_DAILY_REFUND_LIMIT", "5000")
    monkeypatch.setenv("MERIDIAN_DAILY_REFUND_ALERT_PERCENT", "80")
    cases = sorted((c for c in api.get("/cases", A1)[1]["cases"] if c["reason"] == "no_settlement_found"),
                   key=lambda c: -c["value_minor"])
    paid = 0
    for c in cases:
        assert api.post(f"/cases/{c['case_id']}/start", A1)[0] == 201
        assert api.approve(c["case_id"], R1)[0] == 201
        if c["high_value"]:
            assert api.approve(c["case_id"], RISK)[0] == 201
        s, body = api.execute(c["case_id"])
        if paid + c["value_minor"] > 500000:
            assert s == 403 and "Daily refund limit reached" in body["error"]["message"]
            break
        assert s == 201
        paid += c["value_minor"]
        assert ("close to the limit" in api.page("/agents/queue", A1)[1]) == (paid >= 400000)
        assert ("Close to the limit" in api.page("/agents/registry", A1)[1]) == (paid >= 400000)
    else:
        raise AssertionError("the limit was never reached")
    assert sum(r["amount_minor"] for r in api.desk.provider.receipts("t-fins")) == paid
    page = api.page(f"/agents/case/{c['case_id']}", A1)[1]
    assert "The daily limit stops the agent" in page and paid >= 400000
    monkeypatch.setenv("MERIDIAN_DAILY_REFUND_LIMIT", "9000")
    assert api.execute(c["case_id"])[0] == 201
