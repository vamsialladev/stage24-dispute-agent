"""What other programs may rely on. Each small reader uses only the fields it needs."""

from __future__ import annotations

import hashlib
import json

import pytest
from jsonschema import Draft202012Validator

from meridian import paths
from meridian.stages import s24_export, s24_inputs


def schema(name):
    body = json.loads((paths.CONTRACTS / f"stage-24-{name}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(body)
    return Draft202012Validator(body)


@pytest.fixture(scope="module")
def folder(demo24_run):
    return demo24_run[1] / "exports" / "stage-24"


def load(folder, name):
    return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))


def records(folder, name):
    return load(folder, name)["records"]


@pytest.mark.parametrize("name", s24_export.RECORDS)
def test_stage24_export_schema(folder, name):
    errors = [f"{list(e.path)}: {e.message}" for e in schema(name.replace("_", "-")).iter_errors(load(folder, name))]
    assert not errors, errors[:3]
    assert records(folder, name)


def test_stage24_manifest_and_checksums(folder):
    m = load(folder, "manifest")
    assert not list(schema("manifest").iter_errors(m))
    for f in m["files"]:
        raw = (folder / f["name"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == f["sha256"] and len(json.loads(raw)["records"]) == f["count"]
    assert m["fixture_inputs"] == [] and m["inputs"][0]["status"] == "real local export"
    assert s24_export.verify(folder) == []


def test_the_demo_leaves_ledgerlines_files_unchanged(demo24_run):
    """They are input. The run reads the two files, records their checksums and never writes there."""
    manifest = load(demo24_run[1] / "exports" / "stage-24", "manifest")
    used = {f["name"]: f["sha256"] for f in manifest["inputs"][0]["files"]}
    assert set(used) == set(s24_inputs.FILES)
    for name, digest in used.items():
        assert hashlib.sha256((paths.LEDGERLINE / name).read_bytes()).hexdigest() == digest
    assert not (demo24_run[1] / "exports" / "stage-23").exists()


def test_changed_upstream_file_falls_back_to_the_labelled_fixture(tmp_path):
    for p in paths.LEDGERLINE.iterdir():
        (tmp_path / p.name).write_bytes(p.read_bytes())
    (tmp_path / "resolution_proposals.json").write_text('{"records": []}', encoding="utf-8")
    up = s24_inputs.load(tmp_path)
    assert up["fixture"] and up["status"] == "SIMULATED ONLY" and "checksum" in up["fallback_reason"]
    assert up["fixture_inputs"] and len(s24_inputs.disputes(up)) == 12  # small on purpose, and never mixed in
    missing = s24_inputs.load(tmp_path / "nowhere")
    assert missing["fixture"] and str(tmp_path) not in missing["fallback_reason"]


def test_a_reader_can_trace_a_refund_and_the_recovery(folder):
    """Integrated operations: request, approval, receipt and ledger agree, and the outage reads in order."""
    asked = {(r["action_key"], r["payload_hash"]): r for r in records(folder, "action_requests")}
    receipts = {r["receipt_id"]: r for r in records(folder, "receipts")}
    assert len({r["action_key"] for r in receipts.values()}) == len(receipts) == len(
        {r["case_id"] for r in receipts.values()})
    for r in receipts.values():
        q = asked[r["action_key"], r["payload_hash"]]
        assert r["ledger_amount_minor"] == -r["amount_minor"] == -q["payload"]["amount_minor"]
        good = {a["approval_id"]: a for a in q["approvals"] if a["outcome"] == "approved"}
        assert r["approvals"] and set(r["approvals"]) <= set(good)
        for a in r["approvals"]:
            assert good[a]["approver"] not in (q["requested_by"], q["on_behalf_of"])
            assert good[a]["ts"] <= r["executed_at"] < good[a]["expires_at"]
    log = records(folder, "recovery_timeline")
    assert [e["ts"] for e in log] == sorted(e["ts"] for e in log)
    order = [e["what"] for e in log if e["phase"] == "recovery"]
    assert order.index("recorded_from_receipt") < order.index("writes_resumed") < order.index("sent_again")
    assert {e["receipt_id"] for e in log if e["receipt_id"]} <= set(receipts)
    assert all(e["codes"] for e in log if e["phase"] == "manual_exception")


def test_a_reader_can_read_agent_permissions_and_versions(folder):
    """Evidence office: every agent has an owner, a version and a permission list, and decisions cite live evidence."""
    m, ids = load(folder, "manifest"), {e["evidence_id"] for e in records(folder, "evidence")}
    agents = {a["agent_id"]: a for a in records(folder, "agent_registry")}
    assert len(agents) == 3 and {a["agent_status"] for a in agents.values()} == {"active", "retired"}
    for a in agents.values():
        assert a["owner"] and a["version"] and a["actions"] and a["human_approval"] is True and a["history"]
        assert all("not claimed" in p["claim"] for p in a["protocols"])
        assert a["mode"] == "drafts_only" and a["daily_refund_limit_minor"] >= 0  # sending waits for the decision
    for r in records(folder, "action_requests"):
        assert r["action"] in agents[r["agent_id"]]["actions"] and r["policy_version"].startswith("refund-policy-")
    for d in records(folder, "decisions"):
        assert set(d["evidence_ids"]) <= ids and d["approver"] != d["recommender"] and d["dissent"]
    assert m["policy_version"] and m["data_version"]


def test_a_reader_can_benchmark_agent_tasks(folder):
    """Cost office: the same tasks, their right answers and what each one cost."""
    tasks = records(folder, "representative_tasks")
    assert len(tasks) >= 20 and {t["right_answer"] for t in tasks} == {"refund", "no_refund", "hand_over"}
    assert all(t["agent_cost_minor"] > 0 and t["steps"] > 0 for t in tasks)
    wrong = [t for t in tasks if t["agent_answer"] == "propose_refund" and t["right_answer"] == "no_refund"]
    assert wrong and {t["kind"] for t in wrong} == {"partial_noref"}  # the agent's known weakness stays visible


def test_a_reader_gets_labels_and_denominators(folder):
    """People and board offices: rates with both numbers, tied to evidence, with nothing that names a person."""
    ids = {e["evidence_id"] for e in records(folder, "evidence")}
    rows = {m["metric"]: m for m in records(folder, "workflow_metrics")}
    assert {"completion", "escalation", "intervention", "cost_per_successful_task", "duplicate_effects",
            "recovery_time"} <= set(rows)
    assert all(m["evidence_id"] in ids and m["denominator"] > 0 for m in rows.values())
    assert rows["duplicate_effects"]["numerator"] == 0
    for name in s24_export.RECORDS:
        for r in records(folder, name):
            if name != "decisions":
                assert r["origin"] in ("synthetic", "public") and r["status"] in ("measured", "projected", "target")
            assert not r.get("fixture")
