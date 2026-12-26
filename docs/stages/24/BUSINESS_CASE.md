# Business case

Meridian Global Group is fictional and its data is synthetic. Unless marked otherwise, figures are synthetic · projected, from [business_case.json](../../../reports/stage-24/business_case.json).

**Decision asked of the Head of Payments Operations (simulated):** spend **$25,526** so that the agent drafts refunds. Do not spend the extra $14,000 for sending yet. The owner of this project approved the recommendation on 2026-12-25. In the story, the money is not approved until the reviewers pass their test. **Review:** 2027-04-07.

## The short version

| Change against today, per month | Total | Analyst hours freed | Reviewer hours added | Cash | One-time cost | Payback |
|---|---:|---:|---:|---:|---:|---:|
| **Agent drafts, a person approves and sends** | +$1,387 | 212.2 | 46.8 | -$3,314 | $25,526 | 18.4 months |
| Agent drafts and sends, a person approves | +$1,597 | 236.3 | 46.8 | -$3,941 | $39,526 | 24.8 months |
| Agent alone, nobody approves | -$49,342 | 149.6 | -14.3 | -$55,378 | $39,526 | never |

**Sending on its own** adds $210 a month for $14,000. That is 66.7 months.

![Business case page: a table of four options with monthly gain, hours, cash, one-time cost and payback, then the text "Drafting pays. Sending does not, yet".](screenshots/business-case.png)

## The problem, and who feels it

| Who | What it costs them |
|---|---|
| Analysts | 1,200 disputes a month take 442.6 hours. That is 3.4 of four analysts |
| Customers | They wait about 5 days. This is an assumption, not measured yet |
| Finance (simulated partner) | About 3.4 refunds a month go wrong by hand. $426 a month never comes back |

## Time is not cash

Drafting frees staff time worth $4,701 a month, after the reviewers' extra hours. It costs $3,314 a month in cash. The $1,387 is
the difference. **On cash alone, drafting makes us worse off.** The time becomes money only if it replaces hiring or overtime. If nobody
plans what the 212 hours are for, the answer is no.

## Where it does not pay

- **At 600 disputes a month**, drafting loses $557 a month.
- **If reviewers miss more than 3.5% of wrong proposals**, drafting loses money. We assume 1%. Nobody has been tested.
- **If a review takes 12 minutes** instead of 6, drafting loses $2,130 a month.
- **If handed-over cases save no time**, drafting loses $1,288 a month. About half of all cases are handed over.
- **Sending**, on the plan. It would pay back within 24 months only if one assumption moved: the three in the table below, 40% of wrong payments recovered (23.0 months), or $500 a month to run (19.7 months).

## Options considered

| Option | Recommendation | Reason |
|---|---|---|
| Test reviewers, then draft, then send when three conditions are met | **Yes** | Takes the gain we can show and leaves out the cost we cannot justify |
| Send approved refunds from day one | No | The controls passed. The money does not |
| Keep it all manual | No | Ties up 3.4 of 4 analysts, and only care stops a refund going out twice |
| No approval at all | **Never** | About 181 wrong refunds a month, and $49,342 a month worse than today |
| No approval below $100 | **Never** | Only 2 of 27 proposals were that small, and a small refund can be just as wrong |

Monthly figures: synthetic · projected. The 2 of 27: synthetic · measured ([decisions.json](../../../exports/stage-24/decisions.json)).

**Conditions for sending:**

1. Ledgerline flags payments that may have settled in two parts, so the agent hands them over.
2. A test with planted cases shows that reviewers miss no more than **3.5%** of wrong proposals. Above that, drafting loses money too, so this comes first.
3. Measured figures show that sending pays back in 24 months. It does at 1,600 disputes a month, or if 1.4% of refunds sent by hand go wrong.

## Risks

- **Reviewers stop reading.** The form makes them confirm a named check, an approval ends after 36 hours, and it ends at once if the records change. None of that
  proves that they looked.
- **Freed time is never used.** Then the case is negative. Operations must say what the 212 hours are for.
- **Drafting protects less than sending.** The app blocks a second person while one is sending by hand, and records from the provider's receipt. It cannot
  stop somebody who sends without saying so, or who leaves out the reference.
- **The daily limit is set from an average, not a peak.** It is $8,000 by default, with a warning at 85% ($6,800). At 1,200 disputes a month and the demo's mix,
  refunds would come to about $6,300 on an average working day. How far a busy day goes above that is not measured yet. Set both again from real figures.
- **The build prices are assumptions.** The demo now has a drafting-only mode, but connecting it to real systems has not been priced by anyone outside.
- **One author** wrote the code, the tests and the data. No outside person has checked them.

## The number that could sink it

In the test run, 8 of 27 proposals were wrong (synthetic · measured, [workflow_metrics.json](../../../reports/stage-24/workflow_metrics.json)). The payment
had already settled in two parts, and the agent cannot see that. The scripted reviewers stopped all 8, but they used the answer key. **How many
a real reviewer would catch is not measured yet.**

If Ledgerline flagged those payments first, drafting would be worth $2,998 a month and pay back in 8.5 months. That check is not built or
priced. It would not help sending, which would still take 67.7 months.

With that check, the same sums also show that no approval at all is the cheapest option. Do not read that as a reason to drop approval.
The model counts only the mistakes we planted.

The comparison is hard on the agent in one place. It assumes that analysts working by hand never refund a payment that settled in two parts.
If they sometimes do, drafting is worth more than shown. Nobody measured it.

## Break-evens for sending

Each one alone would make sending pay back in 24 months.

| Assumption | Now | Needed |
|---|---:|---:|
| Disputes a month | 1,200 | 1,600 |
| Refunds sent by hand that go wrong | 0.8% | 1.4% |
| Minutes to send one refund by hand | 3 | 5 |

## Assumptions, and what each one does

The gain columns show the low end and the high end of the range, one change at a time. Everything here is fictional unless it says public.

| Assumption | Plan | Range | Drafting, a month | Sending, a month | Why this figure |
|---|---:|---:|---:|---:|---|
| Disputes a month | 1,200 | 600 to 2,400 | -$557 to +$5,274 | -$395 to +$1,420 | 2% of Ledgerline's 60,000 planned payments |
| Wrong proposals a reviewer misses | 1% | 0% to 10% | +$1,940 to -$3,591 | +$207 to +$237 | Matters most. Nobody has been tested |
| Minutes to review a proposal | 6 | 3 to 12 | +$3,145 to -$2,130 | +$210 | Longer than today's 2, to look for a split or late settlement |
| Minutes per dispute by hand | 22 | 15 to 35 | -$369 to +$4,648 | +$210 | Nobody has been timed |
| Minutes saved on a handed-over case | 6 | 0 to 10 | -$1,288 to +$3,171 | +$210 | The agent has already gathered the records |
| Minutes to send a refund by hand | 3 | 2 to 8 | +$1,638 to +$133 | -$41 to +$1,464 | Keying it in and checking it |
| Wrong refunds that come back | 70% | 40% to 90% | +$868 to +$1,733 | +$609 to -$56 | Most come back after a letter |
| Refunds that go wrong by hand | 0.8% | 0.3% to 2% | no change | -$112 to +$984 | Public stand-in, below |
| Refunds the agent sends wrongly | 0.05% | 0% to 0.8% | no change | +$242 to -$273 | Tests found none, but a test cannot prove zero |
| Monthly cost of sending | $1,000 | $500 to $2,500 | no change | +$710 to -$1,290 | On-call cover, daily reconciliation, control tests |

Fixed in the plan: $2,500 a month for hosting, support and sample checks. $24,000 to build drafting. $14,000 to build sending. Six
training hours for each of four analysts and two reviewers. The mix of cases comes from the measured run, and that mix is ours.

## Public benchmarks used

An automated tool read each page, and nobody checked them by eye. Full list and limits: [benchmarks.json](../../../config/benchmarks.json).

| Figure | Used for | Source and date |
|---|---|---|
| 0.8% of disbursements are duplicate or erroneous at top performers | Refunds that go wrong by hand. These are supplier payments, so it is a stand-in | [APQC data, published by CFO.com](https://www.cfo.com/news/metric-of-the-month-detect-and-prevent-duplicate-or-erroneous-payments/656852/), 2020-03-03. Read 2026-12-25 |
| 45 minutes to correct one ACH error | Time to fix a wrong refund. An estimate, not a measurement | [Association for Financial Professionals](https://www.financialprofessionals.org/training-resources/resources/articles/Details/the-true-cost-of-payments-now), 2022-04-18. Read 2026-12-20 |
| $24.36 an hour, median clerk pay | Analyst cost, $34.83 with benefits | [US Bureau of Labor Statistics](https://www.bls.gov/ooh/office-and-administrative-support/bookkeeping-accounting-and-auditing-clerks.htm), May 2025. Read 2026-12-20 |
| $40.23 an hour, median accountant pay | Reviewer cost, $57.53 with benefits | [US Bureau of Labor Statistics](https://www.bls.gov/ooh/business-and-financial/accountants-and-auditors.htm), May 2025. Read 2026-12-20 |
| Wages are 70.0% of employer cost | The benefits added above | [US Bureau of Labor Statistics](https://www.bls.gov/news.release/ecec.nr0.htm), September 2026. Read 2026-12-20 |

The five-day wait, the minutes per dispute and the share reviewers miss have no public figure here. They stay fictional until somebody measures them.
