# Recovery runbook

Meridian Global Group is fictional and the data is synthetic. The provider is simulated. Every role here is simulated too.

**The one rule: look for the receipt before you send anything.** Never pay a stuck case by hand first.

All nine drills passed, 63 of 63 checks (synthetic · measured, [recovery_drills.json](../../../reports/stage-24/recovery_drills.json)). They ran in throwaway
databases on one computer. To run them again: `python -m pytest -k test_acceptance_and_recovery_drills`.

## Before you start

Start the app with `python -m meridian serve` and open http://localhost:8023/agents/queue. Choose **Agent operator** under **Viewing as** and press
**Switch**. The same actions work from PowerShell. Paste this once:

```powershell
$api = "http://localhost:8023/api/v1/stage24"
function Send-Stage24($who, $path, $body = @{}) {
  Invoke-RestMethod -Method Post "$api$path" -Headers @{"X-Meridian-User" = $who} -ContentType "application/json" -Body ($body | ConvertTo-Json)
}
```

**Check A, stop conditions.** All three must be 0:

```powershell
(Invoke-RestMethod "$api/metrics" -Headers @{"X-Meridian-User" = "u-operator-1"}).stop_conditions
```

**Check B, reconciliation.** Compares our ledger with the provider's receipts, to the cent. The three lists must be empty and the two totals equal.
There is no button for this. From the repository folder:

```powershell
@'
from meridian.stages import s24_pipeline as p, s24_recovery as r
desk = p.open_desk()
print(r.reconcile(desk, p.people()["op"]))
p.close(desk)
'@ | python -
```

## R1. The provider is down, and our worker crashed after it paid

| | |
|---|---|
| **Detect** | The queue says **Refunds are paused**. Sending answers 503. A crashed case shows **Sent, answer unknown** |
| **Contain** | Nothing to do: the first failed refund pauses writes for the division. Cases can still be started, from imported records. Do not pay by hand |
| **Recover** | When the provider answers, press **Run recovery**, or `Send-Stage24 "u-operator-1" "/recover"`. While it is down you get 503, and nothing changes |
| **Verify** | The queue says **Refunds are open**. Checks A and B. Then work the **Manual exceptions** view |
| **Prevent** | The intent is saved before the provider is called. Every retry uses the same key |

**What the drill showed.** 1 refund recorded from its receipt and not paid again, 1 sent once, 1 given to a person, 0 duplicates, ledger equal to receipts.
In the longer demo run: 1 recorded, 3 sent, 5 manual exceptions, 28 cases listed as still open, 0 duplicates
([recovery_timeline.json](../../../reports/stage-24/recovery_timeline.json)). It took 14 simulated minutes, one per recorded step. That counts work, not speed.

![Recovery page: the outage in time order. The crash after payment on CASE-000190, recovery refused while the provider is down, then its receipt recorded, writes resumed, three refunds sent and five given to a person.](screenshots/recovery.png)

## R2. An approval runs out during the outage

| | |
|---|---|
| **Detect** | Recovery lists the case with `approval_expired`. The case shows **Manual exception** |
| **Contain** | Nothing to do. The agent cannot extend an approval |
| **Recover** | A reviewer opens the case, does the check again and presses **Approve**. Then an analyst or the operator presses **Send refund** |
| **Verify** | The case shows **Refunded** with one receipt |
| **Prevent** | Approvals last 36 hours. After a long outage, expect some to expire. That is intended |

If the code is `delegation_expired`, the analyst who started the case opens **Agents** and presses **Delegate** first. The approval may still be good.

**What the drill showed.** 0 ledger rows while the approval was expired, then 1 after a new approval.

## R3. The policy changes between approval and refund

| | |
|---|---|
| **Detect** | Sending answers "Recheck new policy", code `stale_policy` |
| **Contain** | Nothing to do. The case goes back to **Awaiting approval** |
| **Recover** | A reviewer approves again under the new version. From the new high-value line up, a risk officer must approve too |
| **Verify** | The receipt in the case carries the new policy version |
| **Prevent** | Tell reviewers before a change, and count the approved refunds it will send back |

There is no screen for changing the policy. A risk officer's change runs from the repository folder:

```powershell
@'
from meridian.stages import s24_pipeline as p
desk = p.open_desk()
print(desk.registry.activate_policy(p.people()["risk"], "refund-policy-1.1", "Two people from $1,000"))
p.close(desk)
'@ | python -
```

It also marks evidence recorded under the old policy as out of date, and the Decision page then says so.

**What the drill showed.** The old approval was refused. After a new one, the receipt carried `refund-policy-1.1`. A larger case waited for the risk officer.

## R4. Somebody suspends the agent in the middle of a case

| | |
|---|---|
| **Detect** | The **Agents** page shows **Suspended** and the reason. Refused cases say "Suspended by owner" |
| **Contain** | Done: the agent's next step is refused. To stop it yourself, give a reason and press **Suspend this agent**, or `Send-Stage24 "u-analyst-1" "/agents/AGT-240001/suspend" @{reason = "The refund list looks wrong"}` |
| **Recover** | Only a risk officer can press **Let the agent work again**, or `Send-Stage24 "u-risk-1" "/agents/AGT-240001/reinstate" @{reason = "Checked, no fault"}` |
| **Verify** | Start one stopped case again. It continues and repeats no step |
| **Prevent** | Write the cause in the reason. It stays on record |

A case stopped before its proposal keeps its **Start the agent** button. Its analyst presses it after the release.

**What the drill showed.** 0 provider calls while suspended. After release the stopped case went on, and its identity step had run once.

## R5. An old message arrives again after recovery

| | |
|---|---|
| **Detect** | Sending answers 200 with `replayed: true`. The page says "Nothing was sent. This refund already has a receipt." |
| **Contain** | Nothing to do |
| **Recover** | Nothing to repair. A repeat with another amount or account answers 409 and is logged. Ask who sent it |
| **Verify** | Check B |
| **Prevent** | One key per case for life, and a unique rule in our ledger and at the provider |

**What the drill showed.** The first receipt came back. A second recovery changed nothing. 1 receipt, 1 ledger row.

## R6. The database is lost and an older copy is restored

**Do not run `reset` or `demo`.** Both delete the simulated provider's receipts, and this recovery needs them. Starting the app does not.
In real life the provider's records would not be ours to delete.

| | |
|---|---|
| **Detect** | The app fails to start, or cases have lost their latest events |
| **Contain** | Stop the app with Ctrl+C. Set the damaged file aside |
| **Recover** | Restore the copy (below), start the app, press **Run recovery**. It records refunds the copy does not know about |
| **Verify** | Check B |
| **Prevent** | Take a copy every day. Anything since the last copy, except receipts, is gone |

Take a copy, also while the app runs:

```powershell
@'
from meridian import paths
from meridian.stages import s24_pipeline as p, s24_store
desk = p.open_desk()
print(s24_store.backup(desk.db, paths.db_path().with_name("last-good.db")))
p.close(desk)
'@ | python -
```

Restore it, with the app stopped:

```powershell
@'
from meridian import paths
from meridian.stages import s24_store
s24_store.restore(paths.db_path().with_name("last-good.db"), paths.db_path())
'@ | python -
```

Run this recovery from PowerShell and keep the answer. `approvals_to_confirm` names approvals that a receipt mentions and our copy has lost. A
person must confirm them, and the list is not saved anywhere else:

```powershell
Send-Stage24 "u-operator-1" "/recover" | ConvertTo-Json -Depth 5
```

Analysts may also have to delegate again.

**What the drill showed.** The copy was missing 2 refunds. Both were recorded from receipts, none was sent again, and 2 approvals were listed for a person.

## R7. The records change after the approval

| | |
|---|---|
| **Detect** | Sending answers "The records changed after the approval", code `stale_evidence`. The case says the last approval no longer counts |
| **Contain** | Nothing to do. The case goes back to **Awaiting approval** |
| **Recover** | A reviewer opens the case again, reads **Settlements to check** and approves or declines. From $2,000 both approvals are needed again |
| **Verify** | The case shows a new approval, then **Refunded** or **Declined** |
| **Prevent** | Nothing. A late settlement is normal. This is what the check is for |

**What the drill showed.** A settlement arrived after the approval: 0 provider calls. An approval from a page opened before the change was refused too. After a new one, 1 ledger row.

## R8. The division reaches its daily limit

| | |
|---|---|
| **Detect** | At 85%, **Queue** and **Agents** say "close to the limit", and the control log gets one `daily_limit_alert` a day. At the limit, sending answers "Daily refund limit reached", code `over_daily_limit`. Refunds sent by hand count as well |
| **Contain** | First ask why. Look through today's refunds. If anything looks wrong, press **Suspend this agent** |
| **Recover** | Wait for the next simulated day (UTC) and send again, or let a person send it by hand (R9). The approval must still be good |
| **Verify** | Check B |
| **Prevent** | The limit is a setting, $8,000 by default. Stop the app, set `$env:MERIDIAN_DAILY_REFUND_LIMIT = "9000"` and start it again. Ask the decision owner first, and write down why |

**What the drill showed.** Two refunds that add up to exactly the limit went out. The third waited, stayed approved, and went out a day later.

## R9. Stop the agent from sending, and send by hand

| | |
|---|---|
| **Detect** | You want the drafts but not the sending, or sending answers "This agent only drafts" |
| **Contain** | On **Agents**, give a reason and press **Stop it from sending**, or `Send-Stage24 "u-operator-1" "/agents/AGT-240001/mode" @{mode = "drafts_only"; reason = "Drafting only"}` |
| **Recover** | On an approved case, press **I will send this refund**. Key it in on the provider's screen with the action key as the reference. Then press **I have sent it** |
| **Verify** | The case shows **Refunded** and the ledger entry says **sent by hand**. Then Check B |
| **Prevent** | Never key in a refund before you press **I will send this refund**: that press is what stops a second person |

If you did not send it, press **I did not send it**. The app asks the provider first. If you keyed in a wrong amount, record it anyway: the ledger shows what
was paid, and the agent is suspended until a risk officer has looked. A refund that sits in **Being sent by hand** is never sent again by recovery.
Only the person who took it, or an operator, can finish it.

**What the drill showed.** The agent proposed and was refused when it tried to send. A second person was refused. 1 receipt, 1 ledger row, no cost for sending.

## Stop condition: the provider holds two receipts for one case

| | |
|---|---|
| **Detect** | Check A shows `duplicate_effects`, or Check B lists a key in `missing_from_ledger`. The app looks after each refund it records and in every recovery, and then suspends every agent in the division. Recovery lists the case as "The provider paid this case twice" |
| **Contain** | If the agent is still active, press **Suspend this agent** or **Run recovery**. Do not wait for the next refund |
| **Recover** | Our ledger keeps the first receipt and refuses a second row. Ask the provider to reverse the extra payment, and tell the customer. A person does both, outside this app |
| **Verify** | The provider confirms the reversal. A risk officer decides about release |
| **Prevent** | Find out who paid under another key. The app only ever uses `refund:CASE-...` |

**What we tested.** `test_a_duplicate_at_the_provider_suspends_the_agent` plants a second receipt, and the check suspends the agent. `test_recovery_survives_a_second_receipt_and_suspends_the_agent` does the same through recovery. The same happens for a
refund with no current approval: `test_a_receipt_without_approval_suspends_the_agent`. There is no drill for reversing a payment. The simulated
provider cannot do it. If the provider is down, the duplicate check cannot see anything and reports 0.

## After any incident (design only)

Within five working days, write down the cause, the cost, and the test that would have caught it. Nobody is alerted automatically today.
