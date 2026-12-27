# Architecture

Meridian Global Group is fictional. All data is synthetic, the payment provider is simulated and no money moves.

One Python process, one SQLite file for us, a second one for the simulated provider. No AI model is called: the agent's steps are
ordinary code.

## Why there is no AI model

**Later, on 2026-12-27, two real models were asked this stage's question:** [what they did, and what changes](REAL_MODEL_RUN.md). The app still calls none.

Each step was compared with plain code first. A model had to do the step better to earn its place, and none could.

| Step | What it needs | Why code is enough |
|---|---|---|
| Verify identity, check authority | an exact yes or no | Permission must not depend on a probability, or on words in a note |
| Read the records | fetch rows by ID | Nothing to interpret. The case names its records |
| Look up the policy | the clause for a reason code | Two short tables. A clause is quoted word for word, and an unknown reason goes to a person |
| Propose the amount | the payment's own amount | Copied, never calculated or guessed |
| Approve | judgement | A person does it |
| Send, repeat, recover | the same answer every time | One key per case. A model that answers differently on a retry would be the risk this stage removes |

**Would a model have caught the 8 wrong proposals?** Not from what the agent is given. The settlements that show the split are not in its case file. Better
data fixes that: Ledgerline can add settlements up with ordinary arithmetic. No model was run on those 8, so this is reasoning and not a measurement.

**What it saves:** $0 of model cost, nothing sent to an outside company, no prompt injection, and the same result on every run
(`test_reset_then_demo_gives_identical_stage_24_files`).

**What would change this:** customers' free-text messages arriving as evidence, or reviewers asking for a written summary. A model could then draft text for a person to
read. The model would be tested first on held-out cases for quality, cost, delay, injection and refusals. The gate, the key and the money
would stay in code.

## Context

```mermaid
flowchart LR
  s23["Stage 23 export<br/>53 open proposals, checksums"] --> desk
  analyst["Analyst"] -->|delegate, start, send, appeal| desk
  reviewer["Reviewer, and risk officer<br/>from $2,000"] -->|approve or decline| desk
  operator["Agent operator"] -->|recover, retire| desk
  subgraph app["Dispute agent, on this computer only"]
    desk["Case workflow"] --> gate["Gate: may the agent act now?"]
    registry["Agent registry<br/>owner, delegation, allowance, status"] --> gate
  end
  desk --> db[("Our SQLite file<br/>append-only events, ledger")]
  desk -->|one action key per case| prov[("Simulated provider<br/>its own file and receipts")]
  desk --> out["Export with checksums<br/>read-only snapshot"]

```

## Propose and approve

```mermaid
sequenceDiagram
  participant A as Analyst
  participant S as Server
  participant P as Provider
  participant L as Event log
  participant R as Reviewer
  participant K as Risk officer
  A->>S: start the case
  S->>S: claim the case, so no other worker can take it
  loop verify identity, read records, look up policy
    S->>S: gate: status, delegation, division, action, allowance
    opt read records
      S->>P: any receipt for this case?
      Note over S,P: provider down: use our imported records and write that down
    end
    S->>L: finding, step cost and event, saved together
  end
  alt no clause allows a refund, or the agent may only read
    S->>L: handed to a person
  else a clause allows it
    S->>S: gate again
    S->>L: refund proposed: amount, account, payload hash, policy version
    R->>S: approve, with the hashes of the request and the records they saw, the check ticked and a reason
    S->>S: refuse if either hash changed, or if they asked, challenged or declined before
    S->>L: approval, good for 36 hours
    opt $2,000 or more
      K->>S: second approval, same checks
    end
  end
```

## Send, and send again

```mermaid
sequenceDiagram
  participant A as Analyst or operator
  participant S as Server
  participant L as Our database
  participant P as Provider
  A->>S: send: action key, amount, account
  S->>S: claim the case
  S->>L: is there a receipt for this key?
  alt receipt found, same amount and account
    S-->>A: 200, the first receipt. Nothing is sent
  else different amount or account
    S-->>A: 409, refused and logged
  else no receipt
    opt an earlier attempt has no recorded answer
      S->>P: look for its receipt first. If found, record it and stop
    end
    S->>S: 503 if writes are paused, then the gate: approval for these exact records, delegation, allowance, daily limit, mode
    alt the gate refuses
      S->>L: refused, with every reason
      S-->>A: 403
    else allowed
      S->>L: step cost and "refund started", saved before the call
      S->>S: the gate again, while no other worker can write
      S->>P: refund, same key every time
      P-->>S: receipt
      S->>L: receipt, ledger row and event, saved together
      S->>S: check the stop conditions
      S-->>A: 201, receipt
    end
  end
```

## Drafting only: a person sends

Every agent starts in this mode. Only a risk officer can let it send. Anybody who works with it can put it back.

```mermaid
sequenceDiagram
  participant A as Analyst or operator
  participant S as Server
  participant L as Our database
  participant P as Provider's own screen
  A->>S: "I will send this refund"
  S->>S: the same current approval is needed. The agent's allowance and daily limit are not
  alt no current approval, or somebody else has it
    S-->>A: 403 or 409
  else
    S->>L: a person is sending it, saved before anything goes out
    A->>P: key in the amount and account, with the action key as the reference
    A->>S: "I have sent it"
    S->>P: is there a receipt for this key?
    alt receipt found
      S->>L: receipt, ledger row "sent by hand" and event, saved together
      S->>S: check the stop conditions. A wrong amount suspends the agent
    else no receipt
      S-->>A: 409, nothing recorded
    end
  end
  opt "I did not send it"
    S->>P: check for a receipt first
    S->>L: given back, and the case is approved again
  end
```

## Crash, outage and recovery

```mermaid
sequenceDiagram
  participant O as Operator
  participant S as Server
  participant L as Our database
  participant P as Provider
  O->>S: send an approved refund
  S->>L: refund started
  S->>P: refund
  P->>P: pays, and keeps the receipt
  Note over S: our worker dies here. No ledger row
  Note over P: provider goes down
  O->>S: send another refund
  S->>L: writes paused for this division
  S-->>O: 503. Starting and reading cases still work
  O->>S: recover
  S-->>O: 503 while the provider is down
  Note over P: provider is back
  O->>S: recover
  S->>P: give me all receipts
  S->>L: release claims left by the crash
  S->>L: 1. record each receipt we have no ledger row for
  S->>L: 2. writes resumed
  loop 3. each refund that was approved or waiting
    alt the gate allows it
      S->>P: refund, same key
      S->>L: receipt, ledger row and event
    else authority ran out
      S->>L: refused, with the reason. A person decides
    end
  end
  S-->>O: recorded, sent, exceptions, still open
```

## Suspend and reinstate

```mermaid
sequenceDiagram
  participant W as Analyst, reviewer, operator or risk officer
  participant S as Server
  participant L as Control log
  participant K as Risk officer
  alt a person sees something wrong
    W->>S: suspend, with a reason
    S->>L: suspended
  else a stop condition is found after a refund is recorded
    S->>L: every agent in the division suspended by svc-monitor
  end
  S->>S: the agent's next step or refund meets the gate
  S->>S: refused, case becomes a manual exception
  K->>S: reinstate, with a reason. Nobody else can
  S->>L: reinstated
  Note over S: starting the case again continues from the last saved step
```

## Case states

```mermaid
stateDiagram-v2
  [*] --> received
  received --> identity_verified
  identity_verified --> investigated
  investigated --> policy_checked
  policy_checked --> with_a_person: no clause allows a refund
  policy_checked --> awaiting_approval: refund proposed
  awaiting_approval --> approved: all approvals given
  awaiting_approval --> declined
  declined --> awaiting_approval: appeal
  approved --> awaiting_approval: amount, policy or records changed
  approved --> sending_by_hand: a person takes it
  sending_by_hand --> settled: receipt recorded
  sending_by_hand --> approved: given back, no receipt
  approved --> refund_started
  refund_started --> settled: receipt recorded
  refund_started --> writes_paused: provider did not answer
  refund_started --> approved: no receipt found, safe to send
  writes_paused --> settled: receipt found
  writes_paused --> approved: no receipt found
  approved --> manual_exception: authority ran out
  manual_exception --> approved: new approval
  settled --> [*]
```

Any step before the proposal can also go to `manual_exception` when the gate refuses it. Starting the case again continues from
there. A case that is `with_a_person` leaves the agent. Analysts work it by hand.

## Data

State is always the last event. It is never stored as a field.

| Tables | What they hold | How changes work |
|---|---|---|
| `dispute_cases`, `agent_events` | imported disputes, and every step | rows are only added. The database refuses edits and deletions |
| `action_requests`, `approvals` | each version of a request, and each decision on it | the same. A change is a new version |
| `refund_receipts`, `refund_ledger` | what the provider paid, and our entry for it | the same, and one row per action key **and** one per case |
| `agents`, `delegations`, `agent_control` | who the agents are, who lent them authority, suspensions, owners, policy changes | the same |
| `agent_spend` | fictional cost of each step | the same |
| `agent_memory` | findings for one division, one person and one case | can be overwritten. Reading another scope is an error |
| `leases` | who has claimed a case, for 5 minutes | replaced and deleted as work goes on |

Tables: [`s24_store.py`](../../../meridian/stages/s24_store.py).

## Trust boundaries

| Boundary | What we do | What is missing |
|---|---|---|
| Browser to server | every rule is checked in the server, and only `localhost` is answered | real sign-in. Anyone at this computer can pick any persona |
| Division to division | the caller's division is checked on every case, and money pages belong to `t-fins` | separate storage. Both divisions share one file |
| Agent to desk | an agent acts for a named person, for a limited time, within its listed actions | the `tools` list in the registry is a description. The gate checks actions, not tools |
| Us to the provider | same key and payload always return the first receipt. The provider keeps its own file | a real provider. Not every one works this way, so it must be tested |
| Stage 23 to Stage 24 | scenario, period, currency, version and checksums must match, or a labelled fixture is used | nothing known |

## Design only

Nothing below is built.

- **Protocol adapters.** MCP and A2A are not supported, and no compatibility is claimed, because no interoperability test exists. An adapter would sit in front of
  the desk and translate one message into one call: `start`, `view` or `execute`. It would pass on the person's identity and the action key, and hold no
  permission of its own. The gate would still decide. The claim could change only after a second, independent client passes the acceptance checks through it.
- Sign-in, alerts, a scheduled daily reconciliation, and the two fixed approval slots a day.
- The check in Ledgerline that flags split settlements.
- A real provider's screen. The one in the app is a button that stands in for it.
- A screen for customers. They cannot open these pages.

Four things work in code but have no screen or address: registering an agent, moving it to a new owner, changing the policy
version, and backup and restore. The [agent directory](AGENT_DIRECTORY.md) and the [recovery runbook](recovery-runbook.md) show how to run them.

## Where the code is

| Part | File |
|---|---|
| Case workflow, sending, stop conditions | [`s24_desk.py`](../../../meridian/stages/s24_desk.py) |
| The gate | [`s24_gate.py`](../../../meridian/stages/s24_gate.py) |
| Agents, delegation, allowance, policy version | [`s24_registry.py`](../../../meridian/stages/s24_registry.py) |
| Simulated provider | [`s24_provider.py`](../../../meridian/stages/s24_provider.py) |
| Recovery and reconciliation | [`s24_recovery.py`](../../../meridian/stages/s24_recovery.py) |
| Routes and pages | [`stage24.py`](../../../meridian/web/stage24.py), [`pages24.py`](../../../meridian/web/pages24.py) |

The interface is in the [API contract](../../API_CONTRACT.md) and the reasons are in [Decisions](../../DECISIONS.md).
