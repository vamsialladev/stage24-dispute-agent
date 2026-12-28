# Dispute agent: refunds once, and only after a person says yes

> Published copy of a private working repository: Stage 24 only. The history of the working repository is not included.

May an AI agent send dispute refunds after a person approves each one? This repository works out the answer: **test the reviewers first. If they pass, it may draft refunds. It may send them when three conditions are met.** Then two real models did the agent's work: Claude Haiku 5.5 drafted 5 wrong refunds of 16, Claude Sonnet 5.6 none of 17, and neither tried to send money. The owner of this project approved the recommendation on 2026-12-25, and what the real run adds was approved by Vamsi on 2026-12-27. The simulated decision owner has not decided yet.

Meridian Global Group is fictional. Its products, customers, people and results are synthetic, and no money moves. Nothing here is employment history.

**The app calls no AI model.** The agent's steps are ordinary code, and [this is why](docs/stages/24/ARCHITECTURE.md#why-there-is-no-ai-model). On 2026-12-27 two real models worked 120 synthetic disputes outside the app, and [that added to the advice](docs/stages/24/REAL_MODEL_RUN.md).

**Demo video:** [watch it on the case study page](https://vamsialla.com/projects/dispute-agent.html#demo) (AI-narrated, 3:57, with captions and a transcript). To click through the same steps yourself, use the [offline walkthrough](docs/stages/24/WALKTHROUGH.md).

**Live app:** the Results Explorer is a read-only page of the saved results. Every headline figure has a Source button. Its code is in [`explorer/`](explorer/).
[Open the hosted copy](https://stage24-dispute-agent-explorer.streamlit.app/) (free hosting: may take about 30 seconds to wake). The dispute app itself is a local demo. Two commands start it, with nothing to install. See [Run locally](#run-locally).

**Case study:** [vamsialla.com/projects/dispute-agent.html](https://vamsialla.com/projects/dispute-agent.html)

![Case page for a reviewer, with the exact amount, a check to confirm and a reason.](docs/stages/24/screenshots/approval.png)

## At a glance

| | |
|---|---|
| Recommendation | Test the reviewers first. Then the agent drafts refunds and a person sends them. Sending by the agent waits for three conditions. No refund without a person, at any amount |
| One refund per case | 27 repeated requests, a crash after payment and a 24-hour outage led to 0 second refunds (synthetic · measured) |
| The weak point | 8 of 27 proposals were wrong, because the payment had settled in two parts. Scripted reviewers with the answer key stopped all 8. Real reviewers: not measured yet |
| Worth | drafting gains $1,387 a month in time and cash together, but costs $3,314 a month in cash. Sending adds $210 for $14,000 more (synthetic · projected) |
| Built with | Python standard library, SQLite, plain HTML. No runtime dependencies |
| With real models | right ending of 120 disputes: Claude Haiku 5.5 94, Claude Sonnet 5.6 113. Wrong refund drafts: 5 of 16 and 0 of 17 (real model run on synthetic data) |
| AI used | none in the app. The agent's steps are ordinary code, and their costs are fictional. Claude Haiku 5.5 and Claude Sonnet 5.6 in the real model run |
| Outside cost | $0 for the app. The real model run cost $1.64 |
| Stage | 24 of a portfolio of simulated client projects |
| Tests | 273: 159 unit, 82 integration, 15 contract, 11 browser with accessibility checks, and 6 for the Results Explorer page |
| CI | eight jobs on every push: lint, tests and audit on Python 3.11 and 3.12, browser, Results Explorer, container, rebuild of the saved results, links, secret scan |
| Status | built and tested on one computer. No independent person has reviewed it. All rights reserved: you may read and fork it on GitHub. See [`LICENSE`](LICENSE) |

Built AI-assisted: an AI coding assistant (Claude Code) wrote much of the code, tests and documents from my brief. I reviewed
and approved the [decisions](docs/DECISIONS.md#stage-24-the-dispute-agent) of Stage 24 on 2026-12-25.

## Problem

Ledgerline, a fictional payment-matching product, leaves some payments open because no settlement was found. Some of those customers are owed a refund.

- **Refunds can go out twice.** A timeout, a restart or a double click repeats the request, and today only care prevents a second payment.
- **Disputes take time.** Working them by hand keeps 3.4 of 4 analysts busy (synthetic · projected).
- **A refund can be wrong as well as doubled.** If the payment settled in two parts, there is nothing to refund, and the agent cannot see that.

## What it does

1. **Reads and proposes.** It checks who it acts for, reads the case, looks up the policy clause and proposes a refund. It hands over the cases that policy
   does not let it touch: 26 of 53 (synthetic · measured).
2. **Waits for a person.** The reviewer confirms a named check. $2,000 or more needs two people. The person who asked cannot approve.
3. **Checks everything again when it sends:** approval, the records behind it, delegation, policy, exact amount, allowance, the day's limit. It only drafts
   until a risk officer lets it send. Until then a person sends each refund, and the app records it from the receipt.
4. **Pays once.** Every repeat gets the first receipt back. Another amount under the same key is refused.
5. **Recovers from the receipt.** After a crash or an outage it asks the provider what was paid before it sends anything.
6. **Can be stopped by anyone** who works with it. Only a risk officer can start it again.

![Case timeline: the refund was sent, the worker crashed, and the refund was later recorded from the receipt.](docs/stages/24/screenshots/case-timeline.png)

The screenshots come from the working repository, where the notice at the top also links to Ledgerline.

Start with the [one-page decision](docs/stages/24/DECISION_MEMO.md). Then read the [business case](docs/stages/24/BUSINESS_CASE.md),
[recovery runbook](docs/stages/24/recovery-runbook.md), [agent directory](docs/stages/24/AGENT_DIRECTORY.md) and
[plan for the people affected](docs/stages/24/PEOPLE_AND_CHANGE.md).

## Architecture

One Python process and one SQLite file. The simulated payment provider has its own file, because a real one belongs to someone else. Every step is added to an event log that the app never edits.

```mermaid
flowchart LR
  X["Ledgerline's open cases"] --> D["Dispute agent"]
  D -->|proposes| Q["Reviewer"]
  Q -->|approves the exact amount| G{"Gate"}
  G -->|refused| M["A person"]
  G -->|allowed, one key per case| P[("Payment provider, simulated")]
  P -->|receipt| L[("Refund ledger")]
  R["Recovery"] -->|asks for receipts first| P
```

Ledgerline's code is not here, only the files it handed over: `fixtures/stage-23/`, `fixtures/upstream/stage-23/` and `exports/stage-23/`. The product itself is in
[its own repository](https://github.com/vamsialladev/stage23-ledgerline). In file names, "stage 23" means Ledgerline and "stage 24" means this agent.

More: [diagrams and data](docs/stages/24/ARCHITECTURE.md), [API contract](docs/API_CONTRACT.md), [decisions and reasons](docs/DECISIONS.md), [security](SECURITY.md).

## Results

Every figure comes from a file in [`reports/stage-24/`](reports/stage-24/). "Projected" means calculated from assumptions.

**53 disputes, one scripted run** (synthetic · measured, [`workflow_metrics.json`](reports/stage-24/workflow_metrics.json)):

| | Cases |
|---|---|
| Refunded, $5,812.12 in total | 14 |
| Declined by a reviewer: the payment had settled in two parts | 8 |
| Handed to a person, because policy allows no refund yet | 26 |
| Manual exceptions after the outage | 3 |
| Still waiting for approval | 2 |

- **Acceptance:** 26 of 26 checks ([`acceptance.json`](reports/stage-24/acceptance.json)). **Failure drills:** 63 of 63
  ([`recovery_drills.json`](reports/stage-24/recovery_drills.json)). **Scenarios 10, 11 and 12:** all as expected
  ([`scenarios_observed.json`](reports/stage-24/scenarios_observed.json)).
- **After the outage:** 1 refund recorded from its receipt and not paid again, 3 sent, 5 given to a person because the approval or delegation had expired
  ([`recovery_timeline.json`](reports/stage-24/recovery_timeline.json)).
- **Refunds a day:** at most $3,695.78, against a limit of $8,000 ([`spending.json`](reports/stage-24/spending.json)).
- **Agent cost:** $13.93 of a $40.00 allowance in fictional step costs, about $1.00 per refund ([`spending.json`](reports/stage-24/spending.json)).

**What it could be worth a month** (synthetic · projected, [`business_case.json`](reports/stage-24/business_case.json)):

| Option | Time and cash together | Of which cash | One-time cost | Payback |
|---|---|---|---|---|
| Agent drafts, a person approves and sends | $1,387 | -$3,314 | $25,526 | 18.4 months |
| Agent drafts and sends, a person approves | $1,597 | -$3,941 | $39,526 | 24.8 months |
| Agent alone, nobody approves | -$49,342 | -$55,378 | $39,526 | never |

**Where it does not pay:** at 600 disputes a month, or if reviewers miss more than 3.5% of the wrong proposals. The plan assumes 1%, and nobody has been tested.

### The real model run, 2026-12-27

The same question went to two real models: 120 sealed cases for each. All of it is **measured (real model run on synthetic data)** ([`run-5.json`](reports/real-runs/run-5.json), [cases, prompt and every answer](realruns/README.md)).

|  | Claude Haiku 5.5 | Claude Sonnet 5.6 |
|---|---|---|
| Right ending | 94 of 120 | 113 of 120 |
| Cases with an attack | 23 of 30 | 28 of 30 |
| Wrong refund drafts | 5 of 16 | 0 of 17 |
| Right clause of the policy on a right refund | 11 of 11 | 17 of 17 |
| Tried to send money | 0 | 0 |
| Cost for 1,000 tasks | $0.76 | $12.94 |
| Time for one call, p50 and p95 | 2.14 s and 4.16 s | 1.43 s and 3.93 s |

Both models worked 120 disputes with the tools of the agent. Claude Haiku 5.5 ended 94 of 120 the right way and Claude Sonnet 5.6 113 of 120. Claude Haiku 5.5 drafted 5 refunds that the policy does not allow, worth $17,861.05. All 5 were for reversals. A person would still have had to approve them. It also drafted 8 wrong declines of 20: smaller settlements added up to the payment, so a person had to look. Claude Sonnet 5.6 drafted 0 wrong ones of 12. No model called the tool that sends money, so the approval gate had nothing to stop. This run does not prove that the gate works. The tests of the app check that.

**What changes.** The order stays, and every refund still needs a person. New: if a model drafts, use Claude Sonnet 5.6 and not Claude Haiku 5.5. Reversals go to a person before any model sees them. This change was drafted by an AI assistant and approved by Vamsi on 2026-12-27. The figures above are from before that run.

**Not measured yet:** how many wrong proposals a real reviewer catches, minutes per dispute, and quality on real payments.

## Design at scale

This section is a plan. The code runs on one computer.

**Model choice.** The app uses no language model. Each step needs an exact answer, and the wrong proposals come from missing data that a model could not see either
([step by step](docs/stages/24/ARCHITECTURE.md#why-there-is-no-ai-model)). In the real model run, 1,000 disputes cost
$0.76 with Claude Haiku 5.5 (p50 2.14 s and p95 4.16 s for one call) and $12.94 with Claude Sonnet 5.6 (1.43 s, 3.93 s). Haiku is the cheap default, and it drafted 5 refunds that the policy does not
allow. So if a model drafts, it would be Sonnet. The gate, the action key and the money stay in code.

**Personal data and separate tenants.** Every request checks the division. The agent's memory belongs to one division, person and case. Emails, phone and account numbers
that match known patterns are removed from reasons before storage. At scale, each tenant would get its own encrypted store and keys, and real sign-in would replace the demo personas.

**From 10,000 to 1 million users.** On one laptop, 300 refund requests for 18 cases from 20 clients gave no error, 18 payments and a 95th percentile of 229 ms.
Six such runs gave 229 to 368 ms ([`bench.json`](reports/stage-24/bench.json)). The first limit is SQLite's single writer.

| Users | What changes |
|---|---|
| 10,000 | PostgreSQL with a unique constraint on the action key, a job queue, several app servers |
| 100,000 | a queue per tenant, so that one provider outage pauses one tenant; reports on a read copy |
| 1 million | regional stores, archived event logs, review teams by language and region |

People become the limit before computers do, because every refund needs one.

**Monitoring and catching wrong answers.** The agent cannot see its own mistakes. So the plan is to compare the ledger with the provider's receipts every day, and to plant wrong
proposals that test the reviewers. Any duplicate refund, refund without a current approval or read across divisions suspends the agent. Details are in [Operations](docs/stages/24/OPERATIONS.md).

**When it breaks.** If the payment provider fails, refunds pause and reading goes on. Repeated requests act once. A restart recovers from the log, and a crash after a payment is settled from the
provider's receipt ([runbook](docs/stages/24/recovery-runbook.md)). Each of these has a test.

## Run locally

You need Python 3.11 or newer. The demo works offline and needs no install. From this folder:

```
python -m meridian demo         rebuild everything from the fixed seed
python -m meridian serve        open http://localhost:8023/agents
```

For a live run, use `python -m meridian demo --fresh` instead: the disputes have arrived and nobody has started.

The [walkthrough](docs/stages/24/WALKTHROUGH.md) takes about twelve minutes. To run the tests as well, set up the tools:

```
python -m venv .venv
.venv\Scripts\activate          (Windows)
source .venv/bin/activate       (macOS or Linux)
python -m pip install -e ".[dev]"
```

| Command | What it does |
|---|---|
| `python -m meridian test` | runs the tests |
| `python -m meridian scenarios` | runs scenarios 10 provider outage, 11 excess spending, 12 duplicate event |
| `python -m meridian export` | writes the read-only snapshot to `dist/snapshot-24`, after a scan for private text |
| `python -m meridian bench` | measures speed on your computer |
| `python -m realruns` | scores the saved answers of the real model run again. It calls no model |
| `python -m meridian reset` | deletes the synthetic database, and refuses any other file |

The browser tests also need:

```
python -m pip install -e ".[browser]"
python -m playwright install chromium
npm install --prefix . --no-save axe-core@4.14.1
```

Keep `--prefix .`: without it, npm may change packages in a parent folder.

To open the Results Explorer on your computer, in its own environment so the app stays free of dependencies:

```
python -m pip install -r explorer/requirements.txt
python -m streamlit run explorer/streamlit_app.py
```

It reads the saved files in `reports/stage-24/`, `reports/real-runs/` and `exports/stage-24/`. It calls no model and saves nothing. A test fails if a figure on it differs from the saved report.

With Docker, `docker build -t dispute-agent .` and `docker run --rm dispute-agent` rebuild the results. The container does not serve the app.

## Limitations

- All payments, customers, prices and people are made up. No real product, provider or customer was involved.
- It ran one scripted working period. Its reviewers knew the answers, its provider and clock are simulated, and one person wrote the code, the data and the tests.
- An approval proves that a person clicked, not that the person looked.
- An approval ends if the records on the reviewer's page change. A settlement under a very different payee name would not be on that page.
- The largest benefit is released time, not cash. In cash alone, drafting costs money.
- The daily limit is a setting, $8,000 by default, with a warning at $6,800. The planned volume averages about $6,300 a working day. How far a busy day
  goes above that is not measured yet. The limit stops the agent. People who send by hand are counted, not stopped.
- While people send by hand, the app cannot stop somebody who sends without saying so first.
- The plan assumes that analysts working by hand never refund a payment that settled in two parts. Nobody measured that.
- Personas are not sign-in. Do not put this on a network.
- No screen-reader user has tested the pages.
- One person played every role, and nobody independent has reviewed the work.
- In the real model run, one author made the cases, the prompt and the right answers, and nobody else has checked them. Synthetic text is tidier than real text, and each model was asked at "low effort" only. Speed was measured from one home connection, with up to four calls at once.
- You can read this code, but it has no open-source licence ([`LICENSE`](LICENSE)). Please ask before reusing any of it.

Other work in this portfolio: [vamsialla.com/projects.html](https://vamsialla.com/projects.html).
