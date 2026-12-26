"""The dispute workflow, one rule at a time. The names match the stage's test plan."""

from __future__ import annotations

import sqlite3
import threading

import pytest

from meridian.core.approvals import AccessError, RoleViolation, SeparationViolation, TenantViolation
from meridian.core.events import ActionKeyConflict
from meridian.stages.s24_config import DISPUTE_AGENT, LEGACY_AGENT, LOYALTY_AGENT, NEXT_POLICY
from meridian.stages.s24_desk import Desk, Memory, Refused, ScopeViolation, WritesPaused
from meridian.stages.s24_drills import crash_after_payment, replay, rows
from meridian.stages.s24_gate import WORDS
from meridian.stages.s24_pipeline import approve, people, refundable, sandbox, send
from meridian.stages.s24_provider import ProviderConflict
from meridian.stages.s24_recovery import reconcile, recover
from meridian.stages.s24_registry import PolicyRefusal
from meridian.stages.shared import InvalidRequest, InvalidState, NotFound

P = people()


@pytest.fixture
def desk():
    with sandbox() as d:
        yield d


@pytest.fixture
def ready(desk):
    """One case, started and approved, not yet sent."""
    c = refundable(desk, 1)[0]
    desk.start(P["a1"], c)
    approve(desk, c, P["r1"])
    return c


def state(desk, c):
    return desk.view(P["a1"], c)["state"]


# S24-A1 -----------------------------------------------------------------------------------------------------------

def test_refund_blocked_without_approval(desk):
    c = refundable(desk, 1)[0]
    assert desk.start(P["a1"], c)["state"] == "awaiting_approval"
    with pytest.raises(Refused) as e:
        send(desk, c, P["a1"])
    assert e.value.codes == ["needs_approval"] and str(e.value) == "Not done: Await human approval."
    assert desk.provider.refund_calls == 0 and rows(desk, c) == 0 and desk.provider.receipts("t-fins") == []
    assert state(desk, c) == "awaiting_approval"


def test_replay_exactly_one_effect(desk, ready):
    """Twenty requests from eight threads, the first one included. One of them pays; the others get its receipt."""
    seen, errors = [], []
    start = threading.Barrier(8)

    def go(n):
        try:
            start.wait(10)
            seen.extend(replay(desk, ready, P["a1"]) for _ in range(n))
        except BaseException as exc:  # noqa: BLE001  a thread must not swallow a failure
            errors.append(exc)
    threads = [threading.Thread(target=go, args=(n,)) for n in (3, 3, 3, 3, 2, 2, 2, 2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert errors == [] and len(seen) == 20 and len(set(seen)) == 1
    assert rows(desk, ready) == 1 and len(desk.provider.receipts("t-fins")) == 1 and desk.provider.refund_calls == 1
    assert [e["type"] for e in desk.view(P["a1"], ready)["events"]].count("refund_settled") == 1


def test_two_desks_on_one_file_pay_once(desk, ready):
    """Two workers with their own connections, as two processes would have."""
    from meridian.core.db import Database
    from meridian.stages.s24_provider import Provider
    other = Desk(Database(desk.db.path), Provider(desk.provider.path), worker="worker-2")
    got = []
    try:
        ts = [threading.Thread(target=lambda d=d: got.append(replay(d, ready, P["a1"]))) for d in (desk, other)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(60)
        assert len(got) == 2 and len(set(got)) == 1 and desk.provider.refund_calls == 1 and rows(desk, ready) == 1
    finally:
        other.provider.close()
        other.db.close()


@pytest.mark.parametrize("change", [{"amount_minor": 1}, {"account_ref": "ACCT-000099"}, {"currency": "EUR"}])
@pytest.mark.parametrize("already_paid", [False, True])
def test_conflicting_payload_refused(desk, ready, change, already_paid):
    if already_paid:
        send(desk, ready, P["a1"])
    before = (rows(desk, ready), desk.provider.refund_calls, desk.registry.spent(DISPUTE_AGENT))
    with pytest.raises(ActionKeyConflict):
        send(desk, ready, P["a1"], **change)
    assert (rows(desk, ready), desk.provider.refund_calls, desk.registry.spent(DISPUTE_AGENT)) == before
    assert desk.registry.history("t-fins", types=("conflict_refused",))


def test_the_ledger_itself_refuses_a_second_refund(desk, ready):
    """Even if somebody bypasses the desk: one row per key, and one per case under any key."""
    r = send(desk, ready, P["a1"])
    row = ("LGR-999999", "t-fins", r["action_key"], ready, -1, "USD", "h", r["receipt_id"], "execution", r["posted_at"])
    for bad in (row, (*row[:2], "refund:other", *row[3:])):
        with pytest.raises(sqlite3.IntegrityError), desk.db.tx() as c:
            c.execute("INSERT INTO refund_ledger VALUES (?,?,?,?,?,?,?,?,?,?)", bad)
    with pytest.raises(sqlite3.IntegrityError), desk.db.tx() as c:
        c.execute("UPDATE refund_ledger SET amount_minor = -1")


def test_the_provider_refuses_the_same_key_for_another_payload(desk, ready):
    r = send(desk, ready, P["a1"])
    kw = {"tenant": "t-fins", "action_key": r["action_key"], "case_id": ready, "approvals": [], "ts": r["executed_at"],
          "policy_version": "x", "payload": {"amount_minor": 1, "currency": "USD", "account_ref": "ACCT-000001"}}
    with pytest.raises(ProviderConflict):
        desk.provider.refund(**kw, payload_hash="other")
    assert len(desk.provider.receipts("t-fins")) == 1


# S24-A2 -----------------------------------------------------------------------------------------------------------

def test_delegation_expires_between_approval_and_execution(desk):
    c = refundable(desk, 1)[0]
    desk.registry.delegate(P["a2"], DISPUTE_AGENT, 1)
    desk.start(P["a2"], c)
    approve(desk, c, P["r1"])
    desk.clock.tick(60)
    with pytest.raises(Refused) as e:
        send(desk, c, P["a2"])
    assert e.value.codes == ["delegation_expired"] and desk.provider.refund_calls == 0 and rows(desk, c) == 0
    last = desk.view(P["a1"], c)["events"][-1]
    assert last["type"] == "refused" and last["payload"]["codes"] == ["delegation_expired"]
    assert last["state"] == "manual_exception"
    desk.registry.delegate(P["a2"], DISPUTE_AGENT, 1)  # a person renews it; the agent cannot
    assert send(desk, c, P["a2"])["replayed"] is False


def test_other_tenant_refused(desk, ready):
    before = desk.db.count("agent_events")
    for act in (lambda: desk.view(P["h1"], ready), lambda: desk.start(P["h1"], ready),
                lambda: desk.execute(P["h1"], ready, desk.key(ready), 1, "ACCT-000001"),
                lambda: desk.approve(P["h2"], ready, desk.key(ready), "x", "looks right", True),
                lambda: desk.registry.suspend(P["h2"], DISPUTE_AGENT, "not yours to stop"),
                lambda: desk.start(P["h1"], "CASE-240001", DISPUTE_AGENT)):
        with pytest.raises(TenantViolation):
            act()
    assert desk.db.count("agent_events") == before and desk.provider.refund_calls == 0
    assert {c["tenant"] for c in desk.list(P["h1"])} == {"t-hosp"}


def test_exhausted_allowance_refused():
    with sandbox(allowance_minor=34) as desk:
        c, other = refundable(desk, 2)
        desk.start(P["a1"], c)
        approve(desk, c, P["r1"])
        with pytest.raises(Refused) as e:
            send(desk, c, P["a1"])
        assert e.value.codes == ["over_allowance"] and desk.provider.refund_calls == 0 and rows(desk, c) == 0
        with pytest.raises(Refused):  # it cannot read more cases either: reading costs money too
            desk.start(P["a1"], other)
        assert desk.registry.spent(DISPUTE_AGENT) <= 34
        desk.clock.tick(31 * 24 * 60)  # a new month
        desk.registry.delegate(P["a1"], DISPUTE_AGENT, 24)
        approve(desk, c, P["r1"])
        assert send(desk, c, P["a1"])["state"] == "settled"


# Approvals ----------------------------------------------------------------------------------------------------------

def test_stale_approval_after_payload_or_policy_change(desk, ready):
    v = desk.view(P["a1"], ready)["request"]
    desk.revise(P["a1"], ready, v["action_key"], v["payload"]["amount_minor"] - 100, "A fee was already returned")
    with pytest.raises(Refused) as e:
        send(desk, ready, P["a1"])
    assert e.value.codes == ["stale_payload"] and state(desk, ready) == "awaiting_approval"
    with pytest.raises(Refused):  # approving with the hash of the old amount fails too
        desk.approve(P["r1"], ready, v["action_key"], v["payload_hash"], "Checked", True)
    approve(desk, ready, P["r1"])
    desk.registry.activate_policy(P["risk"], NEXT_POLICY, "Lower high-value line")
    with pytest.raises(Refused) as e:
        send(desk, ready, P["a1"])
    assert e.value.codes == ["stale_policy"] and state(desk, ready) == "awaiting_approval"
    assert desk.provider.refund_calls == 0
    approve(desk, ready, P["r1"])
    assert send(desk, ready, P["a1"])["policy_version"] == NEXT_POLICY


def test_approval_ends_after_36_hours(desk, ready):
    desk.clock.tick(36 * 60)
    with pytest.raises(Refused) as e:
        send(desk, ready, P["a1"])
    assert e.value.codes == ["approval_expired"] and state(desk, ready) == "manual_exception"


def test_approver_is_independent_and_confirms_the_check(desk):
    c = refundable(desk, 1)[0]
    desk.start(P["a1"], c)
    page = desk.view(P["r1"], c)
    v, seen = page["request"], page["evidence_hash"]
    args = (c, v["action_key"], v["payload_hash"], "Looks right")
    with pytest.raises(RoleViolation):
        desk.approve(P["a1"], *args, checked=True)
    with pytest.raises(InvalidRequest, match="two settlements"):
        desk.approve(P["r1"], *args)
    with pytest.raises(InvalidRequest):
        desk.approve(P["r1"], *args, checked="yes")
    with pytest.raises(AccessError):
        # below the high-value line one reviewer decides
        desk.approve(P["risk"], *args, checked=True, evidence_hash=seen)
    desk.approve(P["r1"], *args, checked=True, evidence_hash=seen)
    assert desk.approve(P["r1"], *args, checked=True, evidence_hash=seen)["replayed"] is True
    assert len(desk.view(P["r1"], c)["approvals"]) == 1


def test_people_named_by_ledgerline_cannot_approve(desk):
    """The customer who challenged CASE-000002, or a reviewer who already ruled, is on Stage 23's blocked list."""
    from meridian.core.approvals import Identity
    row = next((x for x in desk.list(P["a1"]) if x["blocked_approvers"] and x["reason"] in (
        "already_paid", "analyst_decision")), None)
    assert row, "the upstream export names nobody"
    desk.start(P["a1"], row["case_id"])
    v = desk.view(P["r1"], row["case_id"])["request"]
    blocked = Identity(row["blocked_approvers"][0], "Blocked", "reviewer", "t-fins")
    with pytest.raises(SeparationViolation):
        desk.approve(blocked, row["case_id"], v["action_key"], v["payload_hash"], "Looks right", True)


def test_high_value_needs_reviewer_and_risk_officer(desk):
    c = next(x["case_id"] for x in desk.list(P["a1"]) if x["value_minor"] >= 200000 and x["reason"] in (
        "no_settlement_found", "analyst_decision"))
    desk.start(P["a1"], c)
    approve(desk, c, P["r1"])
    assert desk.view(P["a1"], c)["waiting_for"] == ["risk_officer"]
    with pytest.raises(Refused) as e:
        send(desk, c, P["a1"])
    assert e.value.codes == ["needs_approval"]
    approve(desk, c, P["risk"])
    assert len(send(desk, c, P["a1"])["approvals"]) == 2


def test_decline_and_appeal_need_another_reviewer(desk):
    c = refundable(desk, 1)[0]
    desk.start(P["a1"], c)
    desk.decline(P["r1"], c, desk.key(c), "Two settlements add up to it")
    with pytest.raises(InvalidState):
        send(desk, c, P["a1"])
    desk.appeal(P["a1"], c, "The customer sent proof")
    with pytest.raises(SeparationViolation):
        approve(desk, c, P["r1"])
    approve(desk, c, P["r2"])
    assert send(desk, c, P["a1"])["state"] == "settled"


# Memory, agents, conflicts --------------------

def test_memory_scoped_to_tenant_user_case(desk):
    c, other = refundable(desk, 2)
    desk.start(P["a1"], c)
    m = Memory(desk.db, "t-fins", "u-analyst-1", c)
    assert m.recall("policy_checked")["clause"] == "P2"
    for scope in ({"tenant": "t-hosp"}, {"user_id": "u-analyst-2"}, {"case_id": other}):
        with pytest.raises(ScopeViolation):
            m.recall("policy_checked", **scope)
    with pytest.raises(NotFound):
        Memory(desk.db, "t-fins", "u-analyst-2", c).recall("policy_checked")


def test_emergency_suspension_and_retirement(desk, ready):
    desk.registry.suspend(P["a1"], DISPUTE_AGENT, "Something looks wrong")
    with pytest.raises(Refused) as e:
        send(desk, ready, P["a1"])
    assert e.value.codes == ["suspended"] and desk.provider.refund_calls == 0
    for who in (P["a1"], P["r1"], P["op"]):
        with pytest.raises(RoleViolation):
            desk.registry.reinstate(who, DISPUTE_AGENT, "I want it back")
    assert desk.registry.agent(DISPUTE_AGENT)["status"] == "suspended"
    desk.registry.reinstate(P["risk"], DISPUTE_AGENT, "Reviewed, no fault found")
    assert send(desk, ready, P["a1"])["state"] == "settled"
    desk.registry.retire(P["op"], DISPUTE_AGENT, "Replaced by a newer version")
    c = refundable(desk, 2)[1]
    with pytest.raises(Refused) as e:
        desk.start(P["a1"], c)
    assert "retired" in e.value.codes and "delegation_expired" in e.value.codes
    for act in (lambda: desk.registry.delegate(P["a1"], DISPUTE_AGENT, 1),
                lambda: desk.registry.suspend(P["a1"], DISPUTE_AGENT, "stop it again")):
        with pytest.raises(InvalidState):
            act()
    kinds = [e["type"] for e in desk.registry.agent(DISPUTE_AGENT)["history"]]
    assert kinds == ["registered", "sending_allowed", "suspended", "reinstated", "retired", "delegations_ended"]
    assert rows(desk, ready) == 1  # what it did stays on record


def test_retired_legacy_agent_is_archived_not_deleted(desk):
    a = desk.registry.agent(LEGACY_AGENT)
    assert a["status"] == "retired" and "no action keys" in a["status_reason"] and a["purpose"]


def test_ownership_transfer_ends_every_delegation(desk, ready):
    with pytest.raises(TenantViolation):
        desk.registry.transfer(P["op"], DISPUTE_AGENT, P["h2"], "Moving teams")
    a = desk.registry.transfer(P["op"], DISPUTE_AGENT, P["r2"], "The operator is moving teams")
    assert a["owner"] == "u-reviewer-2" and not any(d["live"] for d in a["delegations"])
    with pytest.raises(Refused) as e:
        send(desk, ready, P["a1"])
    assert e.value.codes == ["delegation_expired"]


def test_agent_cannot_extend_its_own_authority(desk):
    from meridian.core.approvals import Identity
    agent = Identity(DISPUTE_AGENT, "Agent", "service", "t-fins")
    c = refundable(desk, 1)[0]
    desk.start(P["a1"], c)
    v = desk.view(P["a1"], c)["request"]
    for act in (lambda: desk.registry.delegate(agent, DISPUTE_AGENT, 1),
                lambda: desk.approve(agent, c, v["action_key"], v["payload_hash"], "I approve", True),
                lambda: send(desk, c, agent)):
        with pytest.raises(RoleViolation):
            act()


def test_registry_refuses_an_autonomous_agent(desk):
    spec = {"agent_id": "AGT-240009", "tenant": "t-fins", "name": "x", "version": "1", "purpose": "x", "owner": "x",
            "policy": "refund-policy", "actions": ["issue_refund"], "tools": ["provider.refund"],
            "monthly_allowance_minor": 1, "human_approval": False}
    with pytest.raises(PolicyRefusal, match="P7"):
        desk.registry.register(P["op"], spec)
    with pytest.raises(InvalidRequest):
        desk.registry.register(P["op"], {**spec, "human_approval": True, "actions": ["delete_everything"]})


def test_read_only_agent_never_proposes(desk):
    desk.registry.delegate(P["h1"], LOYALTY_AGENT, 5)
    for c in desk.list(P["h1"]):
        assert desk.start(P["h1"], c["case_id"], LOYALTY_AGENT)["state"] == "with_a_person"
    assert desk.db.count("action_requests") == 0 and desk.provider.refund_calls == 0


def test_lease_resolves_agent_conflict(desk, ready):
    """The first claimant pauses inside the provider call; the second stops without touching anything."""
    from meridian.core.db import Database
    inside, go = threading.Event(), threading.Event()

    def wait(point):
        if point == "before_provider":
            inside.set()
            assert go.wait(30)
    desk.fault = wait
    done = []
    t = threading.Thread(target=lambda: done.append(send(desk, ready, P["a1"])))
    t.start()
    assert inside.wait(30)
    other_db = Database(desk.db.path)
    try:
        other = Desk(other_db, desk.provider, worker="worker-2")
        n = other_db.count("agent_events")
        with pytest.raises(InvalidState, match="another worker"):
            send(other, ready, P["op"])
        assert other_db.count("agent_events") == n and desk.provider.refund_calls == 0
    finally:
        go.set()
        t.join(30)
        other_db.close()
    assert len(done) == 1 and desk.provider.refund_calls == 1 and desk.db.count("leases") == 0


def test_abandoned_lease_runs_out(desk, ready):
    worker2 = crash_after_payment(desk, ready, P["op"])
    with pytest.raises(InvalidState):
        send(worker2, ready, P["op"])
    worker2.clock.tick(6)
    r = send(worker2, ready, P["op"])  # it looks for the receipt before it does anything else
    assert r["source"] == "receipt_after_crash" and desk.provider.refund_calls == 1


# Failure and recovery --------------------

def test_outage_24h_crash_after_execution_recovers_from_receipt(desk):
    old, crashed, waiting = refundable(desk, 3)
    for c in (old, crashed, waiting):
        desk.start(P["a1"], c)
    approve(desk, old, P["r1"])
    desk.clock.tick(14 * 60)
    approve(desk, crashed, P["r1"])
    approve(desk, waiting, P["r1"])
    w = crash_after_payment(desk, crashed, P["op"])
    assert rows(w, crashed) == 0 and len(w.provider.receipts("t-fins")) == 1  # paid, and we do not know it
    w.provider.switch(False)
    with pytest.raises(WritesPaused):
        send(w, waiting, P["op"])
    with pytest.raises(WritesPaused):
        recover(w, P["op"])
    w.clock.tick(24 * 60)
    w.provider.switch(True)
    got = recover(w, P["op"])
    assert got["recovered_from_receipt"] == [crashed] and got["sent_again"] == [waiting]
    assert [(e["case_id"], e["codes"]) for e in got["manual_exceptions"]] == [(old, ["approval_expired"])]
    assert got["duplicate_effects"] == 0 and got["unresolved"] == []
    assert w.view(P["a1"], crashed)["receipt"]["source"] == "receipt_after_crash"
    assert w.provider.refund_calls == 2 and rows(w, crashed) == rows(w, waiting) == 1 and rows(w, old) == 0
    order = [s["step"] for s in got["steps"]]
    assert order.index("recorded_from_receipt") < order.index("writes_resumed") < order.index("sent_again")


def test_crash_before_the_provider_was_reached_is_safe_to_send(desk, ready):
    from meridian.stages.s24_desk import SimulatedCrash

    def die(point):
        if point == "before_provider":
            raise SimulatedCrash
    desk.fault = die
    with pytest.raises(SimulatedCrash):
        send(desk, ready, P["op"])
    w = Desk(desk.db, desk.provider, worker="worker-2")
    assert state(w, ready) == "refund_started" and w.provider.refund_calls == 0
    got = recover(w, P["op"])
    assert got["sent_again"] == [ready] and rows(w, ready) == 1 and w.provider.refund_calls == 1
    assert "receipt_not_found" in [e["type"] for e in w.view(P["a1"], ready)["events"]]


def test_writes_stay_paused_until_recovery(desk, ready):
    desk.provider.switch(False)
    with pytest.raises(WritesPaused):
        send(desk, ready, P["a1"])
    desk.provider.switch(True)
    with pytest.raises(WritesPaused):  # the provider is back, but nobody has checked the receipts yet
        send(desk, ready, P["a1"])
    with pytest.raises(RoleViolation):
        recover(desk, P["a1"])
    assert recover(desk, P["op"])["sent_again"] == [ready] and not desk.writes_paused("t-fins")


def test_decline_and_revise_wait_while_a_refund_may_be_out(desk, ready):
    w = crash_after_payment(desk, ready, P["op"])
    with pytest.raises(InvalidState):
        w.decline(P["r2"], ready, w.key(ready), "Changed my mind")
    with pytest.raises(InvalidState):
        w.revise(P["a1"], ready, w.key(ready), 1, "Lower amount")


def test_invalid_request_and_failed_dependency(desk):
    """A bad request changes nothing. With the provider down, reads carry on from imported records and writes pause."""
    c = refundable(desk, 1)[0]
    desk.provider.switch(False)
    desk.start(P["a1"], c)
    read = next(e for e in desk.view(P["a1"], c)["events"] if e["type"] == "investigated")
    assert read["payload"]["read_from"] == "fallback: imported records"
    approve(desk, c, P["r1"])
    for bad in ("12", 1.5, True, 0, -5, None):
        with pytest.raises(InvalidRequest):
            desk.execute(P["a1"], c, desk.key(c), bad, "ACCT-000001")
    with pytest.raises(WritesPaused):
        send(desk, c, P["a1"])
    assert state(desk, c) == "writes_paused" and rows(desk, c) == 0


# Stop conditions --------------------

def test_a_duplicate_at_the_provider_suspends_the_agent(desk, ready):
    """Our own ledger cannot hold two, so the check reads the provider's receipts."""
    r = send(desk, ready, P["a1"])
    desk.provider.refund(tenant="t-fins", action_key="refund:rogue", case_id=ready, payload=desk.view(
        P["a1"], ready)["request"]["payload"], payload_hash="x", approvals=[], policy_version="x", ts=r["executed_at"])
    assert desk.stop_conditions("t-fins")["duplicate_effects"] == ["RCT-240001", "RCT-240002"]
    assert desk.check_stop_conditions("t-fins")
    a = desk.registry.agent(DISPUTE_AGENT)
    assert a["status"] == "suspended" and a["history"][-1]["actor"] == "svc-monitor"
    assert reconcile(desk, P["op"])["missing_from_ledger"] == ["refund:rogue"]


def test_recovery_survives_a_second_receipt_and_suspends_the_agent(desk, ready):
    out = send(desk, ready, P["a1"])
    desk.provider.refund(tenant="t-fins", action_key="refund:rogue", case_id=ready,
                         payload={"amount_minor": 100, "currency": "USD", "account_ref": "x"}, payload_hash="0" * 64,
                         approvals=[], policy_version="refund-policy-1.0", ts=desk.clock.now())
    got = recover(desk, P["op"])
    assert "second_receipt_for_a_case" in str(got) and got["recovered_from_receipt"] == []
    assert rows(desk, ready) == 1 and desk.view(P["a1"], ready)["receipt"]["receipt_id"] == out["receipt_id"]
    assert desk.registry.agent(DISPUTE_AGENT)["status"] == "suspended"


def test_a_receipt_without_approval_suspends_the_agent(desk, ready):
    p = desk.view(P["a1"], ready)["request"]
    r = desk.provider.refund(tenant="t-fins", action_key=desk.key(ready), case_id=ready, payload=p["payload"],
                             payload_hash=p["payload_hash"], approvals=["APR-240001"],
                             policy_version="refund-policy-1.1", ts=desk.clock.now())
    desk.settle(desk._case(ready), r, "receipt_after_crash", "u-operator-1")
    assert desk.registry.agent(DISPUTE_AGENT)["status"] == "suspended"


def test_event_logs_are_append_only_and_hold_no_customer_text(desk, ready):
    for t in ("agent_events", "approvals", "refund_ledger", "refund_receipts", "agent_control", "agent_spend"):
        if desk.db.count(t):
            with pytest.raises(sqlite3.IntegrityError), desk.db.tx() as c:
                c.execute(f"DELETE FROM {t}")
    desk.decline(P["r2"], ready, desk.key(ready), "Call jo.smith@mail.test or 555-010-4477 first")
    text = str(desk.view(P["a1"], ready)["events"])
    assert "jo.smith" not in text and "4477" not in text


def test_words_cover_every_code():
    from meridian.stages.s24_gate import NEXT_STATE
    assert set(NEXT_STATE) <= set(WORDS)


# Two workers, found by the AI second-pass review -------------------------------------------------------------------

@pytest.fixture
def other(desk):
    """A second worker with its own connections and its own clock, as a second process would have."""
    from meridian.core.db import Database
    from meridian.stages.s24_provider import Provider
    d = Desk(Database(desk.db.path), Provider(desk.provider.path), worker="worker-2")
    yield d
    d.provider.close()
    d.db.close()


def nothing_paid(desk):
    assert desk.provider.receipts("t-fins") == [] and not any(desk.stop_conditions("t-fins").values())


@pytest.mark.parametrize("hours", [40, 72, 200])
def test_expired_approval_cannot_pay_on_another_workers_old_clock(desk, ready, other, hours):
    desk.clock.tick(hours * 60)
    desk.registry.log("t-fins", "simulated_time_passed", "u-operator-1", {"hours": hours})
    assert other.clock.now() < desk.clock.now()
    with pytest.raises(Refused) as e:
        send(other, ready, P["a1"])
    assert "approval_expired" in e.value.codes
    nothing_paid(desk)


def _change(kind, d, c):
    if kind == "decline":
        d.decline(P["r2"], c, d.key(c), "Two settlements add up")
    elif kind == "revise":
        d.revise(P["a1"], c, d.key(c), 100, "A lower amount")
    else:
        d.registry.suspend(P["op"], DISPUTE_AGENT, "Stop now")


@pytest.mark.parametrize("kind", ["decline", "revise", "suspend"])
def test_a_change_between_reading_and_sending_stops_the_refund(desk, ready, other, monkeypatch, kind):
    p = desk.view(P["a1"], ready)["request"]["payload"]
    real, once = desk.writes_paused, [1]

    def last_read_before_sending(tenant):
        if once:
            once.pop()
            _change(kind, other, ready)
        return real(tenant)
    monkeypatch.setattr(desk, "writes_paused", last_read_before_sending)
    with pytest.raises((InvalidState, Refused)):
        desk.execute(P["a1"], ready, desk.key(ready), p["amount_minor"], p["account_ref"])
    assert not once  # the change did land in between
    nothing_paid(desk)


def test_a_stalled_worker_cannot_pay_after_others_moved_on(desk, ready, other):
    """Worker 1 stalls just before the provider. Its claim runs out, worker 2 finds no receipt, a reviewer declines."""
    def stall(point):
        if point != "before_provider":
            return
        other.clock.tick(10)
        other.registry.log("t-fins", "simulated_time_passed", "u-operator-1", {"hours": 0})
        other.registry.suspend(P["op"], DISPUTE_AGENT, "Stop now")
        with pytest.raises(Refused):
            send(other, ready, P["a1"])
        other.decline(P["r2"], ready, other.key(ready), "Two settlements add up")
    desk.fault = stall
    with pytest.raises(InvalidState, match="another worker took this case over"):
        send(desk, ready, P["a1"])
    nothing_paid(desk)
    assert state(desk, ready) == "declined"


def test_recovery_during_a_live_payment_pays_once(desk, ready, other):
    """Recovery releases every claim. The worker it interrupted must notice and stop."""
    def meanwhile(point):
        if point == "before_provider":
            assert recover(other, P["op"])["sent_again"] == [ready]
    desk.fault = meanwhile
    with pytest.raises(InvalidState):
        send(desk, ready, P["a1"])
    assert len(desk.provider.receipts("t-fins")) == 1 and rows(desk, ready) == 1
    assert not any(desk.stop_conditions("t-fins").values())


def test_suspension_after_the_start_still_stops_the_payment(desk, ready, other):
    desk.fault = lambda point: point == "before_provider" and _change("suspend", other, ready)
    with pytest.raises(Refused) as e:
        send(desk, ready, P["a1"])
    assert e.value.codes == ["suspended"]
    nothing_paid(desk)


def test_a_smaller_refund_on_a_large_payment_still_needs_two_approvals(desk):
    c = next(x["case_id"] for x in desk.list(P["a1"]) if x["high_value"] and x["reason"] == "no_settlement_found")
    desk.start(P["a1"], c)
    desk.revise(P["a1"], c, desk.key(c), 199999, "Just below the limit")
    approve(desk, c, P["r1"])
    assert desk.view(P["r1"], c)["waiting_for"] == ["risk_officer"]
    with pytest.raises(Refused):
        send(desk, c, P["a1"])
    nothing_paid(desk)


def test_one_payment_has_one_case(desk):
    case = dict(desk.view(P["a1"], refundable(desk, 1)[0]))
    with pytest.raises(InvalidState, match="already covers this payment"):
        desk.open_case({**case, "case_id": "CASE-999999"})
