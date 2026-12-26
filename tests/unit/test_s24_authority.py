"""What must still be true when the money goes out: the records the reviewer saw, the day's limit, and who may send."""

from __future__ import annotations

import threading

import pytest

from meridian.core.approvals import AccessError, RoleViolation, TenantViolation
from meridian.core.db import Database
from meridian.core.events import ActionKeyConflict
from meridian.core.ids import payload_hash
from meridian.stages import s24_store
from meridian.stages.s24_config import DISPUTE_AGENT, LOYALTY_AGENT, daily_limit
from meridian.stages.s24_desk import Desk, Refused, WritesPaused
from meridian.stages.s24_drills import bank_record, crash_after_payment, rows
from meridian.stages.s24_metrics import permissions, spending
from meridian.stages.s24_pipeline import approve, key_at_provider, people, refundable, sandbox, send
from meridian.stages.s24_provider import Provider
from meridian.stages.s24_recovery import reconcile, recover
from meridian.stages.shared import InvalidRequest, InvalidState

P = people()
FINS = "t-fins"


def with_records(desk, c):
    """The payment itself, as the bank file has it."""
    case = desk._case(c)
    bank_record(desk, c, "A", case["value_minor"], case["evidence"]["records"][0])


def started_and_approved(desk, n=1):
    out = refundable(desk, n)
    for c in out:
        with_records(desk, c)
        desk.start(P["a1"], c)
        approve(desk, c, P["r1"])
    return out


@pytest.fixture
def desk():
    with sandbox() as d:
        yield d


@pytest.fixture
def ready(desk):
    return started_and_approved(desk)[0]


@pytest.fixture
def other(desk):
    d = Desk(Database(desk.db.path), Provider(desk.provider.path), worker="worker-2")
    yield d
    d.provider.close()
    d.db.close()


def refused(fn):
    with pytest.raises(Refused) as e:
        fn()
    return e.value.codes


def state(desk, c):
    return desk.view(P["a1"], c)["state"]


def alarms(desk):
    return [k for k, v in desk.stop_conditions(FINS).items() if v]


# An approval covers the records the reviewer saw -------------------------------------------------------------------

def ledgerline_event(desk, c):
    """A new ruling in Ledgerline on the same case."""
    from meridian.core import events
    case = desk._case(c)
    with desk.db.tx() as con:
        con.execute("INSERT INTO cases VALUES (?,?,?,?,?,?,?)",
                    (c, FINS, case["customer_id"], case["evidence"]["records"][0], case["value_minor"], "USD",
                     case["opened_at"]))
    events.append(desk.db, tenant=FINS, case_id=c, action_key=f"late:{c}", actor="u-analyst-2", ts=desk.clock.now(),
                  state="open", type_="customer_challenged", payload={})


@pytest.mark.parametrize("change", [lambda d, c: bank_record(d, c, "B", 100), ledgerline_event])
def test_approval_ends_when_the_records_change(desk, ready, change):
    change(desk, ready)
    v = desk.view(P["a1"], ready)
    assert v["approval"] == "stale_evidence" and v["waiting_for"] == ["reviewer"]
    assert refused(lambda: send(desk, ready, P["a1"])) == ["stale_evidence"]
    assert desk.provider.refund_calls == 0 and rows(desk, ready) == 0 and state(desk, ready) == "awaiting_approval"
    approve(desk, ready, P["r1"], "Looked at the new record")
    assert send(desk, ready, P["a1"])["state"] == "settled" and alarms(desk) == []


def test_a_record_of_another_customer_or_division_changes_nothing(desk, ready):
    elsewhere = next(c["case_id"] for c in desk.list(P["a1"])
                     if c["customer_id"] != desk._case(ready)["customer_id"])
    bank_record(desk, elsewhere, "B", 100)
    assert send(desk, ready, P["a1"])["state"] == "settled"


def test_a_reviewer_cannot_approve_records_they_have_not_seen(desk):
    c = refundable(desk, 1)[0]
    with_records(desk, c)
    desk.start(P["a1"], c)
    page = desk.view(P["r1"], c)
    args = (P["r1"], c, desk.key(c), page["request"]["payload_hash"], "Checked", True)
    bank_record(desk, c, "B", 100)
    assert refused(lambda: desk.approve(*args, page["evidence_hash"])) == ["stale_evidence"]
    assert refused(lambda: desk.approve(*args)) == ["stale_evidence"]  # leaving it out does not help
    assert desk.view(P["r1"], c)["approvals"] == []


def test_both_approvals_end_when_the_records_change(desk):
    c = next(x["case_id"] for x in desk.list(P["a1"]) if x["high_value"] and x["reason"] == "no_settlement_found")
    with_records(desk, c)
    desk.start(P["a1"], c)
    approve(desk, c, P["r1"])
    bank_record(desk, c, "B", 100)
    approve(desk, c, P["risk"])
    assert desk.view(P["a1"], c)["waiting_for"] == ["reviewer"]
    assert refused(lambda: send(desk, c, P["a1"])) == ["stale_evidence"]
    approve(desk, c, P["r1"])
    assert send(desk, c, P["a1"])["state"] == "settled"


def test_records_that_change_just_before_the_payment_stop_it(desk, ready, other):
    """The start is written, then another worker imports a settlement. The second check, under the lock, sees it."""
    desk.fault = lambda point: point == "before_provider" and bank_record(other, ready, "B", 100)
    assert refused(lambda: send(desk, ready, P["a1"])) == ["stale_evidence"]
    assert desk.provider.receipts(FINS) == [] and alarms(desk) == []


def test_the_monitor_finds_a_refund_on_changed_records(desk, ready, monkeypatch):
    """Switch the gate's approval check off. The stop condition reads what was stored, so it still notices."""
    bank_record(desk, ready, "B", 100)
    monkeypatch.setattr(desk, "approval_status", lambda *a: "current")
    send(desk, ready, P["a1"])
    assert alarms(desk) == ["without_current_approval"]
    assert desk.registry.agent(DISPUTE_AGENT)["status"] == "suspended"


def test_a_database_from_an_earlier_build_is_refused(tmp_path):
    import sqlite3
    d = Database(tmp_path / "old.db")
    d.conn.executescript("CREATE TABLE leases (x TEXT); CREATE TABLE approvals (approval_id TEXT);")
    with pytest.raises(RuntimeError, match="meridian demo"):
        s24_store.ensure(d)
    d.close()
    sqlite3.connect(tmp_path / "old.db").close()


# The day's limit on refunds -------------------------------------------------------------------------------------------

@pytest.fixture
def amounts():
    with sandbox() as d:
        return [d._case(c)["value_minor"] for c in refundable(d, 3)]


@pytest.mark.parametrize("cents_short", [0, 1])
def test_daily_limit_to_the_cent(amounts, cents_short):
    with sandbox(daily_limit_minor=sum(amounts[:2]) - cents_short) as desk:
        first, second = started_and_approved(desk, 2)
        send(desk, first, P["a1"])
        if cents_short:
            assert refused(lambda: send(desk, second, P["a1"])) == ["over_daily_limit"]
            assert state(desk, second) == "approved" and desk.provider.refund_calls == 1 and rows(desk, second) == 0
        else:
            assert send(desk, second, P["a1"])["state"] == "settled"


def test_daily_limit_starts_again_the_next_day(amounts):
    with sandbox(daily_limit_minor=max(amounts)) as desk:
        first, second = started_and_approved(desk, 2)
        send(desk, first, P["a1"])
        assert refused(lambda: send(desk, second, P["a1"])) == ["over_daily_limit"]
        desk.clock.tick(24 * 60)
        assert send(desk, second, P["a1"])["state"] == "settled"


def test_a_refund_that_may_have_gone_out_counts(amounts):
    """The provider paid the first one and our worker died. Its amount is spoken for until the receipt is checked."""
    with sandbox(daily_limit_minor=max(amounts)) as desk:
        first, second = started_and_approved(desk, 2)
        desk = crash_after_payment(desk, first, P["a1"])
        assert rows(desk, first) == 0
        assert refused(lambda: send(desk, second, P["a1"])) == ["over_daily_limit"]
        got = recover(desk, P["op"])
        assert got["recovered_from_receipt"] == [first] and got["sent_again"] == []
        assert got["manual_exceptions"][0]["codes"] == ["over_daily_limit"] and len(desk.provider.receipts(FINS)) == 1


def test_a_refund_that_never_reached_the_provider_does_not_count(amounts):
    def die(point):
        if point == "before_provider":
            raise SystemExit
    with sandbox(daily_limit_minor=max(amounts)) as desk:
        first, second = started_and_approved(desk, 2)
        desk.fault = die
        with pytest.raises(SystemExit):
            send(desk, first, P["a1"])
        later = Desk(desk.db, desk.provider, worker="worker-2")
        later.clock.tick(10)
        day = later.clock.now()[:10]
        assert later.refunded_today(FINS, day) == amounts[0]
        assert later._ask_for_receipt(later._case(first), P["op"]) is None
        assert later.refunded_today(FINS, day) == 0
        assert send(later, second, P["a1"])["state"] == "settled"


def test_two_workers_cannot_both_take_the_last_of_the_limit(amounts):
    with sandbox(daily_limit_minor=max(amounts[:2])) as desk:
        cases = started_and_approved(desk, 2)
        two = Desk(Database(desk.db.path), Provider(desk.provider.path), worker="worker-2")
        answers, gate = [], threading.Barrier(2)

        def go(d, c):
            gate.wait(10)
            try:
                answers.append(send(d, c, P["a1"])["state"])
            except Refused as exc:
                answers.append(exc.codes)
        threads = [threading.Thread(target=go, args=x) for x in zip((desk, two), cases, strict=True)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        two.provider.close()
        two.db.close()
        assert sorted(answers, key=str) == [["over_daily_limit"], "settled"]
        assert len(desk.provider.receipts(FINS)) == 1


def test_refunds_sent_by_hand_use_the_limit_but_are_not_stopped_by_it(amounts):
    with sandbox(daily_limit_minor=max(amounts)) as desk:
        a, b, c = started_and_approved(desk, 3)
        by_hand(desk, a)
        assert refused(lambda: send(desk, b, P["a1"])) == ["over_daily_limit"]
        assert by_hand(desk, b)["source"] == "sent_by_hand"  # an approved refund always has a way out
        desk.take(P["a1"], c, desk.key(c))
        assert desk.refunded_today(FINS, desk.clock.now()[:10]) == sum(amounts)


def alerts(desk):
    return [e["detail"] for e in desk.registry.history(FINS, DISPUTE_AGENT, ("daily_limit_alert",))]


def test_the_limit_is_a_setting(monkeypatch):
    monkeypatch.delenv("MERIDIAN_DAILY_REFUND_LIMIT", raising=False)
    monkeypatch.delenv("MERIDIAN_DAILY_REFUND_ALERT_PERCENT", raising=False)
    assert daily_limit() == {"amount_minor": 800000, "alert_percent": 85}
    with sandbox() as desk:  # already registered when the setting changes
        limit = lambda a: desk.registry.agent(a)["daily_refund_limit_minor"]  # noqa: E731
        assert (limit(DISPUTE_AGENT), limit(LOYALTY_AGENT)) == (800000, 0)
        monkeypatch.setenv("MERIDIAN_DAILY_REFUND_LIMIT", "0.01")
        c, = started_and_approved(desk)
        assert refused(lambda: send(desk, c, P["a1"])) == ["over_daily_limit"] and desk.provider.refund_calls == 0
        monkeypatch.setenv("MERIDIAN_DAILY_REFUND_LIMIT", "9000")
        send(desk, c, P["a1"])
        started = next(e for e in desk.events(desk._case(c)) if e["type"] == "refund_started")
        assert started["payload"]["daily_limit_minor"] == 900000  # the limit in force stays on record


@pytest.mark.parametrize(("name", "value"), [
    *(("MERIDIAN_DAILY_REFUND_LIMIT", v) for v in ("", "none", "-1", "7,000", "$7000", "7000.5", "1e9", "inf")),
    *(("MERIDIAN_DAILY_REFUND_ALERT_PERCENT", v) for v in ("", "0", "101", "80%", "0.8"))])
def test_a_bad_setting_stops_the_app_and_never_means_no_limit(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=name), sandbox():
        pass


@pytest.mark.parametrize(("refunded", "alert"), [(626644, False), (679999, False), (680000, True), (800000, True)])
def test_default_alert_is_quiet_on_an_average_day(monkeypatch, refunded, alert):
    """The plan's average day is $5,812.12 / 53 disputes x 1,200 a month / 21 working days = $6,266.44."""
    monkeypatch.delenv("MERIDIAN_DAILY_REFUND_LIMIT", raising=False)
    monkeypatch.delenv("MERIDIAN_DAILY_REFUND_ALERT_PERCENT", raising=False)
    assert round(581212 / 53 * 1200 / 21) == 626644
    with sandbox() as desk:
        monkeypatch.setattr(desk, "refunded_today", lambda *a: refunded)
        assert desk.daily_use(FINS, DISPUTE_AGENT, "2027-01-04")["alert"] is alert


@pytest.mark.parametrize("cent_over", [0, 1])
def test_alert_at_80_percent_to_the_cent(amounts, cent_over, monkeypatch):
    monkeypatch.setenv("MERIDIAN_DAILY_REFUND_ALERT_PERCENT", "80")
    limit = amounts[0] * 5 // 4 + cent_over
    with sandbox(daily_limit_minor=limit) as desk:
        first, = started_and_approved(desk)
        assert alerts(desk) == []
        send(desk, first, P["a1"])
        assert [(a["refunded_minor"], a["limit_minor"]) for a in alerts(desk)] == ([] if cent_over else
                                                                                   [(amounts[0], limit)])
        shown = next(a for a in spending(desk)["agents"] if a["agent_id"] == DISPUTE_AGENT)
        assert shown["daily_limit_alert"] is not bool(cent_over)


def test_alert_comes_once_a_day_and_does_not_stop_the_agent(amounts, monkeypatch):
    monkeypatch.setenv("MERIDIAN_DAILY_REFUND_ALERT_PERCENT", "1")  # so that any one of these refunds reaches it
    with sandbox(daily_limit_minor=sum(amounts)) as desk:
        a, b, c = started_and_approved(desk, 3)
        by_hand(desk, a)  # a refund that a person sends counts too
        send(desk, b, P["a1"])
        assert len(alerts(desk)) == 1 and alarms(desk) == []
        desk.clock.tick(24 * 60)
        send(desk, c, P["a1"])
        assert len({x["day"] for x in alerts(desk)}) == len(alerts(desk)) == 2
        assert desk.registry.agent(DISPUTE_AGENT)["status"] == "active"


def test_spending_report_shows_the_limit_and_each_day(desk, ready, monkeypatch):
    monkeypatch.setenv("MERIDIAN_DAILY_REFUND_LIMIT", "5000")
    send(desk, ready, P["a1"])
    r = spending(desk)
    a = next(x for x in r["agents"] if x["agent_id"] == DISPUTE_AGENT)
    paid = desk._case(ready)["value_minor"]
    assert (a["daily_refund_limit_minor"], a["refunded_today_minor"], a["mode"]) == (500000, paid, "may_send")
    assert [(d["refunds"], d["amount_minor"]) for d in r["refunded_by_day"]] == [(1, paid)]


# Drafting only --------------------------------------------------------------------------------------------------------

def by_hand(desk, c, who="a1", **typed):
    desk.take(P[who], c, desk.key(c))
    key_at_provider(desk, P[who], c, **typed)
    return desk.confirm(P[who], c, desk.key(c))


@pytest.fixture
def drafting():
    with sandbox(may_send=False) as d:
        yield d


def test_every_agent_starts_by_drafting_only(drafting):
    assert {a["mode"] for a in drafting.registry.agents()} == {"drafts_only"}
    c = started_and_approved(drafting)[0]
    assert refused(lambda: send(drafting, c, P["a1"])) == ["drafts_only"]
    assert state(drafting, c) == "approved" and drafting.provider.refund_calls == 0
    row = next(r for r in permissions(drafting) if (r["agent_id"], r["action"]) == (DISPUTE_AGENT, "issue_refund"))
    assert row["allowed"] == "drafts only"


def test_only_a_risk_officer_lets_an_agent_send(drafting):
    mode = drafting.registry.set_mode
    for who in ("a1", "r1", "op"):
        with pytest.raises(RoleViolation):
            mode(P[who], DISPUTE_AGENT, "may_send", "I want it to send")
    with pytest.raises(TenantViolation):
        mode(P["h1"], DISPUTE_AGENT, "drafts_only", "Not my division")
    with pytest.raises(InvalidRequest):
        mode(P["risk"], DISPUTE_AGENT, "autonomous", "Nobody approves")
    with pytest.raises(InvalidRequest):
        mode(P["risk"], DISPUTE_AGENT, "may_send", "")
    assert mode(P["risk"], DISPUTE_AGENT, "may_send", "Every condition is met")["mode"] == "may_send"
    assert mode(P["a1"], DISPUTE_AGENT, "drafts_only", "Too many mistakes")["mode"] == "drafts_only"
    kinds = [e["type"] for e in drafting.registry.agent(DISPUTE_AGENT)["history"]]
    assert kinds == ["registered", "sending_allowed", "drafts_only"]
    drafting.registry.retire(P["op"], DISPUTE_AGENT, "Replaced by a newer one")
    with pytest.raises(InvalidState):
        mode(P["risk"], DISPUTE_AGENT, "may_send", "Bring it back")


def test_an_agent_without_the_refund_action_can_never_be_let_loose(drafting):
    from meridian.core.approvals import Identity
    risk = Identity("u-hosp-risk", "Risk", "risk_officer", "t-hosp")
    with pytest.raises(InvalidState, match="never given"):
        drafting.registry.set_mode(risk, LOYALTY_AGENT, "may_send", "It should refund too")


def test_switch_to_drafting_just_before_the_payment_stops_it(desk, ready, other):
    desk.fault = lambda point: point == "before_provider" and other.registry.set_mode(
        P["op"], DISPUTE_AGENT, "drafts_only", "Stop sending now")
    assert refused(lambda: send(desk, ready, P["a1"])) == ["drafts_only"]
    assert desk.provider.receipts(FINS) == []


def test_sent_by_hand_once_and_recorded_from_the_receipt(drafting):
    c = started_and_approved(drafting)[0]
    done = by_hand(drafting, c)
    assert done["source"] == "sent_by_hand" and done["amount_minor"] == drafting._case(c)["value_minor"]
    assert drafting.confirm(P["a1"], c, drafting.key(c))["replayed"] is True
    drafting.registry.set_mode(P["risk"], DISPUTE_AGENT, "may_send", "Every condition is met")
    assert send(drafting, c, P["a1"])["receipt_id"] == done["receipt_id"]  # the agent gets the same receipt
    with pytest.raises(InvalidState):
        drafting.take(P["op"], c, drafting.key(c))
    assert rows(drafting, c) == 1 and len(drafting.provider.receipts(FINS)) == 1 and alarms(drafting) == []
    books = reconcile(drafting, P["op"])
    assert not any(books[k] for k in ("missing_from_ledger", "missing_receipt", "different_amount"))


def test_a_person_needs_the_same_current_approval(drafting):
    c = refundable(drafting, 1)[0]
    with_records(drafting, c)
    drafting.start(P["a1"], c)
    key = drafting.key(c)
    assert refused(lambda: drafting.take(P["a1"], c, key)) == ["needs_approval"]
    approve(drafting, c, P["r1"])
    bank_record(drafting, c, "B", 100)
    assert refused(lambda: drafting.take(P["a1"], c, key)) == ["stale_evidence"]
    approve(drafting, c, P["r1"])
    drafting.clock.tick(37 * 60)
    assert refused(lambda: drafting.take(P["a1"], c, key)) == ["approval_expired"]
    for who, err in (("r1", RoleViolation), ("h1", TenantViolation)):
        with pytest.raises(err):
            drafting.take(P[who], c, key)
    with pytest.raises(ActionKeyConflict):
        drafting.take(P["a1"], c, "refund:CASE-000001")
    assert drafting.provider.refund_calls == 0


def test_nobody_else_touches_a_refund_that_a_person_is_sending(desk, ready):
    key = desk.key(ready)
    desk.take(P["a1"], ready, key)
    assert desk.take(P["a1"], ready, key)["replayed"] is True
    v = desk.view(P["r2"], ready)
    for act in (lambda: send(desk, ready, P["op"]), lambda: desk.take(P["op"], ready, key),
                lambda: desk.decline(P["r2"], ready, key, "Changed my mind"),
                lambda: desk.revise(P["a1"], ready, key, 100, "A lower amount"),
                lambda: desk.approve(P["r2"], ready, key, v["request"]["payload_hash"], "Again", True,
                                     v["evidence_hash"]),
                lambda: desk.confirm(P["a1"], ready, key)):  # the provider has no receipt yet
        with pytest.raises(InvalidState):
            act()
    with pytest.raises(AccessError):
        desk.confirm(P["a2"], ready, key)
    got = recover(desk, P["op"])
    assert got["sent_again"] == [] and state(desk, ready) == "sending_by_hand" and desk.provider.refund_calls == 0
    assert {"case_id": ready, "state": "sending_by_hand", "amount_minor": desk._case(ready)["value_minor"]} \
        in got["unresolved"]


def test_given_back_only_if_the_provider_has_no_receipt(drafting):
    c, paid = started_and_approved(drafting, 2)
    drafting.take(P["a1"], c, drafting.key(c))
    assert drafting.give_back(P["a1"], c, drafting.key(c), "Called away")["state"] == "approved"
    assert by_hand(drafting, c, "op")["state"] == "settled"  # somebody else picks it up
    drafting.take(P["a1"], paid, drafting.key(paid))
    key_at_provider(drafting, P["a1"], paid)
    assert drafting.give_back(P["a1"], paid, drafting.key(paid), "I did not send it")["source"] == "sent_by_hand"
    assert rows(drafting, paid) == 1 and len(drafting.provider.receipts(FINS)) == 2


def test_a_wrong_amount_keyed_by_hand_is_recorded_and_raises_the_alarm(drafting):
    c = started_and_approved(drafting)[0]
    amount = drafting._case(c)["value_minor"]
    got = by_hand(drafting, c, amount_minor=amount * 10)
    assert got["amount_minor"] == amount * 10  # the books show what was paid, not what was meant
    assert got["payload_hash"] == payload_hash({**drafting.view(P["a1"], c)["request"]["payload"],
                                                "amount_minor": amount * 10})
    assert alarms(drafting) == ["without_current_approval"]
    assert drafting.registry.agent(DISPUTE_AGENT)["status"] == "suspended"


def test_outage_while_a_person_is_sending(drafting):
    c, sent = started_and_approved(drafting, 2)
    for x in (c, sent):
        drafting.take(P["a1"], x, drafting.key(x))
    key_at_provider(drafting, P["a1"], sent)
    drafting.provider.switch(False)
    for act in (lambda: key_at_provider(drafting, P["a1"], c),
                lambda: drafting.confirm(P["a1"], sent, drafting.key(sent)),
                lambda: drafting.give_back(P["a1"], c, drafting.key(c), "The screen is down")):
        with pytest.raises(WritesPaused):
            act()
    assert state(drafting, sent) == "sending_by_hand" and rows(drafting, sent) == 0
    drafting.provider.switch(True)
    got = recover(drafting, P["op"])
    assert got["recovered_from_receipt"] == [sent] and state(drafting, c) == "sending_by_hand"
    assert drafting.receipt(FINS, drafting.key(sent))["source"] == "sent_by_hand" and alarms(drafting) == []


def test_recovery_leaves_approved_refunds_for_people_while_drafting(drafting):
    c = started_and_approved(drafting)[0]
    before = drafting.db.count("agent_events")
    got = recover(drafting, P["op"])
    assert got["sent_again"] == [] == got["manual_exceptions"] and state(drafting, c) == "approved"
    assert drafting.db.count("agent_events") == before and drafting.provider.refund_calls == 0
