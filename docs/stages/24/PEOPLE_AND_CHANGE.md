# People and change

Meridian Global Group is fictional. Every person and role is simulated. Hours are synthetic · projected ([business_case.json](../../../reports/stage-24/business_case.json)).

**Decision asked of the Head of Payments Operations (simulated):** before drafting starts, say what the freed analyst hours are for. The whole case rests on them. **Review:** 2027-04-07.

## What changes

| Hours a month | Today | Agent drafts | Change |
|---|---:|---:|---:|
| Analysts (4) | 442.6 | 230.3 | 212.2 freed |
| Reviewers (2) | 14.3 | 61.1 | 46.8 added |

| Who | Today | With drafting |
|---|---|---|
| Analysts | Read, decide, record and send each dispute | Lend the agent their authority for up to a week, take the cases it hands over, send approved refunds by hand after saying so in the app, record appeals |
| Reviewers | Glance at a refund, about 2 minutes | Look for a late or split settlement, about 6 minutes, and confirm it by name. They become the scarce resource |
| Agent operator | No such role | Watches the queue, runs recovery, reconciles every day, keeps the registry |
| Risk officer | No such role in this process | Second approval from $2,000, owns policy versions, releases a suspended agent, can veto sending |

**What could go wrong for people.** Reviewers get four times the hours, and most proposals look right. That is how people stop reading. Analysts keep
only the unclear cases, so each remaining hour is harder.

## Training

Six hours each for four analysts and two reviewers: 36 hours, about $1,526 of their time.

1. **Four hours in class.** Late and split settlements, with the 8 wrong proposals from our own test. How to delegate, approve, decline and stop the agent.
2. **Two supervised hours** on real work.

The 8 of 27 wrong proposals are synthetic · measured ([workflow_metrics.json](../../../reports/stage-24/workflow_metrics.json)).

Anyone may press the emergency stop. Nobody needs permission first.

## Who decides

| Decision | Recommends | Approves | Runs it | Handles appeals |
|---|---|---|---|---|
| Drafting and sending | Payments automation lead | Head of Payments Operations. The risk officer can veto sending | Agent operations manager | Customer resolution lead |
| One refund below $2,000 | The agent, for a named analyst | A reviewer who did not ask for it | Analyst or operator sends | Another reviewer |
| One refund of $2,000 or more | The same | A reviewer and a risk officer | The same | Another reviewer and a risk officer |
| Suspend the agent | anyone who works with it | nobody: it stops at once | the server | |
| Release the agent | Agent operator | Risk officer only | the server | |
| Let the agent send | Payments automation lead | Risk officer only | the server | |
| New policy version | Payments automation lead | Risk officer | Agent operator | |

The server enforces the rows about refunds, suspension, release, sending and policy. The first row is a rule for people. All roles are simulated.

## How we will know it is used well

Targets are proposals.

| Measure | Now | Target for a pilot |
|---|---|---|
| Disputes that start with the agent | not measured yet | 80% by week six |
| Wrong proposals reviewers miss, in a weekly test with planted cases | not measured yet | 3.5% or less |
| Minutes per review | not measured yet; 6 assumed | 4 to 8. Much faster means nobody is looking |
| Freed hours spent on the agreed work | not measured yet | reported every month |
| Appeals that change the decision | not measured yet. The scripted run has one appeal | watched, no target |

## What we tell staff

> From next month an agent will read disputes and draft refunds. It cannot refund anything without one of you.
>
> It is wrong in a way you can catch. In our test, 8 of 27 drafts were for payments that had already settled in two parts. The agent cannot see that. You can.
>
> Take the time to look. We will plant some wrong cases to test the process, and we will not rate you by name. If something looks wrong, stop the agent. You
> do not have to ask.
>
> No posts go because of this step. The hours it frees go to the work your manager will agree with you before we start.

The last paragraph is a promise the Head of Payments Operations must be ready to keep. If not, do not send it.

## A disagreement, and how it was settled

The risk officer (simulated) did not want an agent near the payment provider. Their point: a person who clicks "approve" all day stops reading. The automation
lead had good test results, 0 second refunds after 27 repeats. The risk officer answered that the tests proved the payment and not the reviewer. That was
right: nobody has tested a reviewer.

So both gave something up. The lead dropped sending from the first step and accepted a test of reviewers. The risk officer accepted drafting, with a named
check on every approval and a 36-hour limit. The risk officer wants a veto on sending, and the objection stays in the record
([decisions.json](../../../exports/stage-24/decisions.json)).
