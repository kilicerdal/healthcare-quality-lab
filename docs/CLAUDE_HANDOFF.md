# Continuation handoff — Healthcare Quality Lab

## Repository and boundaries

Standalone project: `/Users/erdalkilic/Documents/Healthcare Quality Lab`. Branch: `codex/v88-through-v93`. Tested implementation commit: `3e500e3ebf851d2a8c8ca5b6a501ec4b366c4374`. Do not touch sibling projects or the pre-existing dirty `docs/V4_REPORT.md`. Do not open VS Code unless the user changes that preference. Main/releases are not promoted.

## Delivered

All 70 capability records map to implementation/tests in `docs/V8.8_V9.3_COMPLETION_MATRIX.md`. Six reports cover V8.8 through V9.3. New modules are `lab_generation`, `lab_metrics`, `lab_exposure`, `lab_journeys`, `lab_faults`, `lab_assistant`, `lab_review`, `lab_domains`, `lab_recovery` and `engineering_api`. CLI tools: `engineering_study`, `engineering_campaign`, `engineering_acceptance`; saved UI: `/engineering`.

1353 local and hosted standard checks and 279 full-browser checks passed. 88 authored HTTP journeys and 34 trusted fault controls passed. Final receipts are in `artifacts/v9.3/`. The original V8.7 study remains unchanged.

## Important unresolved results

Do NOT claim reliable AI generation or 70 successful empirical outcomes. The small model abstained 20 times across the bank/paired studies. The larger model froze a prediction with correct copay 7/payout 0, but its reason was 408 characters (schema max 300). `lab_generation.ScopedLab._call` catches ValueError/KeyError/TypeError but not jsonschema.ValidationError; the outer durable lab failed safely, and the controller labeled that job interrupted and stopped seven later trials. This should be classified as invalid output and handled explicitly in a subsequent reviewed change, without weakening the original schema or relabeling the old attempt. The original raw artifact and diagnostic are in `artifacts/v8.8/`.

No original AI test passed this new campaign, so no new AI mutation score is claimed. Authored 34/34 detection must remain separate. Do not use the frozen numeric-subobject diagnostic as accepted/repaired model credit. Actual independent human rule review is pending; review/promotion APIs are implemented but no human attestation has been invented.

The old intermittent Firefox retrieval cause was not conclusively proven. The UI now disables retrieval until binding and shows in-flight feedback; CI retains failure traces/screenshots. Current matrix passed on its first attempt.

## Continue safely

Preserve all raw JSON and the persistent exposure journal. Future prompt changes need a new candidate and new input assessment; do not tune against published heldouts. Do not generate more calls merely to chase passing results. Do not add cloud costs or download models without scope review. Reports document the limits and operating commands. The user is frustrated by delivery time: prefer narrow fixes, bounded runs and concrete evidence over further broad feature work.
