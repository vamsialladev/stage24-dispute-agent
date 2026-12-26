# Review package

What to inspect, area by area. The company is fictional, all data is synthetic and all roles are simulated.

**Independent review: pending.** No independent person has reviewed this stage. The owner approved [the decisions](../../DECISIONS.md#stage-24-the-dispute-agent) on 2026-12-25. That is not an independent review.

| Area | What to read | What backs it up | Not proven |
|---|---|---|---|
| Business | [Business case](BUSINESS_CASE.md), [decision memo](DECISION_MEMO.md), [product requirements](PRD.md), [people and change](PEOPLE_AND_CHANGE.md) | `test_stage_24_business_case_adds_up`, `test_stage_24_break_evens_are_break_evens`, `test_stage_24_variant_leaves_the_baseline`, `test_public_benchmarks_are_cited` | the savings. They are projections. Nobody has timed an analyst or a reviewer |
| Implementation | [Architecture](ARCHITECTURE.md), [API contract](../../API_CONTRACT.md), the local app | `test_replay_exactly_one_effect`, `test_two_desks_on_one_file_pay_once`, `test_approval_ends_when_the_records_change`, `test_daily_limit_to_the_cent`, `test_sent_by_hand_once_and_recorded_from_the_receipt`, `test_the_ledger_itself_refuses_a_second_refund`, `test_restart_resumes_from_last_step`, `test_refund_over_http_from_start_to_replay` | a real provider, or more than one computer |
| AI and data | [Agent directory](AGENT_DIRECTORY.md), [`workflow_metrics.json`](../../../reports/stage-24/workflow_metrics.json), [`benchmarks.json`](../../../config/benchmarks.json) | `test_policy_lookup_quotes_a_clause_or_says_nothing`, `test_memory_scoped_to_tenant_user_case`, `test_demo_counts_agree_with_each_other`, `test_changed_upstream_file_falls_back_to_the_labelled_fixture` | how many wrong proposals a real reviewer catches. No language model is used, and [Architecture](ARCHITECTURE.md#why-there-is-no-ai-model) says why. No compatibility with MCP or A2A is claimed |
| Operations | [Operations](OPERATIONS.md), [recovery runbook](recovery-runbook.md), [`recovery_drills.json`](../../../reports/stage-24/recovery_drills.json), [`bench.json`](../../../reports/stage-24/bench.json) | `test_acceptance_and_recovery_drills`, `test_scenarios_10_11_12`, `test_outage_over_http_pauses_writes_and_recovers`, `test_keyboard_only_approval`, `test_agent_pages_at_two_widths_without_errors` | hosted load, alerts, night cover, screen-reader use, browsers other than Chromium |
| Leadership | [Decision memo](DECISION_MEMO.md), [people and change](PEOPLE_AND_CHANGE.md), [`decisions.json`](../../../exports/stage-24/decisions.json) | `test_decision_approver_is_not_the_recommender`, `test_policy_change_makes_the_evidence_stale` | approval inside a real company. The people and the disagreements are simulated |
| Public portfolio | [README](../../../README.md), [walkthrough](WALKTHROUGH.md) | `test_stage_24_snapshot_is_clean_read_only_and_linked` | that a reader finds it clear. Nobody has been asked yet |
| Release hygiene | [Security](../../../SECURITY.md), [changelog](../../../CHANGELOG.md), [`hygiene_scan.json`](../../../reports/stage-24/hygiene_scan.json) | `test_stage_24_hygiene_finding_blocks_the_snapshot`, `test_stage24_export_schema`, `test_stage24_manifest_and_checksums`, `test_reset_then_demo_gives_identical_stage_24_files`, `test_the_demo_leaves_ledgerlines_files_unchanged` | anything the scan's patterns do not cover |

Acceptance: 26 of 26 checks. Recovery drills: 63 of 63. Scenarios: 3 of 3 (synthetic · measured, [acceptance.json](../../../reports/stage-24/acceptance.json),
[scenarios_observed.json](../../../reports/stage-24/scenarios_observed.json)). One author wrote the code, the tests and the data, so passing them is not independent proof.

## For a human reviewer

1. Follow the [walkthrough](WALKTHROUGH.md) and try to get two refunds out of one case.
2. Try to approve as the analyst who asked, or as a reviewer from another division.
3. Change **Wrong proposals a reviewer misses** to 4% on the Business case page. Does the answer turn, as the memo says?
4. Pick three figures in the [decision memo](DECISION_MEMO.md) and find them in `reports/stage-24/`.
5. Read the change message in [people and change](PEOPLE_AND_CHANGE.md) as an analyst. Would you believe it?

## Known limits

- In drafting-only mode the app cannot stop somebody who sends a refund without telling it, or who leaves out the reference. The daily reconciliation would show it.
- If the provider ever held two receipts for one case, the agent is suspended, but a person must have the extra payment reversed outside the app. The
  [runbook](recovery-runbook.md#stop-condition-the-provider-holds-two-receipts-for-one-case) says how.
- Personas are not sign-in. The clock and the provider are simulated.
