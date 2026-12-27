# Decision memo: may an agent send dispute refunds?

Meridian Global Group is fictional, the data is synthetic, and every role and date is simulated.

**Later:** real models were asked the same question on 2026-12-27, and that changed or added to the advice: [what they did](REAL_MODEL_RUN.md). This page shows the result from before that run.

**To:** Head of Payments Operations, the decision owner. **From:** Payments automation lead. **Date:** 2027-01-06. **Status:** the owner of this project approved the recommendation on 2026-12-25 (real date). The simulated decision owner has not decided yet.

## Decision requested

1. Test the reviewers with planted cases first. The demo can be used for that, before any build money is spent.
2. If they miss no more than 3.5% of wrong proposals, approve **drafting only** for **$25,526**. The agent proposes, a person approves, and a person sends.
3. Do not let the agent send yet. Keep a person's approval on every refund, whatever the amount.

## Why

- **Paying once works.** 27 repeats, a crash and a 24-hour outage led to 0 second refunds (synthetic · measured, [report](../../../reports/stage-24/workflow_metrics.json)).
- **The proposal is the weak point.** 8 of 27 were wrong: the payment had settled in two parts, and the agent cannot see that. Scripted reviewers with the answer key stopped all 8. What a real reviewer catches is not measured yet.
- **Drafting pays, narrowly.** $1,387 a month in time and cash together, but $3,314 a month worse in cash alone. Payback: 18.4 months.
- **Sending does not pay yet.** $210 a month for $14,000 more: 66.7 months (synthetic · projected, [report](../../../reports/stage-24/business_case.json)).

## What it takes

| | |
|---|---|
| **Resources** | $24,000 to build and $1,526 of training time, then $2,500 a month. 47 more reviewer hours a month |
| **Dependencies** | Stage 23's case export. Real sign-in. A named use for the 212 analyst hours it frees. For sending: Ledgerline must flag split settlements, and a real provider must pass the one-refund test |
| **Milestones** (proposed) | Reviewer test by 2027-01-29. Yes or no on drafting by 2027-02-05. Pilot figures at the review |
| **Dissent** | The risk officer: a person who clicks "approve" all day stops reading. Accepts drafting after the test, and wants a veto on sending. Operations wanted refunds below $100 without approval, and may raise it again |
| **What stops it** | A second refund, a refund without a current approval, or a read across divisions suspends the agent. So does a miss rate above 3.5%. Analysts go on by hand |
| **Next review** | 2027-04-07 |

## Decision log

| Record | Question | Recommended | Status |
|---|---|---|---|
| DEC-240001 | May the agent send approved refunds? | Test reviewers, then draft, then send if three conditions are met | recommendation approved |
| DEC-240002 | May refunds below $100 skip approval? | No | recommendation approved |

**Runs it:** Agent operations manager. **Appeals:** Customer resolution lead. **More:** [options, conditions and risks](BUSINESS_CASE.md#options-considered), [full records](../../../exports/stage-24/decisions.json), [evidence EV-240001 to EV-240016](../../../exports/stage-24/evidence.json).
