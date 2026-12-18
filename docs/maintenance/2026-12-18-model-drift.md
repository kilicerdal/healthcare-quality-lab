# Weekly improvement: reject model drift in the current trial

## Problem and evidence

The Phase 2 runner compared installed model/provider identity with its sealed plan before each trial. If a model changed while a response was being generated, the check at the **next** trial stopped further trials, but the current response could already receive `original_pass` or `abstained`. In a staged arm, lifecycle generation could also proceed after the pricing response came from a changed model identity.

This is a provenance/credit bug: a numerically correct fixture does not qualify as an original result under the declared model identity when that identity changed. It does not demonstrate an actual model replacement in historical live experiments.

Inspection started from current GitHub main `c87172824394b36e96d119243c4a477ec73118fd`, including merged maintenance PRs #20–23. There were no open PRs at selection time. The six new regression combinations all failed against that main runner: predictions were still labeled `original_pass`, and abstentions `abstained`.

## Small scoped fix

After each literal response is saved and temporary per-call settings are restored, compare the provider identity with the sealed identity again, before decoding, assembly, grading, or the next stage. On drift:

- retain the exact frozen response;
- classify the current trial as `protocol_changed`;
- stop all subsequent inference, including the next lifecycle stage;
- retain remaining planned trials as `not_run`;
- award no prediction or abstention credit for the changed trial.

Seven implementation lines add this guard. Six regression cases cover predictions and abstentions across joint, staged and staged-state arms. They assert one request only, preserved response bytes/fields, no assembled answer/assessment, no pass/abstention credit, an incomplete campaign, and unrun later trials. Existing scoring, financial assertions, prompts, policies, model histories and promotion requirements are unchanged.

## Reproduction and validation

The new tests were first executed against the unmodified main runner in a dedicated pytest process, using the same freshly installed pinned Python 3.13 environment as final checks. A temporary plugin loaded that trusted Git source into the test process; files were not reverted under the concurrent full verification. The six expected red tests reproduced the bug. After the fix, **50/50 Phase 2 tests passed**, including those six regressions. `pip check` and `git diff --check` passed.

Initial environment setup selected the machine's old system Python; installation correctly refused the pinned dependencies there. Setup was recreated using Python 3.13. This setup failure is not counted as a test result. Playwright 1.66.0 and its Chromium browser were installed only in the isolated worktree. No dependency pins changed.

New receipts are separate under `artifacts/weekly/2026-12-18/`: compressed expected-red JUnit, passing focused JUnit and `reproduction.json`. Final full-verification results are below. Hosted CI results are maintained in the draft PR body rather than rewriting tested source to record CI metadata.

## Limits and preservation

No live Ollama or paid API calls, model downloads, model campaigns, answer repairs or AI accuracy claims. The fixture answers are explicitly reference-authored offline test controls. A metadata snapshot cannot attest what weights a server actually used, or detect an identity that changes back between observations. This fix fails closed on **observed** drift; it is not a signed runtime attestation.

Work used the supported attached Git worktree at `/Users/erdalkilic/.codex/worktrees/weekly-2026-12-18/healthcare-quality-lab`, from an isolated bare clone. The original project, its dirty `docs/V4_REPORT.md`, frozen artifacts and private state were not modified. Original V4 SHA-256: `26f7f5bf44d5ee30843e821ce7cdb07e22f273f7bc1d73ac9c43d34a5eaa7801`.

Only a branch push and draft PR are authorized. No main push, merge, approval or release is performed by this weekly task.

## Final local verification

- **1,498/1,498 passed**, zero failures or skips: 1,201 unit, 203 API, 94 real Chromium checks.
- Existing evaluator seeds **7/7** and workflow seeds **5/5** detected.
- Full verification: 284.26 seconds; Python 3.13.18, Playwright 1.66.0.
- Delivery source fingerprint: `3f3f6fa3393458f290abfdde9ae46f8e356cfce6060774e29812afe7f936cbb1`.
- The one existing pytest session-fixture deprecation warning remains; the fixture is unchanged by this fix.
- New receipts: `local-verification.json`, lossless `local-results.xml.gz` and `local-output.txt`, alongside the 50-test focused receipt and six expected-red reproductions.

No live model calls were made. These passing checks establish the provenance guard behavior, not an increase in AI arithmetic accuracy.
