# Healthcare Quality Lab upgrade roadmap

This roadmap expands the existing synthetic quality lab while preserving its evidence boundaries. It is not a payer deployment plan or healthcare compliance claim.

## Guardrails

- Keep all policies, people, claims and payments synthetic.
- Preserve failed, incomplete, resumed and historical evidence; do not rewrite records to improve a score.
- Keep model-authored values separate from independent reference calculations. No reference-assisted repair or automatic release.
- Bind every result and review to the exact source, prompt, model, cohort and run.
- Make human approval explicit and independent for rule-vector reviews and behavior-changing releases.
- Treat held-out inputs, seeds and expected answers as private until a study is sealed.

## Stage 1 — Provenance and review policy

1. [PR #13](https://github.com/kilicerdal/healthcare-quality-lab/pull/13) is merged and adds the missing model-study source-hash gate. Its local acceptance was run against the proposed source before merge; rerun current-source acceptance after subsequent source changes rather than treating the historical receipt as current.
2. Keep study, engineering-acceptance, fixed-rule-review and hosted-CI fingerprints aligned. A fresh CI pass must not rehabilitate stale model results.
3. Obtain a real independent reviewer for all fixed rule vectors. Record reviewer identity, rule/source hashes, decision, notes and time; distinguish a software fixture from a human attestation.
4. Align this policy with the Codex weekly review: only non-draft, independently authored, green, low-risk documentation or patch/minor dependency changes may be auto-approved and squash-merged. Behavior, claim, coverage, security, release and evidence changes remain human-reviewed. Never bypass branch rules.

**Acceptance:** stale and missing provenance are blocked; current provenance remains eligible; all behavior-changing approvals remain independent; the published review policy matches the active automation.

## Stage 2 — Blind model quality

5. Create fresh, sealed, input-only holdouts stratified by rule, lifecycle, amount, boundary, missing evidence and interaction complexity. Keep answers and unused cases inaccessible to Ollama and prompt authors.
6. Add contamination controls: record case authorship and exposure history, prohibit holdout reuse for prompt tuning, and reject cases whose answers were exposed.
7. Compare prompts using matched model, cohort, budget, decoding settings and trial counts. Preserve first attempts separately from retries, resumes, corrections and reference-assisted work.
8. Report per-field correctness and severity: decision, amount, account state, calculation, evidence, explanation, abstention, invalid output and timeout. Never hide critical errors inside an aggregate.
9. Measure abstention quality, calibration and unsafe guessing. Set thresholds from a declared, held-out protocol rather than tuning against the score.
10. Preserve the current model/prompt/data/runtime fingerprint and raw response for every run; keep actual-provider studies separate from offline fixtures.

**Acceptance:** a reviewer can reproduce a sealed study from its manifest; no answer leakage is found; all error classes and denominators are visible; no accuracy claim mixes exposed, resumed, repaired or different-model cohorts.

## Stage 3 — Find what the suite misses

11. Expand the survivor bank from defects the authored suite, blind model tests or mutation suite missed. Store only sanitized synthetic inputs and the independent expected result.
12. Add rule-level and interaction-level mutations for boundary values, missing/duplicate/reordered events, deletions, partial payments, concurrent updates, reversals and stale evidence.
13. Score each mutation as detected, survived, invalid-run or infrastructure failure. Keep infrastructure failures out of defect-detection credit.
14. Retest the full frozen bank after changes; report novelty and regressions separately. Do not expose bank sequences to the model under evaluation.
15. Add metamorphic properties and independent calculations for invariants that do not depend on one fixed expected example.

**Acceptance:** every survivor has a reproducible witness and owner; known controls still pass; detection and infrastructure failure remain distinct; the model never receives the hidden sequence or answer.

## Stage 4 — CI and supply chain

16. Pin third-party GitHub Actions to verified immutable commit SHAs and let Dependabot propose reviewed SHA refreshes.
17. Add a non-blocking Python 3.14 compatibility probe after confirming the pinned test stack installs; retain 3.11–3.13 as the supported matrix until a deliberate support decision.
18. Add an SPDX or CycloneDX SBOM and GitHub artifact provenance to release packages, then document how to verify both.
19. Add repository rules requiring current CI and independent approval for protected behavior changes. Keep workflow permissions minimal and split write permissions by job.
20. Keep the weekly fast/hosted checks, full browser run, fault benchmarks and release rehearsal tied to the exact commit; retain dated evidence and run links.

**Acceptance:** release package, SBOM and attestation identify the same source revision; required checks cannot be bypassed; compatibility claims match observed runs.

## Stage 5 — Dashboard and learning experience

21. Add accessibility checks for key dashboard routes, then manually verify keyboard operation, focus order, labels and error announcements.
22. Show current versus historical status, source/model/prompt/cohort fingerprints, sample size, uncertainty and blocked promotion reasons in each report.
23. Keep explanations grounded in cited evidence and label hypotheses as unverified. Show why a case is blocked and which independent check failed.
24. Add a maintainer view that links a survivor to its rule, authored tests, mutation, model result and remediation without revealing sealed answers.

**Acceptance:** core workflows are keyboard-operable; exported reports preserve provenance; users can trace each result to evidence without interpreting historical results as current qualification.

## Current implementation tranche

The current draft branch implements the review-policy alignment, pins the active workflow actions to verified immutable SHAs, adds a non-blocking Python 3.14 unit/API probe, and generates a CycloneDX SBOM from resolved runtime requirements. On main pushes, a least-privilege job attests the exact source ZIP and SBOM uploaded by the successful release-verification job. Documentation includes consumer verification commands. These changes do not change claim behavior.

The blind-evaluation and survivor-bank improvements, a real independent reviewer for fixed rule vectors, protected-branch rule enforcement, accessibility checks/manual review, and dashboard traceability work remain unimplemented. A human reviewer is still required for those evidence and behavior decisions; the roadmap does not treat fixtures or CI as a substitute.

## Implementation order

1. Source provenance and independent rule review.
2. Blind holdout and contamination-resistant evaluation.
3. Survivor bank and mutation analysis.
4. CI rules and compatibility verification; immutable action references and release SBOM/provenance are implemented on this branch, while protected-branch settings still need an administrator review.
5. Accessibility and evidence-traceability dashboard work.

Each behavior change should have a failing regression first, a passing focused check, full deterministic verification, and hosted CI on the exact PR head. Keep the PR in draft until the evidence and independent review are complete.
