# Operations

Meridian Global Group is fictional and the data is synthetic. This runs on one computer. No service level is promised to anyone.

## Service objectives

The targets are proposals for a pilot. The measurements come from one laptop with 20 clients at once
([`bench.json`](../../../reports/stage-24/bench.json), `python -m meridian bench --stage 24`). They say nothing about a hosted service or a real provider.

| Objective | Target | Measured (synthetic · measured) |
|---|---|---|
| Second refunds | 0 | 0. In the load test, 300 requests for 18 approved refunds: 18 paid, 282 got the first receipt back |
| Refunds without a current approval | 0 | 0 of 14 ([workflow_metrics.json](../../../reports/stage-24/workflow_metrics.json)) |
| Ledger equal to the provider's receipts | every day | 14 receipts, 14 ledger rows, $5,812.12 on both sides after the demo run |
| Send or repeat a refund, 95th percentile | 500 ms | 229 ms (median 62 ms, 300 requests, 0 errors). Six runs in a row gave 229 to 368 ms, depending on what else the computer was doing |
| Open a case, 95th percentile | 300 ms | 149 ms (median 103 ms, 300 requests, 0 errors). The same six runs gave 145 to 205 ms |
| Recovery finished after the provider returns | 30 minutes | not measured yet. The demo's 14 simulated minutes count steps, not speed |
| Approval given within one working day | 95% | not measured yet |
| Wrong proposals that reviewers miss | 3.5% or less | not measured yet |

## What to watch

Nothing alerts anyone today. Read these from `GET /api/v1/stage24/metrics` and the **Queue** page. The limits are proposals. Figures: synthetic · measured.

| Signal | In the demo run | Act when |
|---|---|---|
| Stop conditions: second refund, no approval, cross-division read | 0, 0, 0 | any is above 0: suspend the agent and open the [runbook](recovery-runbook.md) |
| Manual exceptions | 3 still open | any is older than one working day |
| Writes paused | 0 | at once |
| Cases handed to a person | 26 of 53 (49.1%) | 10 points above the week before: a file or policy changed |
| A person stepped in | 7 of 53 (13.2%) | rising two weeks in a row |
| Agent spending against its allowance | $13.93 of $40.00 ([spending.json](../../../reports/stage-24/spending.json)) | 80% is used |
| Refunds today against the daily limit | busiest day $3,695.78 of $8,000.00 (the same file) | 85% is used. The app shows this one and logs it once a day. It sends no message |
| Refunds being sent by hand | 0 | any is older than one hour: ask the person, then check the provider |
| Refused requests, by reason | 6, all planned by the script | the same reason comes back every day |
| Wrong proposals reviewers miss, in a weekly test with planted cases | not measured yet | above 3.5%: stop drafting |

**The $40 allowance fits the test, not the plan.** At 1,200 disputes a month the plan itself spends about $295 on steps (synthetic · projected: cash of $3,740
less $2,500 fixed and $945 lost, [business_case.json](../../../reports/stage-24/business_case.json)). The allowance must be set again before a pilot. An agent's
allowance cannot be changed in the app, so this means registering a new version.

![Queue page as the operator sees it: 31 of 53 cases wait, refunds are open, 3 manual exceptions, and forms to run recovery and simulate failures.](screenshots/queue.png)

## Every day

A person does this by hand. No schedule is built.

1. Open **Queue** as **Agent operator**. Work the manual exceptions with the analysts.
2. Run Check A and Check B from the [runbook](recovery-runbook.md#before-you-start). The totals must match to the cent.
3. If something does not match, suspend the agent first and look for the reason second.
4. Take a copy of the database.

## When something fails

| What happens | What the app does | Test |
|---|---|---|
| The same refund is asked for again | the first receipt comes back | `test_replay_exactly_one_effect` |
| Eight copies of a first request arrive at once | one pays | `test_first_execution_raced_over_http_pays_once` |
| The amount or account changed | 409, nothing written | `test_conflicting_payload_refused` |
| Delegation ends after the approval | no refund, and the case says why | `test_delegation_expires_between_approval_and_execution` |
| The allowance is used up | no refund, a person takes the case | `test_exhausted_allowance_refused` |
| The provider is down | writes pause, reads use imported records | `test_invalid_request_and_failed_dependency` |
| The provider is back and nobody has run recovery | writes stay paused | `test_writes_stay_paused_until_recovery` |
| Our worker dies after the provider paid | the refund is recorded from its receipt | `test_outage_24h_crash_after_execution_recovers_from_receipt` |
| Our worker dies before the provider was reached | no receipt, so it is sent once | `test_crash_before_the_provider_was_reached_is_safe_to_send` |
| The process is killed in the middle of a case | it continues from the last saved step | `test_restart_resumes_from_last_step` |
| Two workers take one case | one stops before doing anything | `test_lease_resolves_agent_conflict` |
| The records change after the approval | no refund. The case goes back to a reviewer | `test_approval_ends_when_the_records_change`, `test_records_that_change_just_before_the_payment_stop_it` |
| The day's refunds reach the limit | no refund by the agent. It can go the next day, or a person sends it | `test_daily_limit_to_the_cent`, `test_two_workers_cannot_both_take_the_last_of_the_limit` |
| The agent is in drafting-only mode | it proposes and cannot send | `test_every_agent_starts_by_drafting_only`, `test_drafting_only_over_http` |
| Two people want to send one refund by hand | the second is refused before going to the provider | `test_nobody_else_touches_a_refund_that_a_person_is_sending` |
| A person keys in a wrong amount | recorded as it was paid, and the agent is suspended until somebody has looked | `test_a_wrong_amount_keyed_by_hand_is_recorded_and_raises_the_alarm` |
| Stage 23's file was changed | a small labelled fixture is used instead | `test_changed_upstream_file_falls_back_to_the_labelled_fixture` |

## Back up and restore

Steps and commands: [runbook R6](recovery-runbook.md#r6-the-database-is-lost-and-an-older-copy-is-restored). Drill R6 takes a copy while the app is in use, loses the database, restores the copy, which is two refunds old, and ends with ledger and receipts equal. Restoring on another computer is
not tested. Demo data needs no backup, because `python -m meridian demo` rebuilds it.

## Roll back

- **The agent:** suspend it. Analysts go on by hand from the same case list. Refunds already made stay.
- **Sending only:** on the **Agents** page, press **Stop it from sending**. The agent goes on drafting, and people send by hand. Only a risk officer can switch it back.
- **For good:** retire it. This cannot be undone.
- **The software:** see the [changelog](../../../CHANGELOG.md).

## Who is on call (simulated, design only)

| Hours | First | Then |
|---|---|---|
| Working hours | Agent operations manager | Head of Payments Operations |
| Nights and weekends | Nobody. Writes stay paused until morning, and customers wait | Risk officer, for a stop condition |

Night cover is part of the $1,000 a month that sending would cost (synthetic · projected). Drafting does not need it.
