# Product requirements: the dispute agent

Meridian Global Group is fictional. Data is synthetic and roles are simulated.

**Decision asked of the Head of Payments Operations (simulated):** accept this scope. It puts one refund per case, and a person on every refund, ahead of speed. **Review:** 2027-04-07.

## Problem

Analysts work 1,200 payment disputes a month by hand: read, decide, record, send. It takes 442.6 hours (synthetic · projected,
[business_case.json](../../../reports/stage-24/business_case.json)). Customers wait about five days, which is an assumption and not measured yet. Only care stops a refund
from being sent twice.

## Users

| User | Needs |
|---|---|
| Analyst | Hand over the reading, keep the judgement |
| Reviewer | See the exact amount, account and reason, and what to check, on one page |
| Risk officer | A second look at large refunds, and a way to stop and release the agent |
| Agent operator | Know what is stuck, and recover without paying twice |
| Customer | One refund, decided by a named person, and a way to object |

## Main journey

1. An analyst lends the agent their authority for a set number of hours, and starts a case.
2. The agent checks identity, reads the records and quotes the policy clause. If no clause fits, it hands the case to a person.
3. If one fits, it proposes a refund. It cannot pay.
4. A reviewer confirms a named check and approves the exact amount and account. From $2,000, a risk officer must approve too.
5. A person sends it by hand, or the agent does if a risk officer has allowed that. It goes out once. Every repeat returns the same receipt.
6. The case page shows each step: who, when, which policy.

![Case page for a reviewer: the dispute, the request with amount, account and action key, the settlements near the payment, an approval form with a check to confirm, and a decline form.](screenshots/approval.png)

## Appeal path

A customer who disagrees with a decline contacts support. An analyst opens the case and presses **Send to another reviewer** with what the customer
said. Nobody who declined the case may rule on it again. The first decision stays on record. **Limit:** the customer cannot appeal in the app, and
sees no status there.

## Requirements

All are built and work in the local app.

| # | Requirement | Test |
|---|---|---|
| 1 | No refund without a current approval | `test_refund_blocked_without_approval` |
| 2 | One refund per case, whatever is repeated | `test_replay_exactly_one_effect`, `test_the_ledger_itself_refuses_a_second_refund` |
| 3 | A changed amount, account, policy or bank record cancels the approval | `test_stale_approval_after_payload_or_policy_change`, `test_approval_ends_when_the_records_change` |
| 4 | Authority is checked when the refund is sent | `test_delegation_expires_between_approval_and_execution` |
| 5 | Two people from $2,000 | `test_high_value_needs_reviewer_and_risk_officer` |
| 6 | Nobody approves their own request, and the check must be confirmed | `test_approver_is_independent_and_confirms_the_check` |
| 7 | A different reviewer decides an appeal | `test_decline_and_appeal_need_another_reviewer` |
| 8 | Divisions cannot see each other's cases | `test_other_tenant_refused` |
| 9 | The agent's own spending stops at its allowance, and refunds stop at the daily limit | `test_exhausted_allowance_refused`, `test_daily_limit_to_the_cent` |
| 10 | After a crash or outage, look for the receipt first | `test_outage_24h_crash_after_execution_recovers_from_receipt` |
| 11 | Anyone can stop the agent, and only a risk officer releases it | `test_emergency_suspension_and_retirement`, `test_emergency_stop_in_the_browser` |
| 12 | The agent can draft without being able to send, and a refund sent by hand is recorded once | `test_every_agent_starts_by_drafting_only`, `test_drafting_only_in_the_browser` |

## Accessibility

- Approval works with the keyboard alone: `test_keyboard_only_approval`.
- Pages pass an automated check in light and dark: `test_agent_pages_pass_axe`.
- They work at 375 and 1280 pixels: `test_agent_pages_at_two_widths_without_errors`, `test_timeline_reads_at_375_px`.
- Tested in Chromium only. No screen-reader user has tried it. English only.

![The same case on a phone, in one column: dispute, request, settlements, then the approval form with its check, reason and Approve button.](screenshots/approval-phone.png)

## Success

| Measure | Now | Aim |
|---|---|---|
| Second refunds | 0 after 27 repeats (synthetic · measured, [workflow_metrics.json](../../../reports/stage-24/workflow_metrics.json)) | 0, always |
| **Adoption:** disputes that start with the agent | not measured yet | 80% by week six |
| Wrong proposals reviewers miss | not measured yet | 3.5% or less |
| Days a customer waits | not measured yet; 5 assumed | 1.5, a planning target |

## Out of scope

- Refunds without approval, at any amount.
- Real money, a real provider, real sign-in.
- Finding split settlements. That is Ledgerline's work, and a condition for sending.
- MCP and A2A. Neither is claimed.
- Hospitality refunds. That division has a read-only agent.
