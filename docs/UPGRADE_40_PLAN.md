# Forty-upgrade implementation plan

Each phase has scoped code, relevant regression checks, a detailed report and a draft PR. Main merges remain under user review. Existing historical evidence and private state remain preserved.

| Phase | Focus | Items | State |
| --- | --- | --- | --- |
| 1 | Correctness foundation | 1–8 | Implemented and locally verified; draft review pending; item 4 was merged through PR #13 |
| 2 | AI generation and measurement | 9–16 | Implemented for draft review; software checks and live pilot reported separately |
| 3 | Deeper test exploration | 17–24 | Planned |
| 4 | Synthetic healthcare scenarios | 25–32 | Planned |
| 5 | Evidence, showcase and engineering | 33–40 | Planned |

## Acceptance approach

Phase 1 closes reproducible correctness gaps without model inference. Phase 2 measures bounded local-model changes with preserved raw outputs and separately reserved inputs; successful implementation does not guarantee numerical model accuracy. Phase 3 adds generated/concurrent failure exploration with replayable seeds. Phase 4 introduces documented synthetic rules before expanding the independent reference and application. Phase 5 improves presentation, maintainability, tracing, security and CI efficiency.

Reports disclose exact checks, remaining limits and PR boundaries. No phase automatically approves AI answers, supplies calculator repairs as original model credit, merges main, or publishes a release.

## Upgrade inventory

1. Fix study completion reporting — phase 1.
2. Harden malformed-response classification — phase 1.
3. Balance holdout generation — phase 1.
4. Review source-provenance guard PR 13 — phase 1.
5. Validate study-summary consistency — phase 1.
6. Strengthen worksheet invariants — phase 1.
7. Validate evidence imports — phase 1.
8. Measure evaluator effectiveness separately — phase 1.
9. Stage complex model predictions — phase 2.
10. Explicit model state tables — phase 2.
11. Controlled prompt experiments — phase 2.
12. Development failure corpus — phase 2.
13. Fresh scenario-family assessments — phase 2.
14. Measure abstention quality — phase 2.
15. Profile installed models by task and budget — phase 2.
16. Measure repeatability — phase 2.
17. Generated state-machine tests — phase 3.
18. Cross-claim interleavings — phase 3.
19. Cross-process idempotency — phase 3.
20. Exposure-journal concurrency — phase 3.
21. Transaction-boundary failure injection — phase 3.
22. Versioned API contract — phase 3.
23. Bounded randomized regression — phase 3.
24. General failure reduction — phase 3.
25. Benefit-year transitions — phase 4.
26. Coordination-of-benefits workflows — phase 4.
27. Retroactive eligibility corrections — phase 4.
28. Related hospital encounters — phase 4.
29. Dental frequency and lifetime limits — phase 4.
30. Vision benefit timing — phase 4.
31. Prescription quantity and refill rules — phase 4.
32. Missing and contradictory eligibility facts — phase 4.
33. Dashboard run summary — phase 5.
34. Complete failure replay — phase 5.
35. Explain blocked decisions — phase 5.
36. Matched-cohort version comparisons — phase 5.
37. Consolidate version infrastructure — phase 5.
38. Experiment-wide tracing — phase 5.
39. Security scanning and dependency review — phase 5.
40. Remove duplicated CI work — phase 5.

## Concurrent work

PR #13 was merged while phase 1 was being implemented. Phase 1 inherited PR #14's existing Firefox test-race fix and current-entry documentation. PR #14 has merged, and phase 1 targets main directly. PR #15 contains related supply-chain work; it is separate from this correctness delivery and must be reconciled before phase 5.

Phase 2 software is implemented; its live pilot is incomplete and showed no accuracy improvement (six wrong predictions, one timeout, 56 unrun). See `docs/phases/PHASE_2_REPORT.md`. Items 17–40 remain planned.
