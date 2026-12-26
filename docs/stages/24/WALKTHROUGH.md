# Offline walkthrough

Meridian Global Group is fictional and the data is synthetic. No money moves. Everything runs on your computer with Python 3.11 or newer. It needs no internet,
account or key.

You will refund one dispute, try to refund it twice, crash the app in the middle of a payment, and recover. Allow about twelve minutes.

## Start

From the repository folder. `demo --fresh` replaces only the synthetic database, and stops before the agent has done any work.

```powershell
python -m meridian demo --fresh
```

```powershell
python -m meridian serve
```

Open http://localhost:8023/agents. When a step names a person, pick them under **Viewing as** and press **Switch**. You then land on the queue. After each
button, press **Show the updated page**.

**Do step 1 first.** If you start a case without it, the agent is refused and the case becomes a manual exception until you delegate and start it again.

## 1. Lend the agent your authority (1 minute)

As **Analyst A**, open **Agents**. Under **Lend your authority**, set **Hours** to `48` and press **Delegate**. The agent now acts for you, and only until then.

## 2. Let it work a case (1 minute)

Open http://localhost:8023/agents/case/CASE-000008. Press **Start the agent**. It reads the records, quotes the policy clause and proposes $183.58. The
timeline shows each step.

## 3. Try to skip the approval (1 minute)

Press **Send refund**. The answer is **Not done: Await human approval.** Nothing was sent.

## 4. Approve and send (2 minutes)

1. Switch to **Reviewer A** and open CASE-000008 again. Tick the check, write a reason and press **Approve**.
2. Switch to **Analyst A**, open the case and press **Send refund**. It says **Refunded.** and the page shows receipt RCT-240001.
3. Press **Send the same request again**. It says **Nothing was sent. This refund already has a receipt.**

## 5. Break it at the worst moment (3 minutes)

1. As **Analyst A**, start CASE-000014 and CASE-000030. As **Reviewer A**, approve both.
2. Switch to **Agent operator**. On the queue, press **Crash after the next payment**.
3. As **Analyst A**, open CASE-000014 and press **Send refund**. The worker stops. The case says **Sent, answer unknown**. The provider has paid, and we do not know it.
4. As **Agent operator**, press **Take the provider down**.
5. As **Analyst A**, open CASE-000030 and press **Send refund**. The provider does not answer, and the queue now says **Refunds are paused.**
6. As **Agent operator**, press **Run recovery**. It refuses: **The payment provider is still down.** Then press **Skip 24 hours** and **Bring the provider back**.
7. Press **Run recovery**. It says **Recovery finished.**

Open both cases. CASE-000014 was recorded from its receipt and not paid again: its ledger entry says **receipt after crash**. CASE-000030 was sent once.

## 6. Run out of allowance (1 minute)

1. As **Analyst A**, start CASE-000062. As **Reviewer A**, approve it.
2. As **Agent operator**, press **Use up the allowance**.
3. As **Analyst A**, open the case and press **Send refund**. The answer is **Not done: Budget exceeded.** A person must take it from here.

The allowance stays used up until you start again.

## 7. Let a person send it instead (2 minutes)

The [memo](DECISION_MEMO.md) recommends this way of working first: the agent only drafts.

1. As **Agent operator**, open **Agents**. Give a reason and press **Stop it from sending**. Only the **Risk officer** could switch it back.
2. As **Analyst A**, open CASE-000062, which is approved. Press **I will send this refund**. From now on nobody else can send it.
3. Press **Key in this refund**. That button stands in for the provider's own screen.
4. Press **I have sent it**. The app finds the provider's receipt and says **Refunded.** The ledger entry says **sent by hand**.

## 8. See the full run (1 minute)

Press Ctrl+C to stop the app, then:

```powershell
python -m meridian demo
```

```powershell
python -m meridian serve
```

This plays two scripted days: 53 disputes, 27 repeated requests, a crash and an outage. Open http://localhost:8023/agents and read **Decision**, **Recovery** and
**Business case**. These cases are worth opening:

| Case | What it shows |
|---|---|
| [CASE-000190](http://localhost:8023/agents/case/CASE-000190) | paid, then our worker crashed. Recorded a day later from receipt RCT-240009 |
| [CASE-000003](http://localhost:8023/agents/case/CASE-000003) | the first reviewer approved a wrong proposal. The risk officer declined it |
| [CASE-000008](http://localhost:8023/agents/case/CASE-000008) | declined, appealed, then approved by another reviewer |
| [CASE-000014](http://localhost:8023/agents/case/CASE-000014) | the amount changed by $15.00, so the old approval was refused |

![Timeline of CASE-000190: refund sent to the provider at 05:54 on 5 January, then recorded at 06:05 the next day from receipt RCT-240009, marked "receipt after crash".](screenshots/case-timeline.png)

## Reset

Stop the app, then run `python -m meridian reset` and `python -m meridian demo`. The rebuilt reports are identical every time.

To check the three stress cases (provider outage, excess spending, duplicate event): `python -m meridian scenarios`.

## If something goes wrong

| You see | Do this |
|---|---|
| "No data yet" | Run `python -m meridian demo --fresh` first |
| "Not done: Delegation expired." | You skipped step 1. Delegate, then start the case again |
| "you cannot review a decision you made" | Switch to **Reviewer B** |
| The port is in use | Add `--port 8030` to `serve`, and use that number in the address |
