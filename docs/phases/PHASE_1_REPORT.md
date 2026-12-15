# Phase 1 report — correctness foundation

## Purpose and scope

This is the first of five phases implementing the agreed 40 upgrades. It covers items 1–8: seven new correctness improvements in this branch, plus the source-provenance guard already implemented separately in draft PR #13. That PR is not duplicated or merged here. The remaining 32 upgrades are recorded in `docs/UPGRADE_40_PLAN.md` and its JSON inventory as phases 2–5.

The purpose is to make the lab's measurements and evidence dependable before attempting more AI-generation improvements. A passing application test suite does not establish that AI-generated financial expectations are correct. The preserved earlier follow-up contains 19 wrong-value cases out of 20; this phase does not relabel or repair them.

## Where the work was built

The owning project is `/Users/erdalkilic/Documents/Healthcare Quality Lab`, repository `kilicerdal/healthcare-quality-lab`. Implementation used a clean isolated clone at `/private/tmp/hql-phase1-2026-12-14`, based on main commit `fb98ba556944d2bb242f86cd1b568fce420f9798`, on branch `codex/phase-1-correctness`.

The original checkout's uncommitted V4 draft and private state were not edited. Historical tracked verification artifacts and screenshots generated in the isolated clone were restored before publication; new evidence lives in `artifacts/phase-1/`. VS Code was not opened. Main merges and releases remain under user review.

## Confirmed problems

The saved baseline reproduction executes trusted source from the exact base Git commit in memory. It records source-file hashes and makes zero model calls. It reproduced:

- A study with one recorded development trial out of eight sealed trials reported `complete=true` and zero planned assessments, despite the plan containing two assessment trials.
- A historical response containing the valid JSON array `[]` raised `AttributeError` during classification instead of becoming invalid output.
- The holdout generator selected only the first 30 catalog templates. Its sampling pool omitted commercial HMO/PPO, dental and vision, despite their presence in the larger coverage catalog.

## What changed and why

| Item | Implementation | Result and purpose |
| --- | --- | --- |
| 1. Honest progress | `study_integrity.summary`, study runner and engineering view | Denominators come from the sealed plan from the beginning. Per-model assessment counts remain visible. The dashboard adds recorded and pending trial counts. |
| 2. Malformed output | `lab_metrics.classify`, `diagnose`, `consistency` | Arrays, scalars, nulls, invalid JSON and malformed record shapes are classified safely. Known transport timeouts stay distinct. Literal records are never rewritten. |
| 3. Balanced holdouts | `lab_domains.holdout` and bank preparation | Seeded round-robin plan sampling covers all eight plans, with counts differing by at most one. The study's 12-case prefix preserves all eight and recalculates metadata after truncation. Inputs contain no expected answers. |
| 4. Source guard | Existing draft PR #13 | Blocks stale or missing study-source provenance. This branch leaves that change separate for review. |
| 5. Summary consistency | `study_integrity` and dashboard reader | Recompute pass/failure/call totals from ordered trial records and validate them against the sealed plan. Reject changed counts, trial identities, freshness/model breakdowns, timeouts, impossible completion, or a displayed summary that disagrees with its primary study. |
| 6. Worksheet invariants | `lab_metrics.consistency` | Check nonnegative integer money, line totals, deductible bounds, cost-sharing conservation, rejected-coverage costs, OOP caps, benefit caps and stored ledger arithmetic/snapshots. Contradictions cannot earn an original-pass label from a stale eligibility flag. |
| 7. Evidence imports | Strict reader, acceptance loader and API | Reject duplicate JSON keys, non-finite numbers, non-object roots, oversized/deep files, path escapes and symlinks. Verify hashes, cohort/input identity, model/profile/step identities and call counts. Reassemble literal per-step model fields and compare them to the stored answer, including exact prior-model quote reuse. Invalid imports fail before authored HTTP controls execute. API failures return explicit 409 responses without inference. |
| 8. Evaluator effectiveness | `tools.evaluator_effectiveness` and CI | Six reference-authored baseline scenarios plus 15 controlled corruptions per scenario test whether the evaluator rejects bad expectations. This score is separate from application mutation detection and AI performance. |

### Completion definitions

`assessment_complete` means every predeclared assessment has a known assessable outcome. `progress.finished` means every planned trial has a recorded status, including explicit `not_run`. `complete` requires the entire sealed campaign to have assessable outcomes; it cannot hide a missing repeat, control, timeout or interrupted trial. A completed study may still have zero passing predictions.

Fresh-input credit in new summaries counts assessed inputs, not an exposure reserved before an unsuccessful call. The underlying exposure record remains retained. Confidence intervals are withheld until the declared assessment denominator has been assessed.

### Literal provenance and preservation

Import verification copies only the same unchanged previous model quote that the generator is already allowed to reuse. It does not calculate missing expected values, repair answers, or provide oracle feedback. A changed stored answer cannot be accepted merely because its file hash was recomputed while the literal response still says something different. JSON parsing and byte hashing use the same file snapshot.

Checksums and consistency checks do not authenticate a model provider or prevent a privileged owner from fabricating an entirely new, internally consistent evidence chain. First-local exposure is not proof of exclusion from external model training. Historical files remain accessible as history and are not silently credited to current source.

## Verification and measured outcome

- **Final full local verification: 1,443/1,443 passed**, zero failures and zero skipped tests. This includes **93 Chromium checks**, **7/7 evaluator seeds** and **5/5 workflow seeds**. The core suite grew from 1,357 to 1,443 checks, including import/tampering and malformed-output regressions.
- **Focused checks: 189/189 passed** before final full verification. Final full verification also includes the additional dashboard-consistency checks.
- **Authored application controls: 88/88 actual HTTP journeys and 34/34 trusted application faults detected.**
- **Evaluator controls: 6/6 authored baselines accepted and 90/90 corruptions rejected**, with no surviving control. These are 15 mutation types across six fixtures, not 90 independent real-world defects or AI cases.
- A separate bank roundtrip exercises 12 balanced inputs across all eight plans through HTTP, with independently compiled authored expectations, and verifies the original input-only bank is unchanged.
- Existing frozen dashboard evidence still loads as historical evidence with its 20 model records. No model inference, numeric repair, cloud API call or human attestation was introduced.
- `pip check` reported no broken requirements. `git diff --check` passed.

Counts overlap and must not be added into a larger independent test/sample claim. The new unit fixtures simulate model output and review metadata; they are not live model performance or actual human signoff.

Two exploratory focused runs used restricted sandbox networking and could not bind a loopback port; the approved local-network execution passed. One targeted command referred to a nonexistent optional file and ran no tests. These setup errors and the earlier passing full-source snapshot are disclosed in `validation-history.json`; final verification is clean.

### Evidence and hosted checks

`artifacts/phase-1/` contains baseline/after reproductions, focused/full JUnit receipts, final source verification, authored HTTP/fault evidence and evaluator-control evidence. The source fingerprint is recorded in these JSON receipts. Hosted branch/PR checks are displayed in the draft PR's Checks tab; the PR description records their final outcomes and links independently from local receipts. CI now runs the evaluator-control command explicitly without model inference.

The qualification blockers in the authored-control snapshot were computed before final hosted acceptance. Those blockers are not a failed HTTP/fault test or a human/model approval. No source hash, model answer or old study was rewritten to force qualification.

## What we achieved and what remains

Phase 1 makes progress reporting truthful, broadens input coverage, prevents several classes of contradictory evidence from being displayed or accepted, and demonstrates that the evaluator rejects a documented set of wrong answers. The implementation is ready for draft review after required hosted checks complete.

It does not establish improved AI numerical accuracy. The next phase is items 9–16: smaller prediction stages, explicit state, controlled prompt/model experiments, separate development failures and fresh scenario-family evaluation. Phases 3–5 then deepen test exploration, documented synthetic healthcare scenarios, and evidence/showcase/engineering quality. Each remains a separately reviewable delivery with its own report.
