# Changelog

## 1.0.0, 2026-12-25

- First public version of Stage 24: the local dispute app, its tests, reports, exports and documents, and the Results Explorer.
- The work was done in a private repository. The main steps, with reasons, are in [the decisions](docs/DECISIONS.md): a review found that
  two workers could pay on an ended approval, so everything is now checked again just before paying (D-50). An approval now covers the
  records the reviewer saw (D-52), a day's refunds have a limit (D-53), and every agent starts by drafting only (D-54).
- Recovery and the demo controls check the operator's division as well as the role.
