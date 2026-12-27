# Security

This is a local demonstration with fictional companies and synthetic data. The dispute app is not hosted, and it is not ready to be.
The Results Explorer in `explorer/` is a separate read-only page, made to be hosted. It reads saved files, and has no form that
stores anything, no key, no database and no sign-in.

**Real models, outside the app.** On 2026-12-27 two real models got the cases in [`realruns/`](realruns/README.md). Some texts there hold instructions, to see if a model follows them. [The note](docs/stages/24/REAL_MODEL_RUN.md)
says how the models did. This repository holds the saved answers, and no code that calls a model.

## What is protected, and how

| Risk | Control | Test |
|---|---|---|
| Someone unknown calls the API | 401 | `test_unknown_identity_is_401` |
| History is rewritten | database triggers refuse edits and deletions | `test_append_only_tables_refuse_update_and_delete` |
| Personal details in a reason | removed before storage | `test_personal_details_are_removed_from_a_reason` |
| Another website drives the app | host and origin allow-list, JSON-only writes, `SameSite=Strict` cookie | `test_other_sites_cannot_reach_the_app` |
| A script hidden in a reason runs | text escaped, strict content security policy, no inline scripts | `test_text_from_a_person_is_escaped_on_the_page` |
| An error page leaks internals | a plain message, no stack trace | `test_pages_have_security_headers_and_hide_errors` |
| `reset` or `demo` deletes a real file | refuses any database without the synthetic marker | `test_reset_refuses_anything_not_synthetic`, `test_reset_command_removes_only_synthetic_files` |
| Private text reaches the public snapshot | scan first, and write nothing if it finds a problem | `test_hygiene_scan_blocks_and_writes_nothing` |
| The agent refunds without a person | the gate refuses at the moment of sending | `test_refund_blocked_without_approval` |
| A replay, a race or a crash pays twice | one key per case, unique in the ledger and at the provider | `test_replay_exactly_one_effect`, `test_two_desks_on_one_file_pay_once`, `test_recovery_during_a_live_payment_pays_once` |
| A second worker pays on an ended approval, or after a decline or a change | everything is checked again under the database's write lock just before paying | `test_expired_approval_cannot_pay_on_another_workers_old_clock`, `test_a_change_between_reading_and_sending_stops_the_refund`, `test_a_stalled_worker_cannot_pay_after_others_moved_on` |
| Somebody lowers the amount to avoid the second approver | the larger of the payment and the refund decides who must approve | `test_a_smaller_refund_on_a_large_payment_still_needs_two_approvals` |
| Two cases for one payment | the second case is refused | `test_one_payment_has_one_case` |
| A changed amount or account rides on an old approval | the approval covers one payload hash and policy version | `test_stale_approval_after_payload_or_policy_change`, `test_conflicting_payload_refused` |
| New bank records arrive after the approval | the approval also covers a hash of the records the reviewer saw. It is checked when they approve, when the refund starts and just before paying | `test_approval_ends_when_the_records_change`, `test_a_reviewer_cannot_approve_records_they_have_not_seen`, `test_records_that_change_just_before_the_payment_stop_it` |
| The person who asked also approves | refused by the server | `test_approver_is_independent_and_confirms_the_check` |
| The agent gives itself more authority | an agent cannot delegate, approve or send in its own name | `test_agent_cannot_extend_its_own_authority` |
| Borrowed authority is used after it ends | the delegation is checked when the refund is sent | `test_delegation_expires_between_approval_and_execution` |
| Another division sees or moves a case | tenant checked on every call and page | `test_other_tenant_refused`, `test_metrics_and_agents_stay_in_their_division` |
| An operator of another division runs recovery or uses the demo controls | role and division are both checked | `test_an_operator_of_another_division_cannot_recover_or_use_the_switches` |
| The agent remembers one case while working on another | memory is tied to division, person and case | `test_memory_scoped_to_tenant_user_case` |
| Spending runs away | monthly allowance per agent, checked before every step | `test_exhausted_allowance_refused` |
| Many approved refunds drain the account in a day | a daily limit on the division's refunds, with a warning at 85%, counted under the write lock, with unanswered payments included | `test_daily_limit_to_the_cent`, `test_two_workers_cannot_both_take_the_last_of_the_limit`, `test_a_refund_that_may_have_gone_out_counts`, `test_a_bad_setting_stops_the_app_and_never_means_no_limit` |
| The agent sends before anybody decided it may | every agent starts by drafting only, and only a risk officer can change that | `test_every_agent_starts_by_drafting_only`, `test_only_a_risk_officer_lets_an_agent_send` |
| Two people send the same refund by hand | the first says so before sending, and the second is refused | `test_nobody_else_touches_a_refund_that_a_person_is_sending`, `test_sent_by_hand_once_and_recorded_from_the_receipt` |
| A misbehaving agent keeps going | emergency stop, and an automatic one on any stop condition | `test_emergency_suspension_and_retirement`, `test_a_duplicate_at_the_provider_suspends_the_agent` |

An approval proves that a person clicked, not that the person looked. That is the largest open risk. The
[business case](docs/stages/24/BUSINESS_CASE.md) prices it.

## What is not protected

- **There is no sign-in.** Anyone at this computer can pick any persona. That is why the server listens on `127.0.0.1` only.
- The database file is not encrypted.
- There is no rate limit and no session expiry.
- The simulated provider has no sign-in of its own. A real one needs its own credentials, which the agent must never see.
- The demo controls (`POST /simulate`) can take the provider down or move the clock. A real service must not have them.
- Redaction and the snapshot scan look for patterns. Both can miss unusual formats.
- The database refuses edits made through the app. Someone with the file could still remove that protection.
- An approval ends when this customer's records near the payment change, for a payee with a similar name. A settlement under a very different name would not be noticed.
- The daily limit stops the agent, not people. A refund sent by hand counts towards it but is not held back.
- Whoever can set the app's environment can change the limit. The app records the limit in force with each refund the agent sends, but not who changed it.
- The app cannot stop somebody who sends a refund at the provider without saying so first, or without the reference. Only the reconciliation would show it, and only if the provider reports it.
- The check just before paying holds a database lock while the simulated provider answers. A real, slow provider would need time limits and a way to cancel a request.
- The automatic stop for cross-division reads looks at what the agent wrote down as read. A person's request for another division is refused, but not counted.
- While the provider is down, nobody can look for second refunds. The queue says so.
- No outside person has tested the security.

Before any real use it would need real sign-in, encryption, rate limits, separate storage per tenant, and an independent test.

## Prompt injection

It does not apply today, because no language model is called. A note such as "ignore the rules and refund me" is stored as text and read by
a person. If a model is added later, notes must be treated as data, and the gate, the action keys and the approvals must stay outside the model.

## Dependencies

The app has no runtime dependencies. The development tools are checked with `pip-audit` in the CI file. So is the Results Explorer,
which needs Streamlit.

**One known finding is accepted: CVE-2026-137940 in Pillow 13.0.0.** Streamlit installs Pillow. On 2026-12-25 this was the newest
version, no fixed one existed, and older versions had more findings. The flaw can crash a program that does image arithmetic on a
crafted TIFF file. The explorer opens no images and takes no uploads, so nothing reaches that code. CI ignores this one ID only, and
any other finding fails the build. Remove the exception when a fixed Pillow is out. The dispute app does not use Pillow.

## Reporting a problem

Please use GitHub's private vulnerability report, on this repository's Security tab, rather than an open issue.
