"""The whole of Stage 24: the demo, its reports, the acceptance drills, the scenarios and a real process restart."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from meridian import cli, paths
from meridian.core import evidence, scenario
from meridian.core.db import NotSynthetic
from meridian.stages import s24_business_case, s24_drills, s24_pipeline, s24_scenarios, s24_store, shared
from meridian.stages.s24_config import DISPUTE_AGENT, config
from meridian.web import snapshot

P = s24_pipeline.people()


def report(run, name):
    return json.loads((run[1] / "reports" / "stage-24" / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("sid", s24_scenarios.STAGE_SCENARIOS)
def test_scenarios_10_11_12(sid):
    r = s24_scenarios.run(sid)
    assert r["passed"], r["differences"]
    assert r["baseline_unchanged"] and r["customer_impact"] and r["recovery"]
    assert "observed" not in json.loads((paths.SCENARIO_FIXTURES / f"{sid}.json").read_text(encoding="utf-8"))


def test_stage_24_scenario_difference_is_reported(monkeypatch):
    monkeypatch.setattr(s24_scenarios, "observe", lambda *_: {"receipts": 2})
    r = s24_scenarios.run("12")
    assert not r["passed"] and r["differences"]["receipts"] == {"expected": 1, "observed": 2}


@pytest.mark.parametrize("did", [*s24_drills.ACCEPTANCE, *s24_drills.RECOVERY])
def test_acceptance_and_recovery_drills(did):
    out = s24_drills.run({did: {**s24_drills.ACCEPTANCE, **s24_drills.RECOVERY}[did]})
    assert out["passed"] == 1, [c for c in out["drills"][0]["checks"] if not c["passed"]]
    assert out["checks"] >= 3


CHILD = """
import os, sys
from pathlib import Path
from meridian.stages.s24_pipeline import open_desk, people, send
desk = open_desk(Path(sys.argv[1]))
desk.fault = lambda point: os._exit(9) if point == sys.argv[3] else None
who = people()["a1"]
desk.start(who, sys.argv[2]) if sys.argv[4] == "start" else send(desk, sys.argv[2], who)
"""


def child(db, case, point, what):
    """Another Python process that is killed at `point`: no cleanup, no commit, no lease release."""
    env = {**os.environ, "PYTHONPATH": str(paths.ROOT)}
    return subprocess.run([sys.executable, "-c", CHILD, str(db), case, point, what], env=env, timeout=60).returncode


def test_restart_resumes_from_last_step(tmp_path):
    db = tmp_path / "restart.db"
    s24_pipeline.fresh(db)
    desk = s24_pipeline.open_desk(db)
    case = s24_pipeline.refundable(desk, 1)[0]
    desk.registry.delegate(P["a1"], DISPUTE_AGENT, 24)
    s24_pipeline.close(desk)

    assert child(db, case, "investigated", "start") == 9
    desk = s24_pipeline.open_desk(db, worker="worker-2")
    before = [e["event_id"] for e in desk.view(P["a1"], case)["events"]]
    spent = desk.registry.spent(DISPUTE_AGENT)
    assert desk.view(P["a1"], case)["state"] == "investigated"
    desk.clock.tick(6)  # the dead worker's claim runs out
    assert desk.start(P["a1"], case)["state"] == "awaiting_approval"
    events = desk.view(P["a1"], case)["events"]
    assert [e["event_id"] for e in events][:len(before)] == before
    assert len({e["type"] for e in events}) == len(events)  # no step ran twice
    cost = config()["step_cost_minor"]
    assert desk.registry.spent(DISPUTE_AGENT) - spent == cost["look_up_policy"] + cost["propose_refund"]
    s24_pipeline.approve(desk, case, P["r1"])
    s24_pipeline.close(desk)

    assert child(db, case, "after_provider", "send") == 9
    desk = s24_pipeline.open_desk(db, worker="worker-3")
    try:
        assert desk.view(P["a1"], case)["state"] == "refund_started" and s24_drills.rows(desk, case) == 0
        desk.clock.tick(6)
        r = s24_pipeline.send(desk, case, P["a1"])
        assert r["source"] == "receipt_after_crash" and s24_drills.rows(desk, case) == 1
        assert len(desk.provider.receipts("t-fins")) == 1
    finally:
        s24_pipeline.close(desk)


def test_demo_counts_agree_with_each_other(demo24_run):
    out = demo24_run[0]
    m = out["results"]["metrics"]
    w, t = m["t-fins"], out["play"]["timeline"]
    assert w["started"] == sum(w["states"].values()) == 53 and m["t-hosp"]["started"] == 8
    assert w["duplicate_effects"] == 0 and m["replays"]["sent"] >= 20
    assert w["completion"]["numerator"] == w["states"]["settled"] + w["states"]["declined"]
    assert t["recovered_from_receipt"] and t["sent_again"] and t["manual_exceptions"] and t["unresolved"]
    assert not any(t["stop_conditions"].values())
    assert out["play"]["second_recovery"]["sent_again"] == []
    assert report(demo24_run, "acceptance")["passed"] == 3 and report(demo24_run, "recovery_drills")["passed"] == 9


def test_spending_reconciles_to_the_allowance(demo24_run):
    desk = s24_pipeline.open_desk(demo24_run[2])
    try:
        for a in report(demo24_run, "spending")["agents"]:
            entries = desk.db.rows("SELECT amount_minor FROM agent_spend WHERE agent_id = ?", (a["agent_id"],))
            assert sum(e["amount_minor"] for e in entries) == a["spent_minor"]
            assert sum(s["times"] for s in a["by_step"]) == len(entries)
            assert a["spent_minor"] + a["left_minor"] == a["allowance_minor"] and a["left_minor"] >= 0
    finally:
        s24_pipeline.close(desk)


def test_saved_metrics_equal_the_database(demo24_run):
    from meridian.stages import s24_metrics
    desk = s24_pipeline.open_desk(demo24_run[2])
    try:
        assert s24_metrics.workflow(desk, P["op"]) == report(demo24_run, "workflow_metrics")["t-fins"]
    finally:
        s24_pipeline.close(desk)


def test_reset_then_demo_gives_identical_stage_24_files(demo_run, demo24_run, tmp_path, monkeypatch):
    import shutil
    shutil.copytree(demo_run[1], tmp_path, dirs_exist_ok=True)
    monkeypatch.setenv("MERIDIAN_OUT", str(tmp_path))
    s24_pipeline.demo(tmp_path / "demo.db")
    for kind in ("reports", "exports"):
        a, b = (r / kind / "stage-24" for r in (demo24_run[1], tmp_path))
        assert {p.name: p.read_bytes() for p in a.iterdir()} == {p.name: p.read_bytes() for p in b.iterdir()}


def test_stage_24_refuses_a_second_run_and_a_foreign_database(demo24_run, tmp_path, monkeypatch):
    from helpers import copy_db
    db = copy_db(demo24_run[2], tmp_path / "again.db")
    monkeypatch.setenv("MERIDIAN_DB", str(db))
    monkeypatch.setenv("MERIDIAN_OUT", str(tmp_path))
    with pytest.raises(RuntimeError, match="already run"):
        s24_pipeline.demo(db)
    assert cli.main(["reset"]) == 0 and not db.exists() and not paths.provider_path(db).exists()
    (tmp_path / "bad.db").write_bytes(b"not a database at all, but long enough to look at")
    with pytest.raises((NotSynthetic, Exception)):
        s24_store.restore(tmp_path / "bad.db", tmp_path / "x.db")


# Business case --------------------

def test_stage_24_business_case_adds_up(demo24_run):
    b = report(demo24_run, "business_case")
    o = b["options"]
    assert o["manual"]["monthly_gain_minor"] == 0
    gain = o["agent_sends"]["monthly_gain_minor"] - o["agent_drafts"]["monthly_gain_minor"]
    assert abs(gain - b["sending_step"]["monthly_gain_minor"]) <= 1
    extra = o["agent_sends"]["one_time_minor"] - o["agent_drafts"]["one_time_minor"]
    assert extra == b["sending_step"]["one_time_minor"]
    assert o["full_autonomy"]["monthly_gain_minor"] < 0 < o["agent_drafts"]["monthly_gain_minor"]
    assert o["agent_drafts"]["cash_change_minor"] < 0  # time saved is not cash, and the page says so
    assert b["label"] == "synthetic · projected"


def test_stage_24_break_evens_are_break_evens(demo24_run, monkeypatch):
    monkeypatch.setenv("MERIDIAN_OUT", str(demo24_run[1]))
    b = report(demo24_run, "business_case")
    a, miss = b["assumptions"], b["drafting_break_even"]["reviewer_miss_bp"]
    def drafting(x):
        return s24_business_case.what_if({**a, "reviewer_miss_bp": x})["options"]["agent_drafts"]["monthly_gain_minor"]
    assert drafting(miss) > 0 > drafting(miss + 10)  # it pays at the published figure, not one step on
    n = b["sending_break_even"]["monthly_disputes"]
    def months(x):
        return s24_business_case.what_if({**a, "monthly_disputes": x})["sending_step"]["payback_months"]
    assert months(n) <= 24 < months(n - 200)


def test_stage_24_variant_leaves_the_baseline(demo24_run, tmp_path):
    from helpers import copy_db
    db = shared.open_store(copy_db(demo24_run[2], tmp_path / "v.db"))
    try:
        s = s24_business_case.store_scenario(db)
        before = scenario.get(db, scenario.BASELINE_ID)
        v = scenario.variant(db, s["scenario_id"], {"monthly_disputes": 600}, "2027-01-04T09:00:00Z")
        assert v["scenario_id"] != s["scenario_id"] and scenario.get(db, scenario.BASELINE_ID) == before
        assert scenario.get(db, s["scenario_id"])["assumptions"]["monthly_disputes"] == 1200
    finally:
        db.close()


def test_policy_change_makes_the_evidence_stale(demo24_run, tmp_path):
    from helpers import copy_db
    desk = s24_pipeline.open_desk(copy_db(demo24_run[2], tmp_path / "p.db"))
    try:
        now = desk.clock.now()
        assert all(evidence.is_current(e, now) for e in evidence.all_records(desk.db, "EV-24"))
        desk.registry.activate_policy(P["risk"], "refund-policy-1.1", "Lower high-value line")
        assert not any(evidence.is_current(e, now) for e in evidence.all_records(desk.db, "EV-24")
                       if e["policy_version"] == "refund-policy-1.0")
    finally:
        s24_pipeline.close(desk)


# Public snapshot --------------------

@pytest.fixture
def built(demo24_run, monkeypatch):
    monkeypatch.setenv("MERIDIAN_OUT", str(demo24_run[1]))
    return snapshot.build_24(demo24_run[2])


def test_stage_24_snapshot_is_clean_read_only_and_linked(built):
    import re
    assert snapshot.scan(built) == [] and sum(n.startswith("case-") for n in built) == 53
    for name, text in built.items():
        if name.endswith(".html"):
            assert "<form" not in text and "/api/" not in text and "Fictional company, synthetic data" in text
            for href in re.findall(r'(?:href|src)="([^"#?]+)', text):
                assert href.startswith("data:") or href in built, f"{name} links to missing {href}"


def test_stage_24_hygiene_finding_blocks_the_snapshot(monkeypatch, tmp_path):
    monkeypatch.setenv("MERIDIAN_OUT", str(tmp_path))
    monkeypatch.setattr(snapshot, "build_24", lambda _=None: {"index.html": "synthetic data C:\\Users\\someone\\x"})
    assert snapshot.write(stage=24) and not (tmp_path / "dist").exists()


def test_reviewer_sees_both_halves_of_every_split_payment(demo24_run, tmp_path):
    """The check asks for two settlements that add up. The page must list them, or nobody can do the check."""
    from itertools import combinations

    from helpers import copy_db
    desk = s24_pipeline.open_desk(copy_db(demo24_run[2], tmp_path / "v.db"))
    try:
        proposed = [v for v in (desk.view(P["r1"], c["case_id"]) for c in desk.list(P["r1"])) if v["request"]]
        split = {v["case_id"] for v in proposed if any(
            a["amount_minor"] + b["amount_minor"] == v["value_minor"] and a["reference"] == b["reference"]
            for a, b in combinations(v["settlements"]["nearby"], 2))}
        assert len(split) == 8 and split == {v["case_id"] for v in proposed if v["state"] == "declined"}
        assert max(len(v["settlements"]["nearby"]) for v in proposed) <= 20
    finally:
        s24_pipeline.close(desk)


def test_a_record_read_from_another_division_is_a_stop_condition(demo24_run, tmp_path):
    from helpers import copy_db
    desk = s24_pipeline.open_desk(copy_db(demo24_run[2], tmp_path / "v.db"))
    try:
        assert not any(desk.stop_conditions("t-fins").values())
        foreign = "BNK-999999"
        with desk.db.tx() as c:
            c.execute("INSERT INTO feed_records SELECT ?, 't-hosp', feed, customer_id, raw, amount_minor, fee_minor, "
                      "currency, booked_on, reference, payee, imported_at FROM feed_records LIMIT 1", (foreign,))
        case = desk._case(desk.list(P["a1"])[0]["case_id"])
        desk.record(case, "investigated", "investigated", DISPUTE_AGENT, {"records_read": [foreign]})
        assert desk.check_stop_conditions("t-fins")
        assert desk.registry.agent(DISPUTE_AGENT)["status"] == "suspended"
    finally:
        s24_pipeline.close(desk)
