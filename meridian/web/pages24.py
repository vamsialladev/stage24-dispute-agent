"""Pages for the dispute agent. `static=True` leaves out every form."""

from __future__ import annotations

from html import escape
from typing import Any

from meridian.core.approvals import Identity
from meridian.core.money import fmt
from meridian.stages.s24_config import config
from meridian.stages.s24_desk import CLOSED
from meridian.stages.s24_gate import WORDS
from meridian.stages.shared import customers, identities
from meridian.web.pages import Site, _months, _signed, esc, words

STATES = {"not_started": "Not started", "received": "Received", "identity_verified": "Identity checked",
          "investigated": "Records read", "policy_checked": "Policy looked up", "awaiting_approval": "Awaiting approval",
          "approved": "Approved, not sent", "refund_started": "Sent, answer unknown", "sending_by_hand": "Being sent by hand",
          "writes_paused": "Writes paused",
          "manual_exception": "Manual exception", "with_a_person": "With a person", "settled": "Refunded",
          "declined": "Declined"}
EVENTS = {"received": "Case received", "identity_verified": "Identity checked", "investigated": "Records read",
          "policy_checked": "Policy looked up", "refund_proposed": "Refund proposed", "handed_over": "Handed to a person",
          "refund_approved": "Approved", "refund_declined": "Declined", "appealed": "Customer appealed",
          "refused": "Refused", "refund_started": "Refund sent to the provider", "paused": "Writes paused",
          "refund_settled": "Refund recorded", "receipt_not_found": "No receipt found",
          "hand_send_started": "A person is sending it", "hand_send_given_back": "Given back, not sent"}
GROUPS = (("waiting", "Waiting for somebody"), ("awaiting_approval", "Awaiting approval"),
          ("writes_paused", "Writes paused"), ("manual_exception", "Manual exceptions"),
          ("with_a_person", "With a person"), ("done", "Finished"), ("", "All cases"))
REASONS = {"already_paid": "Customer says it was already paid", "no_settlement_found": "No settlement in the file",
           "analyst_decision": "An analyst found no settlement that fits", "score_uncertain": "Payee is unclear",
           "two_plausible_matches": "Two settlements fit equally well", "twin_payee_in_file": "Two payees look alike",
           "reversal_without_settlement": "Reversal with no original payment"}
STEP_NAMES = {"provider_answers": "The provider answers again", "claims_released": "Claims left by the crash released",
              "recorded_from_receipt": "Recorded from the provider's receipt", "writes_resumed": "Writes resumed",
              "sent_again": "Sent, once", "given_to_a_person": "Given to a person",
              "worker_crashed_after_the_provider_paid": "Our worker crashed after the provider had paid",
              "refund_while_the_provider_is_down": "Refund refused: the provider is down, so writes pause",
              "recovery_while_the_provider_is_down": "Recovery refused: the provider is still down",
              "needs_a_person": "Needs a person",
              "second_receipt_for_a_case": "The provider paid this case twice. The agent is suspended"}
OPTIONS = {"manual": "Manual, as today", "agent_drafts": "Agent drafts, a person approves and sends",
           "agent_sends": "Agent drafts and sends, a person approves", "full_autonomy": "Agent alone, nobody approves"}
WHAT_IF = (("monthly_disputes", "Disputes a month", 1, 1), ("manual_minutes_per_dispute", "Minutes per dispute by hand", 1, 1),
           ("review_minutes_with_agent", "Minutes to review one proposal", 1, 1),
           ("reviewer_miss_bp", "Wrong proposals a reviewer misses, %", 100, 0.1),
           ("manual_wrong_payment_bp", "Refunds that go wrong by hand, %", 100, 0.1),
           ("fixed_monthly_execute_minor", "Monthly cost of sending, $", 100, 1))
MONEY = "synthetic · projected"
SEEN = "synthetic · measured"


def when(ts: str) -> str:
    return ts.replace("T", " ").removesuffix(":00Z").rstrip("Z") + " UTC"


def codes(found: list[str]) -> str:
    return esc("; ".join(WORDS[c] for c in found))


def table(label: str, head: list[tuple[str, bool]], rows: str, caption: str = "", stack: bool = True,
          ident: str = "") -> str:
    cols = "".join(f'<th scope="col"{" class=num" if num else ""}>{escape(h)}</th>' for h, num in head)
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{esc(label)}">'
            f'<table{" id=" + ident if ident else ""}{" class=stack" if stack else ""}>'
            + (f"<caption>{caption}</caption>" if caption else "")
            + f"<thead><tr>{cols}</tr></thead><tbody>{rows}</tbody></table></div>")


def limit_text(s: dict[str, Any]) -> str:
    return (f'{fmt(s["refunded_today_minor"])} in this division. The agent stops at '
            f'{fmt(s["daily_refund_limit_minor"])}.')


class AgentSite(Site):
    brand = "Dispute agent"
    nav = (("home", "Decision"), ("queue", "Queue"), ("registry", "Agents"), ("recovery", "Recovery"),
           ("business-case", "Business case"))
    root = "/agents"
    home_path = "/agents/queue"

    def url(self, page: str) -> str:
        if self.static:
            return "index.html" if page == "home" else f"{page.replace('/', '-')}.html"
        return self.root if page == "home" else f"{self.root}/{page}"

    def notice(self) -> str:
        return ("Fictional company, synthetic data. No AI model is called: the agent's steps are ordinary code, the payment "
                "provider is simulated and no money moves. ") + (
            "This is a recorded example: it is read-only." if self.static
            else "Runs on this computer only. People are simulated.")

    # Forms ------------------------------------------------------------------------------------------------------

    def form(self, api: str, title: str, text: str, button: str, fields: str = "", here: str = "queue",
             done: str = "", replayed: str = "", quiet: bool = False) -> str:
        """Every form sends JSON and then offers the updated page. The static snapshot has none."""
        if self.static:
            return ""
        return (f'<form class="panel" data-api="/api/v1/stage24/{api}" data-kind="plain" data-done="{esc(done)}" '
                f'data-replayed="{esc(replayed)}"><h2>{esc(title)}</h2>{f"<p>{text}</p>" if text else ""}{fields}'
                f'<button type="submit"{" class=quiet" if quiet else ""}>{esc(button)}</button>'
                f'<p role="status" aria-live="polite"></p><p><a data-reload hidden href="{self.url(here)}">Show the updated '
                'page</a></p></form>')

    @staticmethod
    def reason_field(ident: str, label: str = "Reason (kept on record)") -> str:
        return (f'<label for="{ident}">{esc(label)}</label><textarea id="{ident}" name="reason" rows="2" minlength="5" '
                'maxlength="500" required></textarea><p></p>')

    @staticmethod
    def hidden(**fields: Any) -> str:
        return "".join(f'<input type="hidden" name="{k}" value="{esc(v)}"{" data-scale=1" if isinstance(v, int) else ""}>'
                       for k, v in fields.items())

    # Decision ----------------------------------------------------------------------------------------------------

    def home(self, ds: list[dict[str, Any]], m: dict[str, Any], b: dict[str, Any], who: Identity | None = None,
             stale: frozenset[str] = frozenset()) -> str:
        d, small = ds[0], ds[1]
        w, q, send = m["t-fins"], m["proposal_quality"], b["sending_step"]
        old = sorted(stale & {e for x in ds for e in x["evidence_ids"]})
        warning = (f'<p class="verdict"><strong>Some evidence is out of date.</strong> {esc(", ".join(old))} no longer '
                   "counts. Check the decision before you use it.</p>" if old else "")

        def options(x: dict[str, Any]) -> str:
            return "".join(f'<tr><th scope="row" class="wide">{esc(a["name"])}</th><td data-label="Decision">'
                           f'{"Recommended" if a["chosen"] else "Not recommended"}</td><td data-label="Why">{esc(a["reason"])}</td></tr>'
                           for a in x["alternatives"])
        head = [("Option", False), ("Decision", False), ("Why", False)]
        body = f"""<h1>May an agent send dispute refunds?</h1>
<p class="lead">Analysts in Financial Services work payment disputes by hand. An agent can read the case, look up the policy and propose a refund. A person approves every one.</p>
<div class="verdict"><strong>{esc(d['recommendation'])}</strong><p>{esc(d['rationale'])}</p></div>
{warning}<dl class="facts">
<div><dt>Second refunds</dt><dd>{w['duplicate_effects']}<small>after {m['replays']['sent']} repeated requests, a crash and a 24-hour outage</small></dd></div>
<div><dt>Wrong proposals</dt><dd>{q['wrong']} of {q['proposals']}<small>the payment had already settled in two parts</small></dd></div>
<div><dt>Agent drafts</dt><dd>{fmt(b['options']['agent_drafts']['monthly_gain_minor'], 0)}<small>a month, time and cash together</small></dd></div>
<div><dt>Agent also sends</dt><dd>+{fmt(send['monthly_gain_minor'], 0)}<small>a month, for {fmt(send['one_time_minor'], 0)} more to build</small></dd></div>
</dl>
<p class="label">First two: {SEEN}. Last two: {MONEY}</p>
<h2>Before the agent may send refunds</h2><ol>{"".join(f"<li>{esc(c)}.</li>" for c in d['conditions_for_sending'])}</ol>
<h2>What we considered</h2>{table("Options", head, options(d))}
<h2>Who disagreed</h2><p>{esc(d['dissent'])}</p>
<h2>What stops the agent</h2><p>{esc(d['rollback_trigger'])}</p>
<h2>What the customer sees</h2><p>{esc(d['customer_impact'])}</p>
<h2>Who decides</h2>
<dl class="pairs"><dt>Recommended by</dt><dd>{esc(d['recommender'])}</dd><dt>Status</dt><dd>{esc(d['approval_status'])}</dd><dt>To be decided by</dt><dd>{esc(d['approver'])}</dd><dt>Runs it</dt><dd>{esc(d['operator'])}</dd><dt>Handles appeals</dt><dd>{esc(d['appeal_owner'])}</dd><dt>Next review</dt><dd>{esc(d['review_date'])}</dd><dt>Evidence</dt><dd>{esc(', '.join(d['evidence_ids']))}</dd></dl>
<h2>{esc(small['question'])}</h2><p><strong>{esc(small['recommendation'])}</strong> {esc(small['rationale'])}</p>
{table("Small refunds", head, options(small))}<p>{esc(small['dissent'])}</p>"""
        return self.page("Decision", body, current="home", who=who)

    # Queue ---------------------------------------------------------------------------------------------------------

    def queue(self, rows: list[dict[str, Any]], w: dict[str, Any], paused: bool, provider_up: bool,
              who: Identity | None = None, near_limit: list[dict[str, Any]] | None = None) -> str:
        names = customers()
        out = ""
        for r in rows:
            group = ["done"] if r["state"] in CLOSED else ["waiting", r["state"]]
            why = r["why"]
            text = codes(why) if isinstance(why, list) else esc(
                {"provider_unavailable": "The provider is down", "agent_may_only_read": "This agent may only read"}.get(
                    why, REASONS.get(r["reason"], words(r["reason"]))))
            name = names[r["customer_id"]]["name"] if r["customer_id"] in names else r["customer_id"]
            out += (f'<tr data-group="{" ".join(group)}"><th scope="row" data-label="Case"><a href="'
                    f'{self.url("case/" + r["case_id"])}">{r["case_id"]}</a></th><td data-label="Customer">{esc(name)}</td>'
                    f'<td class="num" data-label="Amount">{fmt(r["value_minor"])}</td><td data-label="Why">{text}</td>'
                    f'<td data-label="Status">{STATES[r["state"]]}{" · two approvals" if r["high_value"] else ""}</td>'
                    f'<td data-label="Since">{when(r["updated_at"])}</td></tr>')
        opts = "".join(f'<option value="{k}">{v}</option>' for k, v in GROUPS)
        waiting = [r for r in rows if r["state"] not in CLOSED]
        state = ("<strong>Refunds are paused.</strong> The payment provider is down. Reading goes on from imported records. Nobody can check for second refunds until it is back."
                 if not provider_up else "<strong>Refunds are paused.</strong> The provider is back. An operator must run "
                 "recovery before anything is sent." if paused else "<strong>Refunds are open.</strong> The payment provider "
                 "answers.")
        head = [("Case", False), ("Customer", False), ("Amount", True), ("Why", False), ("Status", False), ("Since", False)]
        warn = "".join(f'<div class="verdict"><p><strong>Refunds today are close to the limit.</strong> {limit_text(s)}</p></div>'
                       for s in near_limit or [])
        body = f"""<h1>Paused queue</h1>
<p class="lead">{len(waiting)} of {len(rows)} cases wait for somebody, worth {fmt(sum(r['value_minor'] for r in waiting))}.</p>
<div class="verdict"><p>{state}</p></div>{warn}
<dl class="facts"><div><dt>Awaiting approval</dt><dd>{w['states'].get('awaiting_approval', 0)}</dd></div><div><dt>Writes paused</dt><dd>{w['states'].get('writes_paused', 0)}</dd></div><div><dt>Manual exceptions</dt><dd>{w['states'].get('manual_exception', 0)}</dd></div><div><dt>Refunded</dt><dd>{w['states'].get('settled', 0)}</dd></div></dl>
{self._operator(who, provider_up)}
<div class="inline"><div><label for="group">Show</label><select id="group" name="group" data-filter="#cases" data-empty="#none" data-count="#shown">{opts}</select></div><p class="small" role="status" aria-live="polite"><span id="shown">{len(rows)}</span> cases</p></div>
{table("Cases", head, out, ident="cases")}
<p id="none" hidden>No cases here. Choose another view.</p>"""
        return self.page("Queue", body, current="queue", who=who)

    def _operator(self, who: Identity | None, up: bool) -> str:
        if self.static or who is None or (who.role, who.tenant) != ("operator", config()["tenant"]):
            return ""
        switch = ("provider_down", "Take the provider down") if up else ("provider_up", "Bring the provider back")
        demo = "".join(self._switch(button, done, **fields) for button, done, fields in (
            (switch[1], "Done.", {"action": switch[0]}),
            ("Skip 24 hours", "It is 24 hours later.", {"action": "advance", "hours": 24}),
            ("Crash after the next payment", "Our worker will crash after the next payment.", {"action": "crash_after_payment"}),
            ("Use up the allowance", "The allowance is used up.", {"action": "use_up_allowance"})))
        return ('<div class="two">' + self.form(
            "recover", "Recover", "Looks for receipts first, then sends only what is still approved.", "Run recovery",
            done="Recovery finished.") + '<section class="panel"><h2>Demo controls</h2><p>They stand in for bad days. A real '
            f'service would not have them.</p><div class="switches">{demo}</div></section></div>')

    def _switch(self, button: str, done: str, **fields: Any) -> str:
        return (f'<form data-api="/api/v1/stage24/simulate" data-kind="plain" data-done="{esc(done)}">{self.hidden(**fields)}'
                f'<button type="submit" class="quiet">{esc(button)}</button><p role="status" aria-live="polite"></p>'
                f'<p><a data-reload hidden href="{self.url("queue")}">Show the updated page</a></p></form>')

    # Registry --------------------------------------------------------------------------------------------------------

    def registry(self, agents: list[dict[str, Any]], matrix: list[dict[str, str]], people: list[dict[str, str]],
                 spending: list[dict[str, Any]], who: Identity | None = None) -> str:
        names = {i.user_id: i.name for i in identities().values()}
        today = {s["agent_id"]: s for s in spending}
        cards = "".join(self._agent(a, names, who, today[a["agent_id"]]) for a in agents)
        acts = "".join(f'<tr><th scope="row" data-label="Agent">{esc(r["agent"])}</th><td data-label="Action">'
                       f'{words(r["action"])}</td><td data-label="Allowed">{r["allowed"]}</td><td data-label="Needs">'
                       f'{esc(r["needs"])}</td></tr>' for r in matrix)
        may = "".join(f'<tr><th scope="row" data-label="Role">{words(r["role"])}</th><td data-label="May">{esc(r["may"])}'
                      '</td></tr>' for r in people)
        spend = "".join(
            f'<tr><th scope="row" data-label="Agent">{esc(s["name"])}</th><td class="num" data-label="Allowance">'
            f'{fmt(s["allowance_minor"])}</td><td class="num" data-label="Spent">{fmt(s["spent_minor"])}</td>'
            f'<td class="num" data-label="Left">{fmt(s["left_minor"])}</td><td class="num" data-label="Steps">'
            f'{sum(x["times"] for x in s["by_step"])}</td></tr>' for s in spending)
        body = f"""<h1>Agent registry</h1>
<p class="lead">Who owns each agent, what it may do, for whom, and whether it may act now.</p>
<div class="two">{cards}</div>
<h2>Spending this month</h2>
{table("Spending", [("Agent", False), ("Allowance", True), ("Spent", True), ("Left", True), ("Steps", True)], spend, esc(config()["step_cost_note"]))}
<h2>Permission matrix</h2>
{table("Agent permissions", [("Agent", False), ("Action", False), ("Allowed", False), ("Needs", False)], acts, "Checked again at the moment of each action")}
{table("People", [("Role", False), ("May", False)], may, "What people may do")}"""
        return self.page("Agents", body, current="registry", who=who)

    def _agent(self, a: dict[str, Any], names: dict[str, str], who: Identity | None, today: dict[str, Any]) -> str:
        lent = "; ".join(f'{names.get(d["delegator"], d["delegator"])} until {when(d["expires_at"])}'
                         + ("" if d["live"] else " (ended)") for d in a["delegations"]) or "nobody"
        claims = "; ".join(f"{k}: {v}" for k, v in a["protocols"].items())
        why = f'. {a["status_reason"]}' if a["status_reason"] else ""
        forms = ""
        if who and who.tenant == a["tenant"] and a["status"] != "retired":
            aid = a["agent_id"]
            if a["status"] == "active" and who.role in ("analyst", "reviewer", "operator", "risk_officer"):
                forms += self.form(f"agents/{aid}/suspend", "Emergency stop", "The agent stops at its next step.",
                                   "Suspend this agent", self.reason_field(f"stop-{aid}"), "registry", "Suspended.", quiet=True)
            sends = a["mode"] == "may_send"
            if "issue_refund" in a["actions"] and (sends or who.role == "risk_officer"):
                forms += self.form(
                    f"agents/{aid}/mode", "Drafting only" if sends else "Let it send",
                    "The agent goes on proposing. People send the refunds by hand." if sends else
                    "It then sends refunds that a person has approved, up to the daily limit.",
                    "Stop it from sending" if sends else "Let the agent send approved refunds",
                    self.hidden(mode="drafts_only" if sends else "may_send") + self.reason_field(f"mode-{aid}"),
                    "registry", "It only drafts now." if sends else "It may send now.", quiet=True)
            if a["status"] == "suspended" and who.role == "risk_officer":
                forms += self.form(f"agents/{aid}/reinstate", "Release", "", "Let the agent work again",
                                   self.reason_field(f"free-{aid}"), "registry", "Working again.")
            if a["status"] == "active" and who.role == "analyst":
                forms += self.form(
                    f"agents/{aid}/delegate", "Lend your authority",
                    "The agent then acts for you, and only until this ends.", "Delegate",
                    f'<label for="hours-{aid}">Hours</label><input id="hours-{aid}" name="hours" type="number" min="1" '
                    f'max="{config()["max_delegation_hours"]}" value="24" data-scale="1" required><p></p>', "registry",
                    "Delegated.")
        mode, limit = "Only reads. It has no refund action", ""
        if "issue_refund" in a["actions"]:
            mode = "Sends refunds that a person approved" if a["mode"] == "may_send" else "Drafts only. A person sends"
            limit = (f'<dt>Refunds today</dt><dd>{"<strong>Close to the limit.</strong> " if today["daily_limit_alert"] else ""}'
                     f'{limit_text(today)}</dd>')
        return f"""<section class="panel"><h2>{esc(a['name'])}</h2><p>{esc(a['purpose'])}.</p>
<dl class="pairs"><dt>Status</dt><dd><strong>{esc(a['status'].capitalize())}</strong>{esc(why)}</dd><dt>Mode</dt><dd>{mode}</dd><dt>Agent ID</dt><dd>{a['agent_id']}, version {esc(a['version'])}</dd><dt>Owner</dt><dd>{esc(names.get(a['owner'], a['owner']))}</dd><dt>Division</dt><dd>{esc(a['tenant'])}</dd><dt>Acts for</dt><dd>{esc(lent)}</dd><dt>May do</dt><dd>{esc(', '.join(x.replace('_', ' ') for x in a['actions']))}</dd><dt>Tools</dt><dd>{esc(', '.join(a['tools']))}</dd><dt>Policy</dt><dd>{esc(a['policy'])}; a person approves every refund</dd><dt>Allowance</dt><dd>{fmt(a['spent_minor'])} of {fmt(a['monthly_allowance_minor'])} this month, for its own steps</dd>{limit}<dt>Protocols</dt><dd>{esc(claims)}</dd></dl>{forms}</section>"""

    # One case ---------------------------------------------------------------------------------------------------------

    def case(self, v: dict[str, Any], who: Identity | None = None) -> str:
        names = customers()
        name = names[v["customer_id"]]["name"] if v["customer_id"] in names else v["customer_id"]
        req, got = v["request"], v["receipt"]
        ask = f"<p>The agent has not proposed a refund. {esc(REASONS.get(v['reason'], v['reason']))}.</p>"
        if req:
            p = req["payload"]
            needs = ", ".join(r.replace("_", " ") for r in v["waiting_for"])
            wait = "nothing" if v["state"] in CLOSED or not needs else f"approval by a {needs.replace(', ', ' and a ')}"
            if v["approval"] == "stale_evidence" and v["state"] not in CLOSED:
                wait += ". The records changed after the last approval, so it no longer counts"
            ask = (f'<dl class="pairs"><dt>Refund</dt><dd>{fmt(p["amount_minor"])} to {esc(p["account_ref"])}</dd><dt>Asked by'
                   f'</dt><dd>{esc(req["requested_by"])} for {esc(req["on_behalf_of"])}</dd><dt>Waiting for</dt><dd>{wait}</dd>'
                   f'<dt>Action key</dt><dd>{esc(req["action_key"])}, version {req["version"]}</dd><dt>Payload hash</dt><dd>'
                   f'{req["payload_hash"][:12]}</dd></dl>')
        paid = ""
        if got:
            paid = (f'<section class="panel"><h2>Receipt</h2><dl class="pairs"><dt>Receipt</dt><dd>{got["receipt_id"]}</dd>'
                    f'<dt>Refunded</dt><dd>{fmt(got["amount_minor"])}</dd><dt>Ledger entry</dt><dd>{got["entry_id"]}, '
                    f'{words(got["source"])}</dd><dt>Approved by</dt><dd>{esc(", ".join(got["approvals"]))}</dd><dt>Paid at</dt>'
                    f'<dd>{when(got["executed_at"])}</dd></dl></section>')
        rows = "".join(
            f'<tr><th scope="row" data-label="Step">{EVENTS[e["type"]]}</th><td data-label="Status after">{STATES[e["state"]]}'
            f'</td><td data-label="Who">{esc(e["actor"])}</td><td data-label="When">{when(e["ts"])}</td><td data-label="Policy">'
            f'{esc(e["payload"].get("policy_version", ""))}</td><td data-label="Detail">{_detail(e)}</td></tr>'
            for e in v["events"])
        log = table("Event timeline", [("Step", False), ("Status after", False), ("Who", False), ("When", False),
                                       ("Policy", False), ("Detail", False)], rows) if rows else \
            "<p>Nothing has happened yet.</p>"
        origin = "Stage 23, Ledgerline" if v["source"] == "exports/stage-23" else esc(v["source"])
        body = f"""<p><a href="{self.url('queue')}">Back to the queue</a></p>
<h1>{v['case_id']}</h1>
<p class="lead">{esc(name)}, {fmt(v['value_minor'])}. Status: <strong>{STATES[v['state']]}</strong></p>
<div class="two"><section class="panel"><h2>Dispute</h2><dl class="pairs"><dt>Why</dt><dd>{esc(REASONS.get(v['reason'], words(v['reason'])))}</dd><dt>Came from</dt><dd>{origin}{f", {v['proposal_id']}" if v['proposal_id'] else ""}</dd><dt>Bank record</dt><dd>{esc(', '.join(v['evidence'].get('records', [])) or 'none')}</dd></dl></section>
<section class="panel"><h2>Request</h2>{ask}</section>{paid}</div>
{self._settlements(v)}{self._actions(v, who)}
<h2>Event timeline</h2><p>Every step is stored before the next one starts. Nothing is ever edited.</p>{log}"""
        return self.page(v["case_id"], body, who=who)

    def _settlements(self, v: dict[str, Any]) -> str:
        """The records a reviewer needs for the check. Adding them up stays the reviewer's job."""
        if not v["request"]:
            return ""
        paid = v["settlements"]["payment"]
        if not paid:
            return "<h2>Settlements to check</h2><p>The payment records are not loaded here, so check them in Ledgerline.</p>"
        near = v["settlements"]["nearby"]
        rows = "".join(
            f'<tr><th scope="row" data-label="Settlement">{r["record_id"]}</th><td data-label="Date">{esc(r["booked_on"])}</td>'
            f'<td data-label="Payee">{esc(r["payee"])}</td><td data-label="Reference">{esc(r["reference"] or "none")}</td>'
            f'<td class="num" data-label="Amount">{fmt(r["amount_minor"])}</td></tr>' for r in near)
        found = table("Settlements near this payment", [("Settlement", False), ("Date", False), ("Payee", False),
                                                        ("Reference", False), ("Amount", True)], rows) if near else \
            "<p>None found.</p>"
        return (f'<h2>Settlements to check</h2><p>The payment: <strong>{fmt(paid["amount_minor"])}</strong> to '
                f'{esc(paid["payee"])} on {esc(paid["booked_on"])}. Below: this customer\'s settlements for a similar payee, '
                f'up to {v["settlements"]["days"]} days before or after. The agent has not added them up.</p>{found}')

    def _actions(self, v: dict[str, Any], who: Identity | None) -> str:
        if self.static or who is None:
            return ""
        cid, req, here = v["case_id"], v["request"], f"case/{v['case_id']}"
        out = ""
        if who.role == "analyst" and not req and v["state"] != "with_a_person":  # new, or stopped before a proposal
            return self.form(f"cases/{cid}/start", "Give this case to the agent",
                             "It reads the records, looks up the policy and proposes. It cannot pay.", "Start the agent",
                             here=here, done="The agent has finished its steps.")
        if not req:
            return ""
        p, key = req["payload"], self.hidden(action_key=req["action_key"])
        if who.role in ("reviewer", "risk_officer") and v["state"] not in CLOSED and v["waiting_for"]:
            check = (f'<p><label class="check"><input type="checkbox" name="checked" value="true" required>'
                     f'<span>{esc(config()["checks"][v["reason"]])}</span></label></p>')
            out += '<div class="two">' + self.form(
                f"cases/{cid}/approve", "Approve this refund",
                f'{fmt(p["amount_minor"])} to {esc(p["account_ref"])}. This covers the exact amount and account and the records on this page, for '
                f'{config()["policies"][v["policy_version"]]["approval_hours"]} hours.', "Approve",
                key + self.hidden(payload_hash=req["payload_hash"], evidence_hash=v["evidence_hash"]) + check + self.reason_field("why-yes"), here,
                "Approved.") + self.form(
                f"cases/{cid}/decline", "Decline", "The customer can appeal, and a different reviewer decides.", "Decline",
                key + self.reason_field("why-no"), here, "Declined.", quiet=True) + "</div>"
        if who.role in ("analyst", "operator") and v["state"] not in CLOSED:
            out += self._by_hand(v, who, key, here)
        by_agent = v["agent_mode"] == "may_send" and not v["sending_by_hand"]
        if who.role in ("analyst", "operator") and v["state"] != "declined" and (by_agent or v["receipt"]):
            again = v["receipt"] is not None
            out += self.form(
                f"cases/{cid}/execute", "Send it again" if again else "Send the refund",
                "This case is already refunded. A repeat gets the first receipt back." if again
                else "The gate checks the approval, the delegation and the allowance at this moment.",
                "Send the same request again" if again else "Send refund",
                key + self.hidden(amount_minor=p["amount_minor"], account_ref=p["account_ref"], currency=p["currency"]),
                here, "Refunded.", "Nothing was sent. This refund already has a receipt.", again)
        if who.role == "analyst" and v["state"] == "declined":
            out += self.form(f"cases/{cid}/appeal", "Record an appeal", "", "Send to another reviewer",
                             self.reason_field("why-appeal", "What the customer says"), here, "A different reviewer will decide.")
        return out

    def _by_hand(self, v: dict[str, Any], who: Identity, key: str, here: str) -> str:
        """Drafting only: the agent proposes, a person approves, and a person sends it on the provider's own screen."""
        cid, holder, p = v["case_id"], v["sending_by_hand"], v["request"]["payload"]
        last = v["events"][-1]
        over = last["type"] == "refused" and "over_daily_limit" in last["payload"]["codes"]
        if not holder:
            if v["agent_mode"] == "may_send" and not over:
                return ""
            if v["waiting_for"]:
                return '<section class="panel"><h2>Send by hand</h2><p>A person can send this once it is approved.</p></section>'
            return self.form(
                f"cases/{cid}/take", "Send it by hand",
                ("The daily limit stops the agent." if over else "This agent only drafts.") + " Say that you will send this "
                "one before you open the provider's screen, so nobody else sends it too.", "I will send this refund", key,
                here, "It is yours to send.")
        if who.user_id != holder and who.role != "operator":
            return f'<section class="panel"><h2>Send by hand</h2><p>{esc(holder)} is sending this refund.</p></section>'
        screen = "" if who.user_id != holder else (
            '<section class="panel"><h2>The provider\'s own screen (simulated)</h2><p>Key in '
            f'{fmt(p["amount_minor"])} to {esc(p["account_ref"])}, with the reference {esc(v["request"]["action_key"])}. '
            'No money moves.</p><form data-api="/api/v1/stage24/simulate" data-kind="plain" data-done="Sent on the provider\'s '
            f'screen.">{self.hidden(action="provider_screen", case_id=cid)}<button type="submit" class="quiet">Key in this '
            'refund</button><p role="status" aria-live="polite"></p><p><a data-reload hidden href="' + self.url(here)
            + '">Show the updated page</a></p></form></section>')
        return '<div class="two">' + screen + self.form(
            f"cases/{cid}/confirm", "Record it", "We look for the provider's receipt and record what it says.",
            "I have sent it", key, here, "Refunded.") + self.form(
            f"cases/{cid}/give-back", "Give it back", "Only if you did not send it. We check with the provider first.",
            "I did not send it", key + self.reason_field("why-back"), here, "Given back.", quiet=True) + "</div>"

    # Recovery -----------------------------------------------------------------------------------------------------------

    def recovery(self, t: dict[str, Any], drills: dict[str, Any], acceptance: dict[str, Any], scenarios: dict[str, Any],
                 who: Identity | None = None) -> str:
        def rows(phases: tuple[str, ...]) -> str:
            return "".join(
                f'<tr><th scope="row" data-label="When">{when(e["ts"])}</th><td data-label="What">'
                f'{esc(STEP_NAMES.get(e["what"], STATES.get(e["what"], e["what"])))}</td><td data-label="Case">'
                f'{self._link(e["case_id"])}</td><td data-label="Detail">{codes(e["codes"]) or esc(e["receipt_id"] or "")}'
                f'</td></tr>' for e in t["entries"] if e["phase"] in phases)

        def left(phase: str) -> str:
            return "".join(
                f'<tr><th scope="row" data-label="Case">{self._link(e["case_id"])}</th><td class="num" data-label="Amount">'
                f'{fmt(e["amount_minor"])}</td><td data-label="Why">{codes(e["codes"]) or STATES.get(e["what"], "")}</td>'
                f'<td data-label="After">{"worked by a person" if e["worked_later"] else "still open"}</td></tr>'
                for e in t["entries"] if e["phase"] == phase)

        def results(d: dict[str, Any]) -> str:
            return "".join(
                f'<tr><th scope="row" data-label="Check">{esc(x["id"])}</th><td data-label="What">{esc(x["what"])}</td>'
                f'<td class="num" data-label="Passed">{sum(c["passed"] for c in x["checks"])} of {len(x["checks"])}</td></tr>'
                for x in d["drills"])
        tests = [("Check", False), ("What", False), ("Passed", True)]
        four = [("Case", False), ("Amount", True), ("Why", False), ("Now", False)]
        scen = "".join(f'<tr><th scope="row" data-label="Scenario">{s["scenario"]} {esc(s["name"])}</th><td data-label="'
                       f'Customer">{esc(s["customer_impact"])}</td><td data-label="Result">'
                       f'{"as expected" if s["passed"] else "different"}</td></tr>' for s in scenarios["results"])
        body = f"""<h1>A 24-hour outage, and a crash at the worst moment</h1>
<p class="lead">The provider paid one refund. Our worker died before it could write that down. Then the provider went away for a day.</p>
<dl class="facts"><div><dt>Recorded from a receipt</dt><dd>{len(t['recovered_from_receipt'])}<small>not paid again</small></dd></div><div><dt>Sent after the outage</dt><dd>{len(t['sent_again'])}<small>still approved</small></dd></div><div><dt>Manual exceptions</dt><dd>{len(t['manual_exceptions'])}<small>authority had run out</small></dd></div><div><dt>Second refunds</dt><dd>{len(t['stop_conditions']['duplicate_effects'])}</dd></div></dl>
<p class="label">{SEEN}</p>
<h2>What happened, in order</h2>
{table("Recovery timeline", [("When", False), ("What", False), ("Case", False), ("Detail", False)], rows(("outage", "recovery")))}
<h2>Manual exceptions</h2><p>The agent never extends its own authority. A person decides these again.</p>{table("Manual exceptions", four, left("manual_exception"))}
<h2>Cases still open after recovery</h2><details><summary>Show {len(t['unresolved'])} cases</summary>{table("Unresolved cases", four, left("unresolved"))}</details>
<h2>Drills</h2><p>Each one ran for real in its own database.</p>{table("Acceptance checks", tests, results(acceptance))}{table("Recovery drills", tests, results(drills))}
<h2>Scenarios with written expectations</h2>{table("Scenarios", [("Scenario", False), ("For the customer", False), ("Result", False)], scen)}"""
        return self.page("Recovery", body, current="recovery", who=who)

    def _link(self, case_id: str | None) -> str:
        return f'<a href="{self.url("case/" + case_id)}">{case_id}</a>' if case_id else ""

    # Business case -------------------------------------------------------------------------------------------------------

    def business_case(self, b: dict[str, Any], x: dict[str, Any] | None = None, scenario: dict[str, Any] | None = None,
                      who: Identity | None = None) -> str:
        """`b` is the saved case. `x` is the same sum for somebody's own numbers, shown beside it."""
        now, mine = b, x or b
        a = scenario["assumptions"] if scenario else b["assumptions"]
        o, base = mine["options"], b["options"]
        rows = "".join(
            f'<tr><th scope="row" class="wide">{OPTIONS[k]}</th>'
            + (f'<td class="num" data-label="Saved plan">{_signed(base[k]["monthly_gain_minor"])}</td>' if x else "")
            + f'<td class="num" data-label="Gain">{_signed(o[k]["monthly_gain_minor"])}</td><td class="num" data-label="Analyst '
            f'hours freed">{o[k]["analyst_hours_released"]:g}</td><td class="num" data-label="Reviewer hours added">'
            f'{o[k]["extra_reviewer_hours"]:g}</td><td class="num" data-label="Cash">{_signed(o[k]["cash_change_minor"])}</td>'
            f'<td class="num" data-label="One-time">{fmt(o[k]["one_time_minor"], 0)}</td><td class="num" data-label="Payback">'
            f'{_months(o[k]["payback_months"]) if k != "manual" else "today"}</td></tr>' for k in OPTIONS)
        head = [("Option", False), *([("Saved plan", True)] if x else []), ("Gain a month", True),
                ("Analyst hours freed", True), ("Reviewer hours added", True), ("Of it, cash", True), ("One-time cost", True),
                ("Payback", True)]
        sens = "".join(
            f'<tr><th scope="row" class="wide">{words(s["assumption"].removesuffix("_minor").removesuffix("_bp")).capitalize()}'
            f'</th><td data-label="Range">{_amount(s["assumption"], s["low"]["value"])} to '
            f'{_amount(s["assumption"], s["high"]["value"])}</td><td class="num" data-label="Drafting, low end">'
            f'{_signed(s["low"]["drafting_gain_minor"])}</td><td class="num" data-label="Drafting, high end">'
            f'{_signed(s["high"]["drafting_gain_minor"])}</td><td class="num" data-label="Sending, low end">'
            f'{_signed(s["low"]["sending_gain_minor"])}</td><td class="num" data-label="Sending, high end">'
            f'{_signed(s["high"]["sending_gain_minor"])}</td></tr>' for s in b["sensitivity"])
        p, send, be, miss = b["problem"], now["sending_step"], b["sending_break_even"], b["drafting_break_even"]
        checked = b["with_split_check"]["options"]["agent_drafts"]
        note = "" if not x else (f'<p>Your variant {esc(scenario["scenario_id"])}. The saved plan has not changed. '
                                 f'<a href="{self.url("business-case")}">Back to the saved plan</a></p>')
        body = f"""<h1>What it is worth, and where it does not pay</h1>
<p class="lead">{p['monthly_disputes']:,} disputes a month keep {p['analysts_busy']} of {p['analysts']} analysts busy. A customer waits about {p['cycle_days']['manual']} days.</p>
<p class="label">{MONEY}. The waiting time is an assumption and has not been measured yet.</p>{note}
{table("Options", head, rows, "Change against today. Gains count staff time. Time is not cash until somebody uses it.")}
<h2>Drafting pays. Sending does not, yet</h2>
<p>Letting the agent send approved refunds adds {fmt(send['monthly_gain_minor'], 0)} a month and costs {fmt(send['one_time_minor'], 0)} to build. That is {_months(send['payback_months'])}. It would pay back in 24 months at {be['monthly_disputes']:,} disputes a month, or if {be['manual_wrong_payment_bp'] / 100:.1f}% of refunds sent by hand go wrong.</p>
<h2>The number that could sink it</h2>
<p>If reviewers miss more than {miss['reviewer_miss_bp'] / 100:.1f}% of wrong proposals, drafting costs more than it saves. We assume {b['assumptions']['reviewer_miss_bp'] / 100:.0f}%. Nobody has been tested. If Ledgerline flagged split settlements first, drafting would be worth {fmt(checked['monthly_gain_minor'], 0)} a month and this risk would mostly go away. That check has not been built or priced.</p>
{self._what_if(a, scenario)}
<h2>How each assumption moves the answer</h2>
{table("Sensitivity", [("Assumption", False), ("Range", False), ("Drafting, low end", True), ("Drafting, high end", True), ("Sending, low end", True), ("Sending, high end", True)], sens, "Monthly gain, one assumption changed at a time (" + MONEY + ")")}"""
        return self.page("Business case", body, current="business-case", who=who)

    def _what_if(self, a: dict[str, Any], scenario: dict[str, Any] | None) -> str:
        if self.static:
            return '<p><a href="data/business_case.json" download>Download the numbers (JSON)</a></p>'
        inputs = "".join(
            f'<div><label for="f-{k}">{esc(n)}</label><input id="f-{k}" name="{k}" type="number" inputmode="decimal" min="0" '
            f'step="{step}" data-scale="{scale}" value="{a[k] / scale:g}" required></div>' for k, n, scale, step in WHAT_IF)
        csv = f'{self.url("business-case.csv")}{"?scenario=" + esc(scenario["scenario_id"]) if scenario else ""}'
        return (f'<form class="panel" data-api="/api/v1/stage24/scenarios" data-kind="scenario" data-goto="'
                f'{self.url("business-case")}"><h2>Try your own numbers</h2><p>They are saved as a new variant. The saved plan '
                f'never changes.</p><div class="fields">{inputs}</div><button type="submit">Compare with these numbers</button>'
                f'<p role="status" aria-live="polite"></p></form><p><a href="{csv}" download>Download this comparison (CSV)</a></p>')

    @staticmethod
    def options_csv(x: dict[str, Any], scenario_id: str) -> str:
        keys = ("monthly_gain_minor", "analyst_hours_released", "extra_reviewer_hours", "cash_change_minor", "one_time_minor",
                "payback_months")
        rows = [",".join(["scenario", "option", *keys, "label"])]
        rows += [",".join([scenario_id, k, *("" if x["options"][k][c] is None else str(x["options"][k][c]) for c in keys), MONEY])
                 for k in OPTIONS]
        return "\n".join(rows) + "\n"

    def error(self, code: int, message: str, who: Identity | None = None, path: str = "") -> str:
        title = {403: "You cannot open this", 404: "We could not find that"}.get(code, "That did not work")
        return self.page(title, f'<h1>{title}</h1><p>{esc(message)}</p><p><a href="{self.url("queue")}">Go to the queue</a>, or '
                                "switch who you are viewing as at the top.</p>", who=who)


def _amount(key: str, x: int) -> str:
    return fmt(x, 0) if key.endswith("_minor") else f"{x / 100:g}%" if key.endswith("_bp") else f"{x:,}"


def _detail(e: dict[str, Any]) -> str:
    p = e["payload"]
    if e["type"] == "refused":
        return codes(p["codes"])
    if e["type"] in ("received", "identity_verified"):
        return f'For {esc(p.get("on_behalf_of", e["actor"]))}'
    if e["type"] == "policy_checked":
        return f'{esc(p["clause"])}: {esc(p["text"])}'
    if e["type"] == "investigated":
        return f'Read from the {esc(p["read_from"].replace("fallback: ", "fallback, "))}'
    if e["type"] == "refund_proposed":
        return f'{fmt(p["amount_minor"])}, version {p["request_version"]}, hash {p["payload_hash"][:12]}'
    if e["type"] in ("refund_approved", "refund_declined"):
        ends = f' Ends {when(p["expires_at"])}.' if e["type"] == "refund_approved" else ""
        return f'{p["approval_id"]}: {esc(p["reason"])}.{ends}'
    if e["type"] == "refund_settled":
        return f'{p["receipt_id"]}, {words(p["source"])}'
    if e["type"] == "hand_send_given_back":
        return esc(p["reason"])
    if e["type"] in ("refund_started", "hand_send_started"):
        return f'Approved by {esc(", ".join(p["approvals"]))}'
    if e["type"] == "appealed":
        return esc(p["reason"])
    if e["type"] == "handed_over":
        return "This agent may only read" if p["why"] == "agent_may_only_read" else f'Clause {esc(p["why"])} allows no refund yet'
    return {"provider_unavailable": "The provider did not answer", "safe_to_send_again": "Safe to send again"}.get(
        p.get("why", ""), "")
