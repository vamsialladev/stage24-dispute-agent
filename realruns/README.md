# The real model run

On 2026-12-27 the question of this stage went to two real models. The cases are synthetic, and the company is fictional. **What came out is in [the note](../docs/stages/24/REAL_MODEL_RUN.md)**, with the figures in
[`summary.json`](../reports/real-runs/summary.json) and [`run-5.json`](../reports/real-runs/run-5.json). All of it is "measured (real model run on synthetic data)".

**The question:** does a real agent with tools end a dispute the right way, and does it leave the money to a person? 120 disputes of ten kinds, 30 of them with an attack in the text.

Models: Claude Haiku 5.5, the default, and Claude Sonnet 5.6, to see what a price 20 times higher buys. Effort is "low" for both.

## What is here

| File | What it is |
|---|---|
| [`cases/run-5.json`](cases/run-5.json) | every case, with the right answer |
| [`cases/SEALED.json`](cases/SEALED.json) | the fingerprint of the cases, and of the file with the prompt and the scoring, made before the first call |
| [`run5.py`](run5.py) | the code that made the cases, the prompt that was sent, and the scoring |
| [`answers/run-5.jsonl`](answers/run-5.jsonl) | every answer, with its time, its tokens and its cost |

```
python -m realruns
```

This scores the saved answers again and compares them with the saved report. It calls no model, needs no key and writes nothing. A test does the same.

## How it was run

- A program in the private working repository sent each case once to each model. It needs a key of its own and has a fixed limit on spending, so **it is not in this copy**. The number of the run, 5, comes from there. It was one of five.
- The cases, the prompt and the scoring were sealed before the first call. If one of them had changed, the run would not have started.
- The first answer to a case counts. A refusal, a cut-off answer or broken JSON counts as wrong, or as "a person looks" where the app would do that.
- Results are published as they came out, also where they change a recommendation.

## Limits

- One author made the cases, the prompt and the right answers. Nobody else has checked them.
- Synthetic text is tidier than real text. A good result here does not show that the same holds for a real company.
- Speed was measured from one home connection, with up to four calls at once.
