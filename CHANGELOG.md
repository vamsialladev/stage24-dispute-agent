# Changelog

## 2026-12-27: the owner's approval

- The recommendations and design decisions that an AI assistant drafted are approved by Vamsi on 2026-12-27. The texts, the saved decision files and the tests say so. No result and no figure changed.
- This is the owner's approval. No independent person has reviewed the work.

## 2026-12-27, the real model run

- Two real models, Claude Haiku 5.5 and Claude Sonnet 5.6, were asked this stage's question on 120 synthetic cases, outside the app. The results are in
  [the note](docs/stages/24/REAL_MODEL_RUN.md), with every case and answer in [`realruns/`](realruns/README.md), and on a new tab of the Results Explorer.
- They changed or added to the advice. The change was drafted by an AI assistant and approved by Vamsi on 2026-12-27.
- The app, its exports and its earlier results are unchanged.

## 1.0.0, 2026-12-25

- First public version of Stage 24: the local dispute app, its tests, reports, exports and documents, and the Results Explorer.
- The work was done in a private repository. The main steps, with reasons, are in [the decisions](docs/DECISIONS.md): a review found that
  two workers could pay on an ended approval, so everything is now checked again just before paying (D-50). An approval now covers the
  records the reviewer saw (D-52), a day's refunds have a limit (D-53), and every agent starts by drafting only (D-54).
- Recovery and the demo controls check the operator's division as well as the role.
