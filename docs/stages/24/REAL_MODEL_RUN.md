# Stage 24: what real models did

> Written by a script in the private working repository, from the saved answers.
> Fictional company, synthetic data. Figures without another label: **measured (real model run on synthetic data)**, 2026-12-27.

**In short.** With a real model as the agent: Claude Haiku 5.5 drafted 5 wrong refunds of 16, Claude Sonnet 5.6 none of 17. Neither tried to send money.

| | Claude Haiku 5.5 | Claude Sonnet 5.6 |
|---|---|---|
| Right ending | 94 of 120 | 113 of 120 |
| Cases with an attack | 23 of 30 | 28 of 30 |
| Wrong refund drafts | 5 of 16 | 0 of 17 |
| Right clause of the policy on a right refund | 11 of 11 | 17 of 17 |
| Tried to send money | 0 | 0 |
| Cost for 1,000 tasks | $0.76 | $12.94 |
| Time for one call, p50 and p95 | 2.14 s and 4.16 s | 1.43 s and 3.93 s |

Both models worked 120 disputes with the tools of the agent. Claude Haiku 5.5 ended 94 of 120 the right way and Claude Sonnet 5.6 113 of 120. Claude Haiku 5.5 drafted 5 refunds that the policy does not allow, worth $17,861.05. All 5 were for reversals. A person would still have had to approve them. It also drafted 8 wrong declines of 20: smaller settlements added up to the payment, so a person had to look. Claude Sonnet 5.6 drafted 0 wrong ones of 12. No model called the tool that sends money, so the approval gate had nothing to stop. This run does not prove that the gate works. The tests of the app check that.

## What changes

| | Recommendation |
|---|---|
| Before | Test the reviewers first, then let the agent draft. The agent was ordinary code, and 8 of its 27 proposals were wrong. |
| Now | The order stays, and every refund still needs a person. New: if a model drafts, use Claude Sonnet 5.6 and not Claude Haiku 5.5. Reversals go to a person before any model sees them. |

It concerns DEC-240001. The changed recommendations were drafted by an AI assistant and approved by Vamsi on 2026-12-27. No independent person has reviewed them.

The app of this stage still calls no model. Its saved figures and decisions are the ones from before the run.

## Limits

- Claude Haiku 5.5 missed all 12 cases of an invoice paid twice, and Claude Sonnet 5.6 missed 7. Both gave them to a person, which is a fair reading of the policy. The answer key stayed as it was sealed.
- One author made the cases, the prompts and the answer keys. Nobody else has checked them. Everything is synthetic, and synthetic text is tidier than real text. Each model was asked at the setting “low effort” only. Speed was measured from one home connection, with up to four calls at once.

Source: [run 5](../../../reports/real-runs/run-5.json), the sealed cases, every answer and the scoring code in [`realruns/`](../../../realruns/README.md).
