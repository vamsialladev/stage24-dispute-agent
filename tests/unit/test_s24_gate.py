"""The gate alone: every reason to refuse, and the plain answer for each."""

from __future__ import annotations

import pytest

from meridian.stages.s24_config import config, look_up, policy, required_roles
from meridian.stages.s24_gate import ALLOW, NEXT_STATE, WORDS, Facts, problems, verdict

READY = {"needs_approval": True, "approval": "current", "spent_minor": 2400, "cost_minor": 50, "allowance_minor": 3000}


def test_four_verdicts():
    """In order: wait, approve, duplicate, over budget."""
    assert verdict(Facts(**{**READY, "approval": "none"})) == WORDS["needs_approval"] == "Await human approval"
    assert verdict(Facts(**READY)) == ALLOW == "Allow in simulation"
    assert verdict(Facts(**READY, already_done=True)) == "Duplicate receipt"
    assert verdict(Facts(**{**READY, "spent_minor": 3000})) == "Budget exceeded"


@pytest.mark.parametrize(("change", "code"), [
    ({"suspended": True}, "suspended"), ({"retired": True}, "retired"),
    ({"delegation_live": False}, "delegation_expired"), ({"in_scope": False}, "out_of_scope"),
    ({"already_done": True}, "duplicate"), ({"policy_changed": True}, "stale_policy"),
    ({"approval": "stale_policy"}, "stale_policy"), ({"approval": "stale_payload"}, "stale_payload"),
    ({"approval": "stale_evidence"}, "stale_evidence"), ({"drafts_only": True}, "drafts_only"),
    ({"refund_minor": 2, "refunded_today_minor": 9, "daily_limit_minor": 10}, "over_daily_limit"),
    ({"approval": "approval_expired"}, "approval_expired"), ({"spent_minor": 2951}, "over_allowance"),
    ({"approval": "none"}, "needs_approval"), ({"provider_up": False}, "provider_down")])
def test_each_condition_refuses_alone(change, code):
    assert problems(Facts(**{**READY, **change})) == [code]


def test_every_reason_is_given_not_only_the_first():
    f = Facts(**{**READY, "approval": "none", "spent_minor": 3000}, suspended=True, provider_up=False)
    assert problems(f) == ["suspended", "over_allowance", "needs_approval", "provider_down"]
    assert verdict(f) == "Suspended by owner · Budget exceeded · Await human approval · Provider unavailable"


def test_spending_exactly_the_allowance_is_allowed():
    assert problems(Facts(**{**READY, "spent_minor": 2950})) == []
    assert problems(Facts(**READY, refund_minor=1, refunded_today_minor=9, daily_limit_minor=10)) == []


def test_authority_problems_go_to_a_person_and_never_back_to_the_agent():
    for code in ("approval_expired", "delegation_expired", "over_allowance", "suspended", "retired", "out_of_scope"):
        assert NEXT_STATE[code] == "manual_exception"
    assert {NEXT_STATE[c] for c in ("needs_approval", "stale_policy", "stale_payload", "stale_evidence")} == {
        "awaiting_approval"}
    assert NEXT_STATE["over_daily_limit"] == NEXT_STATE["drafts_only"] == "approved"  # the approval still stands


def test_policy_lookup_quotes_a_clause_or_says_nothing():
    v = config()["initial_policy"]
    assert look_up(v, "no_settlement_found") == {"eligible": True, "clause": "P2", "policy_version": v,
                                                 "text": policy(v)["clauses"]["P2"]}
    assert look_up(v, "score_uncertain")["eligible"] is False
    assert look_up(v, "never seen before") is None


def test_high_value_needs_two_people_from_the_exact_amount():
    assert required_roles("refund-policy-1.0", 199999) == ("reviewer",)
    assert required_roles("refund-policy-1.0", 200000) == ("reviewer", "risk_officer")
    assert required_roles("refund-policy-1.1", 100000) == ("reviewer", "risk_officer")


def test_no_policy_allows_autonomy():
    assert all(p["autonomy_limit_minor"] == 0 for p in config()["policies"].values())
