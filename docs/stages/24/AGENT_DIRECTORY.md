# Agent directory

Meridian Global Group is fictional. The agents run on synthetic data, and no AI model is called. Their steps are ordinary code.

## The three agents

| | Dispute refund agent | Loyalty reader | Legacy refund batch |
|---|---|---|---|
| **ID, version** | AGT-240001, 1.0.0 | AGT-240002, 1.2.0 | AGT-240003, 0.9.4 |
| **Status** | Active | Active | **Retired**. Its record stays |
| **Job** | Works a dispute up to a refund that a person approves | Reads a loyalty or booking dispute for a person | Sent a nightly refund file |
| **Division** | Financial Services (`t-fins`) | Hospitality (`t-hosp`) | Financial Services |
| **Owner (simulated)** | Agent operator | Hospitality reviewer | Agent operator |
| **Acts for** | an analyst who delegated, for up to 168 hours | the same | nobody |
| **Allowance a month, for its own steps** | $40.00 | $10.00 | $0.00 |
| **Daily limit on refunds** | $8,000.00 for the whole division, a setting. Warning at 85% | $0.00 | $0.00 |
| **Mode** | Drafts only. It was allowed to send during the scripted test | Only reads | Retired |
| **Policy** | refund-policy, version 1.0 in force | the same | the same |
| **Tools** | read a case, look up policy, look up a receipt, refund | read a case, look up policy | read a case, refund |
| **MCP, A2A** | not claimed | not claimed | not claimed |

The legacy batch had no action keys, so running it twice could pay twice. That is why it was retired.

![Agents page for Financial Services: cards for the Dispute refund agent and the retired Legacy refund batch with status, owner, who they act for, allowed actions, allowance and protocol claims, and an emergency stop form.](screenshots/registry.png)

## What each may do

| Action | Dispute refund agent | Loyalty reader | Legacy refund batch |
|---|---|---|---|
| Verify identity | yes | yes | no |
| Read records | yes | yes | no |
| Look up policy | yes | yes | no |
| Propose a refund | yes | no | no |
| Send a refund | drafts only, until a risk officer allows it | no | no |

Every "yes" also needs a live delegation and money left in the allowance, checked at the moment of the action. Sending also needs a reviewer's current
approval of that exact amount, account and set of records, a risk officer's from $2,000, and room in the day's limit. Full matrix:
[permission_matrix.csv](../../../reports/stage-24/permission_matrix.csv). For people: [permissions.json](../../../reports/stage-24/permissions.json).

The [recommendation](DECISION_MEMO.md) is not to let it send yet, so that is how the demo run leaves it.

## Spending against the allowance

January 2027, synthetic · measured ([spending.json](../../../reports/stage-24/spending.json)). Step prices are fictional, and nothing was paid.

| Step | Price | Dispute refund agent | Loyalty reader |
|---|---:|---:|---:|
| Verify identity | $0.02 | 53 times, $1.06 | 8 times, $0.16 |
| Read records | $0.14 | 53 times, $7.42 | 8 times, $1.12 |
| Look up policy | $0.04 | 53 times, $2.12 | 8 times, $0.32 |
| Propose a refund | $0.09 | 27 times, $2.43 | |
| Send a refund | $0.06 | 15 times, $0.90 | |
| **Total** | | **$13.93** | **$1.60** |
| Allowance | | $40.00 | $10.00 |
| **Left** | | **$26.07** | **$8.40** |

Every row adds up, checked by `test_spending_reconciles_to_the_allowance`. There were 15 send steps for 14 refunds, because the try that met the outage was
also charged. That is about $1.00 for each refund settled ([workflow_metrics.json](../../../reports/stage-24/workflow_metrics.json)). $40 would not cover the planned
1,200 disputes a month. See [Operations](OPERATIONS.md#what-to-watch).

**Refunds a day, against the $8,000 limit:** $3,695.78 on 4 January, $475.56 on 5 January and $1,640.78 on 6 January. They add up to the $5,812.12 refunded.

## How to do it

| Task | Who | How |
|---|---|---|
| Delegate | an analyst, in their own name | **Agents** page, **Lend your authority**, 1 to 168 hours, **Delegate** |
| Suspend | analyst, reviewer, operator, risk officer | **Agents** page, reason, **Suspend this agent** |
| Release | risk officer | **Agents** page, reason, **Let the agent work again** |
| Let it send | risk officer | **Agents** page, reason, **Let the agent send approved refunds** |
| Back to drafting only | analyst, reviewer, operator, risk officer | **Agents** page, reason, **Stop it from sending** |
| Retire | operator, risk officer | no button. Send the request below. It cannot be undone |
| Transfer to a new owner | operator, risk officer | code only. The new owner is an operator or a reviewer, and every delegation ends |
| Register | operator | code only |

**Changing the daily limit** means changing a setting, see [R8](recovery-runbook.md#r8-the-division-reaches-its-daily-limit). **Changing the allowance** means registering a new agent ID. Finish or hand over the old agent's open cases first: a case stays with the agent that
started it, and a retired agent cannot finish one. A case started with the wrong agent also stays with that agent. No tool moves a case yet.

To retire, with the app running and the function from the [runbook](recovery-runbook.md#before-you-start) pasted:

```powershell
Send-Stage24 "u-operator-1" "/agents/AGT-240001/retire" @{reason = "Replaced by a new version"}
```

To register an agent and move it to Reviewer B, from the repository folder:

```powershell
@'
from meridian.stages import s24_pipeline as p
who, desk = p.people(), p.open_desk()
desk.registry.register(who["op"], {
    "agent_id": "AGT-240004", "tenant": "t-fins", "name": "Test reader", "version": "0.1.0",
    "purpose": "Reads disputes", "owner": "u-operator-1", "policy": "refund-policy",
    "actions": ["verify_identity", "investigate"], "tools": ["ledgerline.read_case"],
    "monthly_allowance_minor": 500, "daily_refund_limit_minor": 0, "human_approval": True})
desk.registry.transfer(who["op"], "AGT-240004", who["r2"], "Reviewer B takes over")
print(desk.registry.agent("AGT-240004")["owner"])
p.close(desk)
'@ | python -
```

An agent with `human_approval` set to anything but `True` is refused: `test_registry_refuses_an_autonomous_agent`. An agent's record is never edited. A new version
or a new allowance means a new ID. Every new agent only drafts.

Tests: `test_ownership_transfer_ends_every_delegation`, `test_agent_cannot_extend_its_own_authority`, `test_emergency_suspension_and_retirement`,
`test_retired_legacy_agent_is_archived_not_deleted`, `test_read_only_agent_never_proposes`,
`test_only_a_risk_officer_lets_an_agent_send`, `test_spending_report_shows_the_limit_and_each_day`.
