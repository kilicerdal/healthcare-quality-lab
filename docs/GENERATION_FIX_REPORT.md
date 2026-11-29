# Generation reliability fixes and completion report

Project: `/Users/erdalkilic/Documents/Healthcare Quality Lab`.

This follow-up completes the schema-validation repair and the previously interrupted trial work. It stays inside the standalone Healthcare Quality Lab. The pre-existing V4 draft and other projects are excluded. VS Code was not opened. Publication to main was explicitly requested by the user.

## Why this work was necessary

The original V8.8–V9.3 campaign implemented the engineering capabilities but did not demonstrate reliable AI expectations. The small model abstained on 20 trials. The larger model produced a 408-character reason where the envelope allowed 300. Although its numeric copay subobject was correct, the full response was invalid. A missing `jsonschema.ValidationError` handler let that known response rejection escape into the job controller. The job failed, and seven later trials were skipped. Correct financial data inside a rejected response was never counted as a passing original test.

The original campaign, raw model text, rejection and skipped entries remain unchanged under `artifacts/v8.8/live-campaign/`. This follow-up uses separate development and study directories under `artifacts/generation-fix/`.

## What changed and why

### 1. Schema rejection is a completed, invalid-output result

`healthcare_quality/lab_generation.py` now catches `jsonschema.ValidationError` alongside parsing/composition errors. It preserves the literal response and records the error type, message and JSON path. It saves that evidence durably before returning an invalid composition. The parent lab completes the known rejected job and releases its lease; the next planned trial can run. Transport failures and genuinely uncertain provider state still stop admission.

`healthcare_quality/lab_metrics.py` reads explicit validation-failure metadata first, so malformed predictions are classified as `invalid_output` instead of being confused with abstention or an interrupted request. No malformed result is promoted into an executable passing test.

### 2. Compact, model-compatible prediction envelopes

The response schema now has two complete, disjoint object branches: prediction with an empty reason and a complete financial prediction, or abstention with a short enumerated reason and null prediction. The public numerical worksheets already explain the calculation; an extra free-text essay creates unnecessary failure surface. Financial expectations retain their existing strict schemas.

A development attempt using partial sibling `oneOf` constraints failed with the local constrained decoder: the small model produced an unrelated shape. That failed attempt is retained as `development/coder-copay.json`. The final schema gives each branch all required properties and rejects additional properties. The second probe, `development/coder-copay-format2.json`, produced a well-formed prediction with wrong numbers; the independent gate rejected it. That distinction matters: format reliability and financial accuracy are separate outcomes.

### 3. Reduce unsupported blanket abstention

The prompt places immutable synthetic facts first, removes irrelevant plans, preserves the existing policy selection facts, and includes rules for the current operation. It explains half-open policy dates, initial zero used balances, exclusions as ordinary coverage outcomes, copay after deductible, and separate claim/member/family state. It explicitly asks for a prediction when the supplied inputs are complete. Genuine inability can still be reported; abstention never earns a pass.

The model receives no reference numeric answers, calculator output or application response. The independent calculator checks frozen answers afterward. Immediate unchanged pay/read/appeal financial snapshots may reuse the exact previous model-authored values; this performs no arithmetic and supplies no reference values. Incorrect previous values remain incorrect.

## How the repair was tested

Four additional regression tests cover the oversized-reason failure, subsequent-job continuation, strict prediction/abstention branches, preservation of raw policy facts, and study continuation after a rejected response. Focused checks passed 29/29. Full current-source local verification passed 1,357/1,357, including 93 Chromium browser checks and all 7 evaluator and 5 workflow fault controls. These counts overlap rather than forming independent accuracy samples.

The generation source was frozen at commit `d876a088c142d78c0096bcc4d4bb0f2c247fa964`, source fingerprint `8dbca2b1bf4a0f887d11f6be142d7bbbd5856dfe7a8d3aa875ef40160b0175ae`. Fresh output/state paths were used. No numerical repair, automatic retry or resume was enabled.

## Measured study results

The small-model bank reassessment completed 12/12 cases, using 12 calls in 106.33 seconds. Blanket abstention was removed: **zero abstentions, zero invalid envelopes and zero timeouts**. All 12 predictions had incorrect values and remain blocked. Producing a prediction is not equivalent to producing a correct test.

The larger-model reassessment completed **8/8 trials**, using 21 calls in 1,106.86 seconds. It includes the rejected-envelope regression and **all seven previously unrun trials**. There was **one original pass and seven incorrect-value failures**, zero abstentions, zero invalid outputs, zero timeouts and no automatic retry, resume or numerical repair. The passing development copay case is excluded from heldout/assessment defect-scoring credit.

| Model / trial | Profile | Result | Calls |
| --- | --- | --- | --- |
| qwen2.5-coder:3b / 12 bank cases | scoped | 12 incorrect-value results | 12 |
| qwen3.5:27b / D88-copay (development) | scoped | original_pass | 1 |
| qwen3.5:27b / D88-family (development) | scoped | incorrect_values | 4 |
| qwen3.5:27b / D88-adjust (development) | scoped | incorrect_values | 5 |
| qwen3.5:27b / D88-appeal (development) | scoped | incorrect_values | 5 |
| qwen3.5:27b / H88-copay (assessment) | scoped | incorrect_values | 1 |
| qwen3.5:27b / H88-family (assessment) | scoped | incorrect_values | 3 |
| qwen3.5:27b / H88-copay (repeat) | scoped | incorrect_values | 1 |
| qwen3.5:27b / D88-copay (prompt_comparison) | control | incorrect_values | 1 |

The seven formerly skipped trials all reached a frozen response and independent check. Their failures remain failures; they are no longer unfinished infrastructure work. The bank plus paired follow-up used **33 actual model calls**. Two earlier development probes are stored separately and excluded from these trial counts.

The detailed diagnoses distinguish the remaining weaknesses:

- Family development: incorrect account accumulation and arithmetic; the read of an earlier claim was repriced instead of preserving that claim's stored financial values.
- Adjustment/reversal: incorrect account allocations, money, claim state, ledger and worksheets.
- Appeal resolution: incorrect claim-state/ledger/worksheet expectations.
- Copay assessment and repeat: allocated 10,013 cents to a 10,000-cent deductible; the correct split is 10,000 deductible and 13 copay. Payout/member totals alone would have missed this error.
- Family assessment: incorrect account usage/worksheets.
- Prompt control: failed ledger expectations despite a simple copay input.

Both assessment inputs were already exposed before this follow-up. Neither passed. The repeat did not demonstrate stable correctness. No new unseen-input accuracy or AI-only defect-detection score is claimed. The model reliability gate correctly remains closed.


## Evidence interpretation

These are reassessments of exposed synthetic inputs. They are not a new unseen-input benchmark. Repeated cases and development cases cannot become independent accuracy samples. The persistent exposure journal records that limitation. Original failures are preserved; new passes do not rewrite them. Human rule review remains pending, and successful software tests do not establish production insurance correctness or general AI qualification.

## Dashboard, evidence and preservation

The command center was rebuilt from the frozen follow-up files on the exact generation source, before the CI-only change described below. It contains all 20 model records and their exact raw-call provenance, passing 88/88 authored HTTP journeys and 34/34 authored trusted fault controls. The bank assessment remains 0/12 and AI-only fault credit is unscored because no assessment case passed. Completed assessment means execution finished; it does not mean the model qualified.

The saved dashboard was checked in Chromium at 1,440px desktop and 390px mobile widths: no page errors, no POST requests, no horizontal document overflow, and 20 model records matching the then-current generation source. Screenshots and the receipt are in `artifacts/generation-fix/`. Loading saved evidence made zero model calls.

Preservation checks confirmed 83 original campaign/study files are byte-identical to the prior delivery and all 91 original saved rows remain in their databases. All four saved V8.6 snapshot records were also compared against the preserved showcase database and remain intact. The V4 draft hash is unchanged. No private SQLite database is included in the publication. Legacy screenshots generated by regression were backed up locally and restored to avoid unrelated historical changes.

## Remaining limitations

The schema crash and skipped execution work are fixed. General model numerical reliability is not solved: 19 of 20 follow-up cases failed. This is evidence that the checker and admission/export gates are necessary, not evidence that AI predictions can be trusted without review. Small samples, exposed inputs, prompt sensitivity and pending independent human rule review prevent qualification. No real beneficiary data, medical advice, real payments, cloud API calls, model downloads or paid subscriptions were introduced.

## Hosted dependency failure and CI repair

The first hosted attempt failed before application verification because the Ubuntu archive/security package downloads failed (`Could not wait for server fd - select (11: Resource temporarily unavailable)`). The Firefox/WebKit and full-browser jobs exhausted installation time limits. An explicit retry also stalled in the same dependency stage and was canceled; this is retained as infrastructure history, not presented as a passing first attempt.

The browser jobs now use the official Playwright Python 1.65.2 Noble AMD64 image pinned to digest `sha256:cbd0a36dc6f6b8e8bb23703cf6cbe19ebe29e5a1ba43271a11a6c8e53c8b65d0`. The registry tag/manifest was checked before configuring it. Browsers and Linux libraries are already present in that image at `/ms-playwright`; application requirements still install from the pinned requirements file, and the full regression/mutation/release commands remain. No failing application test was disabled. Python 3.11/3.12 compatibility browser checks use the same image.

CI commit `6495844` changes only `.github/workflows/ci.yml` and `.github/workflows/python-compatibility.yml`. The final delivery fingerprint is `9a3770eb6b066ea1fc61a5b4715ccfcf4b6565a3e0bed3f322a2c07c01560b99`; generation fingerprint remains `8dbca2b1bf4a0f887d11f6be142d7bbbd5856dfe7a8d3aa875ef40160b0175ae`. The saved 20-model dashboard retains its original fingerprint and therefore displays as historical after this workflow-only change. It is not silently recredited to a different source. A separate `artifacts/generation-fix/delivery-engineering.json` verifies authored HTTP/fault controls against the final delivery source with zero inference. This intentionally keeps the provenance fence strict.


The initial container run exposed two setup issues and is retained separately: setup-python pip caching invoked a launcher whose shebang referenced the host-only path, and Firefox refused a root session whose mounted home directory belonged to `pwuser`. Commit `ba06bab` removes that cache launcher in the container verification job and aligns ownership of the ephemeral container home with the current container user. No HOME environment override is needed. The verification commands and assertions remain unchanged. The local suite also passed 1,357/1,357 on the intermediate CI fingerprint; final-source hosted checks provide the delivery receipt.


The following container run passed Firefox, WebKit and portable Python checks, but 12 provenance tests failed because Git rejected ownership of the mounted checkout; the other 1,345 checks passed, including all 93 Chromium tests. Commit `9de7e20` adds only the exact `$GITHUB_WORKSPACE` to Git's safe-directory configuration after fixing home ownership, and verifies `git rev-parse HEAD` immediately. It does not use a wildcard trust entry or alter the provenance tests. This setup failure is retained in the hosted attempt history.

## Publication and final verification status

The implementation and trial evidence were pushed to public main at `329bda364ab8b1f3b09292286720c298dfc00d03`. All three explicitly dispatched main workflows completed successfully on that commit and final source fingerprint `9a3770eb6b066ea1fc61a5b4715ccfcf4b6565a3e0bed3f322a2c07c01560b99`:

| Final acceptance | Actual outcome |
| --- | --- |
| Main full verification, Python 3.13 | 1,357 passed; 0 failed; 0 skipped; 93 Chromium checks included |
| Main full browser matrix | 279 passed; 0 failed/skipped; 93 each Chromium, Firefox and WebKit |
| Dedicated Firefox and WebKit jobs | Both passed |
| Full Python 3.11 verification | 1,357 passed; 0 failed/skipped |
| Full Python 3.12 verification | 1,357 passed; 0 failed/skipped |
| Portable Python 3.11, 3.12 and 3.13 | All passed, including adapter and evidence-bundle checks |
| Trusted pricing AST benchmark | 27/27 detected; no surviving mutants in this bounded benchmark |
| Authored command-center controls | 88/88 HTTP journeys; 34/34 trusted faults detected |
| Resilience and integrations | Passed; 16 concurrent payment attempts produced one payment/ledger entry; restart/rollback state preserved |
| Portfolio rehearsal | Passed with explicit scripted engineering review; zero model calls |
| Release archive | Built, checksum-inspected, staged and rehearsed through actual HTTP with the engineering command center; passed; zero model calls |

Counts overlap across jobs and controls; they must not be added into a larger independent-scenario or model-accuracy claim. The release-runtime rehearsal did not exercise a baseline rollback (`rollback_verified=false`); the separate resilience check verified rollback state. These distinct receipts are retained rather than conflated.

[Main quality/browser/release workflow](https://github.com/kilicerdal/healthcare-quality-lab/actions/runs/46246610799), [main full Python compatibility workflow](https://github.com/kilicerdal/healthcare-quality-lab/actions/runs/46246612851), [main portable matrix](https://github.com/kilicerdal/healthcare-quality-lab/actions/runs/46246614787).

The downloaded receipts were checked for exact source fingerprint, successful status, test counts, zero skips/failures and the tested main commit. They are saved under `artifacts/generation-fix/`, including `final-main-ci.json`, `hosted-verification.json`, `hosted-browser-results.xml`, Python receipts, `delivery-engineering.json` and the `ci/` controls. Root verification artifacts now reflect actual final-source hosted execution; the earlier local receipts remain separately preserved. Final report/receipt publication changes documentation and evidence only, with the same tested implementation fingerprint.

All 20 follow-up durable jobs are completed, with zero active operation leases. Original study files and saved rows remain preserved. Numerical model qualification remains blocked: execution and engineering delivery are finished, while the 19 wrong-value follow-up results remain visible and unusable as accepted tests.
