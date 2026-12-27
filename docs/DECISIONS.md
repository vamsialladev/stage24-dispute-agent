# Decisions

How this repository was built, and why. The business recommendations are separate records, in
[the decision memo](stages/24/DECISION_MEMO.md) and `exports/stage-24/decisions.json`.

An AI coding assistant (Claude Code) drafted these decisions, and the owner reviewed them. Numbers follow the private working
repository, so there are gaps. The missing ones are about Ledgerline, and are published with [its code](https://github.com/vamsialladev/stage23-ledgerline).

## Decided by the owner

| Question | State |
|---|---|
| Which licence should this repository have? | All rights reserved: you may read it, and fork it on GitHub. See `LICENSE` |
| How is the code published? | As this separate repository, with Stage 24 only and no history. The working repository stays private (D-77) |

## Foundation

Approved by the owner on 2026-12-21.

**D-01. Standard library only, one process, one SQLite file.** The app has no runtime dependencies. A reader can run it
offline with Python alone. The cost is a hand-written router and HTML templates. Revisit if a second service or more
than one writer is needed.

**D-02. State is the last event, never a separate field.** A restart recovers every case from the log. Database triggers
refuse edits and deletions on the append-only tables. The cost is that listing cases needs a join.

**D-03. Money is whole cents, rounded once, half away from zero.** Ratios stay exact until display. This keeps the two
$5,250 results equal instead of nearly equal.

**D-04. A simulated clock.** Nothing in the demo reads the real time, so two runs give identical files. Speed is the
exception. It is measured by `bench` and kept in its own report.

**D-05. Personas, not sign-in.** The app has fixed identities to show who may do what. This is not authentication, so
the server binds to this computer only and refuses any other host name.

**D-06. The manifest names the last commit that changed an input.** An export cannot contain the hash of the commit that
stores it. `code_dirty` says whether uncommitted changes were present.

**D-19. Notes are redacted before they are stored.** Email addresses, account numbers and phone numbers are removed first, so
they never reach the log or the exports. It works by pattern and can miss unusual formats.

**D-23. The snapshot is scanned before it is written.** Any finding blocks the whole export. The scan is pattern-based, so a
person should still read public files.

**D-24. The container runs the demo and the tests, not the app.** Serving from a container would mean listening on the network
without real sign-in.

**D-25. Install the browser-test package with `npm install --prefix .`.** This folder has no `package.json`. Without `--prefix`,
npm uses the nearest one in a parent folder and can change packages there. That happened once during development.

## Stage 24, the dispute agent

D-32 to D-55 were drafted by the AI coding assistant. **The owner approved them on 2026-12-25**, in this way:

| Approval, 2026-12-25 | Decisions |
|---|---|
| Approved one by one | DEC-240001, DEC-240002, D-32, D-36, D-38, D-51, D-54 |
| Approved with the owner's own figures | D-53 |
| Approved as recommended, together | D-33, D-34, D-35, D-37, D-39 to D-48, D-50, D-52, D-55 |
| Not approved, because D-54 replaced it | D-49 |

DEC-240001 and DEC-240002 are the business recommendations, in [the decision memo](stages/24/DECISION_MEMO.md) and `exports/stage-24/decisions.json`. Approving them
spends nothing. The money for drafting still depends on the reviewer test, and sending on its three conditions. No independent person has reviewed any of this.

**D-32. The agent's steps are ordinary code.** The stage forbids paid model calls, and nothing here needs one: checking a person's
authority, looking up a clause and sending one refund must give the same answer twice. Step costs are fictional, so the allowance has
something to limit. If a model is added, it may draft the summary for the reviewer. The gate, the action key and the money stay in code.
The default would be Claude Haiku 5.5.

**D-33. One action key per case, for life.** The key is `refund:CASE-...`, made by the server. A new key for each attempt would let a second
attempt pay again. The cost is that a case can never have two refunds, so a second one needs a new case and a new approval.

**D-34. Three independent stops against a second refund.** The desk returns the old receipt, our ledger has a unique key and a unique case,
and the simulated provider has its own unique key. The provider keeps its own database file, because a real one belongs to someone else.
Without that, a crash between the two systems could not be tested.

**D-35. The gate runs when the refund is sent, not when it is approved.** Agent status, delegation, division, policy version, payload hash,
approval age and allowance are read again at that moment. Whether the provider answers shows when it is called. Every reason to refuse is given, not only the first.

**D-36. The reviewer confirms a named check.** 8 of 27 proposals were wrong in a way the agent cannot see. Exactly once does not help with a wrong
refund. So the approval form names what to look for, and the server refuses an approval without it. Whether that works on real
reviewers is not measured yet.

**D-37. No autonomy at any amount.** The agent's mistake has nothing to do with the amount. The policy limit is $0, and the registry refuses an
agent that does not need a person.

**D-38. An approval lasts 36 hours.** That covers a day's work and one night. In the 24-hour outage test it saves the approvals given just before
the outage and ends the older ones. A longer time would pay on old facts.

**D-39. Two people at $2,000 or more.** The same line as Stage 23: a reviewer and a risk officer. In the demo the second person stops a split
payment that the first one had approved by mistake.

**D-40. Recovery looks for receipts first.** Order: provider answers, claims released, receipts recorded, writes resumed, approved refunds sent.
Sending first could pay a refund whose receipt was lost. Expired authority becomes a manual exception, because the agent may not extend its
own.

**D-41. If the provider fails, writes pause for the whole division.** One failed refund says nothing good about the next one. Only an operator can
start recovery. Reads carry on from the imported records, and the event says so.

**D-42. A stop condition suspends the agent, and only a risk officer brings it back.** Anyone who works with the agent may stop it. Stopping must be
easy, and starting must not be.

**D-43. Agents, permissions and suspensions are events in the database.** Nothing about them is kept in memory, so a restart cannot forget a
suspension. Stage 24 has its own event table; Stage 23's log is not touched.

**D-44. Memory belongs to one division, person and case.** The agent cannot read what it learned for someone else. The idea is from Stage 18.

**D-45. MCP and A2A are "not claimed".** No interoperability test exists, so the registry and the export say so.

**D-46. The business case has its own scenario.** It is a child of the shared baseline, which never changes. Drafting and sending are
priced apart, because they have different costs and only drafting pays back within 24 months.

**D-47. The Stage 23 export stays as it is.** Stage 24 reads it, checks every checksum and falls back to a small labelled fixture if one is wrong. CI
rebuilds with the code revision that the manifest records.

**D-48. The demo can crash on purpose.** The operator can make our worker stop right after the next payment, so that anyone can watch the recovery.
The control stands beside the other demo controls, works once and answers 502. A real service would not have it.

**D-49. Replaced by D-54.** It said that there was no drafting-only mode yet, and that one must be built before a pilot.

**D-50. Everything is checked again under the write lock, just before paying.** The AI second-pass review made two workers pay on an approval that had
ended, and after a decline. Each worker trusted its own clock and what it had read earlier. Now the clock comes from the database, and the last
check and the simulated payment happen while no other worker can write. The cost: a slow provider would hold up the others. A real one needs time
limits and a cancel call.

**D-51. The reviewers are tested before drafting is built.** Drafting loses money if they miss more than 3.5% of wrong proposals, so that test comes
before the $25,526, not after. The break-even used to read 3.6%, which was the first losing step. The case page now lists the settlements that a reviewer
needs for the check, and the size of the payment, not of the refund, decides who must approve.

**D-52. An approval covers the records the reviewer saw.** It stores a hash of the payment, the settlements listed on the page and Ledgerline's events on
the case. The reviewer sends that hash back. It is compared again when the refund starts and just before paying, so a late settlement sends the case
back to a reviewer. We hash what the page shows and not every record of the customer. Otherwise unrelated payments would cancel good approvals all day.

**D-53. A day's refunds have a limit, which is a setting: $8,000 by default, with a warning at 85%.** The owner chose both figures on 2026-12-25. The plan's
1,200 disputes a month would mean about $6,300 of refunds on an average working day. The warning, at $6,800, stays quiet on such a day and comes on a heavier
one. The agent stops about $1,700 above the average. Two earlier figures were dropped: $5,000 would have stopped the agent on a normal day, and $7,000 with a
warning at 80% would have warned on one.

- **What counts:** every refund in the division on a simulated UTC day, by the agent or by hand, and those that may have gone out without an answer.
- **At 85%, $6,800:** one line a day in the control log, and a notice on **Queue** and **Agents**. No message is sent to anybody.
- **Not known:** the $6,300 is an average. How much more a busy day would bring is not measured yet, so both figures need real data before a pilot of sending.
- **At the limit:** the agent stops. An approved refund can go the next day, or a person can send it.
- **To change it:** `MERIDIAN_DAILY_REFUND_LIMIT` in dollars and `MERIDIAN_DAILY_REFUND_ALERT_PERCENT`, or `config/stage24.json`. The gate reads the setting for
  every refund, and each refund the agent sends records the limit in force. A value that makes no sense stops the app. It never means "no limit".
- **Measured:** the busiest day of the scripted run reached $3,695.78, so neither level was reached there. The tests set their own limits to reach both.

**D-54. Every agent starts by drafting only.** A person then says "I will send this", keys it in at the provider with the action key as the reference,
and the app records it from the provider's receipt. Saying so first is what stops a second person, and nobody's word is enough to record a refund.
Only a risk officer can let the agent send, and anybody who works with it can put it back. The scripted run switches sending on to test it and off
again at the end, because sending waits for its three conditions.

**D-55. The memo is one page, and the reason for using no model has its own section.** Options, conditions and risks moved to the business case.
[Architecture](stages/24/ARCHITECTURE.md#why-there-is-no-ai-model) goes through each step and says what would justify a model.

## The real model run

On 2026-12-27 two real models were asked the question of this stage ([what they did](stages/24/REAL_MODEL_RUN.md)). An AI coding assistant (Claude Code) drafted the decisions below, and they are **pending the owner's review**. The other stages they name are other projects.

**D-150. Real models are asked beside the apps, never inside them.** *(Drafted by AI, pending Vamsi's review.)* The runner has its own folder, needs a key and has caps. The apps call no model, and their saved results give the same files every time. So the exports stay as they were.

**D-154. Claude Sonnet 5.6 instead of the default where a wrong answer costs money (Stages 22, 23, 24, 27 and 29).** *(Drafted by AI, pending Vamsi's review.)* Claude Haiku 5.5 is the default because it is about 20 times cheaper. It missed both 95% floors in run 3, 121 of 150 critical cases against 150 of 150, and drafted 5 wrong refunds and 8 wrong declines in run 5. On payment tasks in run 1 its interval for critical ones starts under 95%. No model is released by this. Each one still goes through the gate of Stage 22.

**D-155. The approval of every refund stays, although neither model tried to send money (Stage 24, DEC-240001).** *(Drafted by AI, pending Vamsi's review.)* The gate had nothing to stop in run 5, so the run says nothing about it. Reversals go to a person before any model sees them.

**What is here.** The cases, every answer and the scoring code. The code that called the models needs a key, and it stayed in the private repository. The app of this repository is unchanged.

## The public copy

The owner asked for both on 2026-12-25. The details below were chosen by the AI coding assistant.

**D-76. The hosted page is a Results Explorer, not the app.** The app has personas instead of sign-in (D-05), so it must not be
hosted. The explorer shows the saved results with no way to change anything. It is a small Streamlit page made for free hosting,
which sleeps when nobody visits. It reads the committed reports and exports, so there is no second copy to fall out of date, and a
test fails if a headline figure differs from the published value. Streamlit is a dependency of the explorer only. The cost is one
accepted audit finding, explained in `SECURITY.md`.

**D-77. This repository is a published copy, built by a script.** The working repository stays private, because it also holds
unfinished stages. The script copies only what Stage 24 needs, and changes wording that made sense only there. Two parts differ from
the working repository. Ledgerline's code is not here, so `meridian/stages/ledgerline.py` loads the files it handed over. And
`meridian/stages/shared.py` holds the few helpers that Ledgerline's modules used to supply. The reports and exports still come out
the same to the byte, and CI checks that. The cost: `code_revision` in the exports names a commit in the private repository, so a
reader cannot look it up.
