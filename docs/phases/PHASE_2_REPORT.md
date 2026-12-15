# Phase 2 — AI generation and measurement

## Why this phase exists

The earlier models still produced wrong financial expectations. A dashboard with passing software tests is not evidence that AI understands claim arithmetic. This phase implements upgrades 9–16 of the forty-upgrade plan: a way to change generation deliberately and measure the original results, including failures, without supplying reference answers.

Phase 1 fixed the reliability of the evidence. Phase 2 uses that foundation to investigate model behavior. It does not change synthetic benefit rules, the independent reference calculator, existing generation routes, frozen historical results, or promotion thresholds. Existing generation remains available; this is an opt-in command-line experiment runner.

## Where the work lives

Implementation and local execution used `/private/tmp/hql-phase2-2026-12-15`, a clean isolated checkout on `codex/phase-2-ai-reliability`, based on the Phase 1 draft branch. The original standalone project under `/Users/erdalkilic/Documents/Healthcare Quality Lab` was read only. Its existing V4 report was preserved. No VS Code, sibling project changes, paid API calls, model downloads, main merge or release publication were required.

The draft PR is stacked on Phase 1 while PR #16 is open. Review the Phase 2 diff against that branch; main includes neither draft automatically. Retarget after Phase 1 is reviewed and merged.

## What was built and why

| Item | Implementation | Reason and acceptance boundary |
| --- | --- | --- |
| 9. Stage complex predictions | Three declared arms: joint, pricing/lifecycle stages, and stages with state tables. Pricing output is frozen before lifecycle generation. | Separate arithmetic from lifecycle fields. Staging costs extra calls and does not guarantee correct money. |
| 10. Explicit model state tables | Claim-indexed literal prior observations plus individually tagged account snapshots and raw member/plan/date identities. | Reduce claim/account confusion without calculating balances or supplying corrected state. A wrong prior value remains wrong. |
| 11. Controlled prompt experiments | Input-only sealed plan, source fingerprint, installed model digests, provider settings, counterbalanced arm order, equal per-trial time/call ceilings, and matched-input comparisons. | Prevent outcome-driven selection of prompts or trials. Joint versus staged measures an architecture change; staged versus staged_state isolates the table block. Actual call/token costs differ and are reported. |
| 12. Development failure corpus | Literal responses, trial provenance and diagnostic categories from development failures only. | Make failures available for future development without moving assessment cases into training examples. No expected values are injected into future prompts. |
| 13. Reserved scenario families | Input-only year-transition/earlier-claim-read and shared-family/other-payer/mixed-coverage families, separate from single-submit hospital/mixed development cases. | Measure structural variation, rather than merely changing amounts or IDs. Local exposure is journaled before inference. These small families are not a representative healthcare sample. |
| 14. Abstention quality | Missing-policy and contradictory-policy controls, correct-reason counts, false abstentions on answerable tasks, and unsafe predictions on unanswerable facts. | Refusing a calculation is not an accurate test; ordinary coverage rejection is still answerable. |
| 15. Model/task/budget profiling | Per-model, budget, arm and task outcomes, calls, latency, tokens and timeouts. Compact and roomy profiles are declared before execution. | Expose operational cost and reliability without pooling incompatible runs. Software supports both profiles; only explicitly run profiles have live evidence. |
| 16. Repeatability | Preselected exact-input repeats; answer-hash equality and both-correct measurements kept separate. | A consistently wrong answer can be repeatable. Repeats never count as fresh assessments. |

## How generation works

1. `seal` checks that requested allowlisted models are already installed, records their digests/settings, freezes the input cases and trial order, and sets zero retries, resumes and repairs.
2. Before an admitted trial, the runner checks source/model identity and remaining whole-trial time. It journals exposure before accessing the model. A read-only SQLite backup of the existing exposure journal was used for the live pilot, so prior local history was not reset or modified.
3. Before every request, the runner saves a `request_running` intent containing the exact prompt, schema and settings. After return, it saves the literal response before validating or scoring it.
4. Joint generation authors quotes and observations together. Staged generation authors a quote, freezes it, and passes that exact model quote into a separate lifecycle request. Assembly copies fields; it never performs financial arithmetic.
5. State tables index only already-authored model observations. They do not query SQLite claim state, an application endpoint, the reference calculator or a repaired answer.
6. Only after every response in a completed trial is frozen does the independent evaluator check the assembled answer. Evaluator results do not feed later model requests; all prompts and comparisons were declared in advance.
7. An abstention ends that trial without a passing answer. Invalid output stays in the evidence. A provider error, timeout, late result or source/model drift stops subsequent inference; remaining trials stay visible as `not_run`.
8. `--summarize` checks recorded file hashes and recomputes the summary from saved trial records without model access or modifying answers. These are integrity receipts, not signed attestations or independent human validation. This runner does not import results into promotion readiness.

## Verification approach

The focused tests use explicitly oracle-backed provider fixtures to verify software plumbing. They are not AI success evidence. Tests check exact staged composition, literal state copying, no reference/SUT calls during prompt construction, freeze-before-score ordering, disjoint input families, malformed responses, incorrect values, true/false abstentions, same-wrong-answer repeats, matched comparisons, both budget groups, insufficient admission time, late responses, provider failures, interruption intents, model drift and receipt tampering. Existing API, unit and browser suites verify that the opt-in runner does not break the application.

Live inference uses local Ollama only. The pilot is a fixed, capped experiment, not an automatic prompt search. It is not rerun until it produces a better score. Raw wrong answers are retained. Outputs are never corrected by a calculator and then counted as original AI answers.

## Commands for learning and replay

From this checkout with the project's existing environment:

```bash
python -m pytest tests/unit/test_ai_experiments.py -q
python -m tools.verify
python -m tools.ai_experiments --prepare /tmp/private-plan.json \
  --seed 1234567 --models qwen2.5-coder:3b qwen3.5:27b \
  --budgets compact roomy --campaign-seconds 600
python -m tools.ai_experiments --plan /tmp/private-plan.json \
  --output /tmp/new-experiment --journal /path/to/persistent-exposure.sqlite
python -m tools.ai_experiments --summarize /tmp/new-experiment
```

Keep new plans and seeds private until their first assessment; once published, they cannot serve as unseen assessments. Use a persistent journal; a new empty journal does not prove novelty. A plan must be executed against the same implementation and installed model identities. Prepare does not start inference. Output directories must be fresh; the runner refuses overwrites and resumes. CLI exit code 1 means the campaign was incomplete, not that all original answers were wrong. Consult per-trial outcomes to assess correctness.

## Practical limits

- Benefit rules and scenarios are invented lab rules, not current Medicare/commercial coverage advice or compliance certification.
- Freshness means first exposure in the supplied local journal. It is not evidence about pretraining, external conversations or other computers. Matched arms/models reuse the same inputs; later arms are exposed comparisons, not independent new inputs.
- Equal time/call ceilings do not make actual compute equal: staged generation uses up to two calls per step. Token settings are per call. Model warmup, hardware and ordering may affect latency.
- A client timeout cannot prove that the backend stopped generating. This is why the runner stops further calls after uncertainty. It does not automatically kill a shared Ollama service.
- The operating system may interrupt an atomic file replacement; this is not a claim of fsync durability. A hard kill leaves a running intent, not a passing result, and no resume path is provided.
- Prompt staging and state tables are hypotheses to test, not a promise of improved accuracy. Small cohorts do not establish production readiness. Existing readiness gates and independent review requirements remain in force.
- Phase 3–5 upgrades remain planned. Broader dashboard integration is reserved for the presentation phase.

## Final verification and live pilot

Measured local results and the evidence index follow. Hosted check outcomes are maintained on the draft PR to avoid changing the tested source merely to record CI metadata.

### Live findings — no accuracy improvement claimed

The sealed pilot declared **63 trials**, three installed local models (`qwen2.5-coder:3b`, `qwen2.5:3b`, `qwen3.5:27b`), three arms, the roomy profile (2,600 output-token ceiling per call, 90-second whole-trial ceiling), and a **600-second campaign ceiling**. It stopped at **147.456 seconds** after provider uncertainty:

| Result | Count | Interpretation |
| --- | ---: | --- |
| Completed original predictions | 6 | All were the single-submit hospital development case: two small models across all three arms. |
| Correct original predictions | 0 | **0/6 completed predictions passed.** This is not a score of 0/63 or an unseen-assessment score. |
| Incorrect values | 6 | Wrong arithmetic/account usage and stored-ledger fields remained visible. |
| Timeout | 1 | The 27B staged-state trial froze pricing in about 67.7 seconds, then exceeded the remaining lifecycle time budget. |
| Not run | 56 | Inference stopped as declared, rather than continuing against an uncertain backend. |
| Model requests | 12 | Ten from completed small-model trials, two from the timed-out 27B trial. |
| Completed fresh assessments / abstention controls / repeats | 0 / 0 / 0 | These capabilities passed offline plumbing tests but were **not demonstrated live** in this interrupted pilot. |

The small-model hospital predictions confused policy limits with used balances, treated submit as payment, and produced inconsistent cost sharing. For example, the independent **post-freeze** check expected payout 40,002 cents and member share 21,001 cents for the 61,003-cent hospital input; small-model answers included payout 50,003 or 51,003 cents and nonzero submit ledger balances. These diagnostic reference values were never placed in model prompts or used to repair output.

Within this tiny development-only sample, staging and an initially empty state table did not improve correctness. No inference can be made about state-table usefulness on later multi-claim steps, since those trials did not run. The 27B trial produced no complete evaluable answer. The timeout demonstrates the stop-and-retain path, not successful timeout reduction. Compact settings were tested as software configuration only; this pilot used roomy settings only. Do not compare these results with earlier versions as a matched-cohort improvement.

### Evidence and reproduction

- `artifacts/phase-2/live-results.json`: full planned denominators, matched comparisons, task profiles and all 63 recorded outcome slots. Recorded slots include `not_run`; they are not 63 attempted trials.
- `artifacts/phase-2/live-pilot.tar.gz`: lossless copy of all 66 original plan/result/corpus/trial JSON files, including literal prompts, schemas, settings and responses. No numeric answer was changed.
- `artifacts/phase-2/artifact-index.json`: original file SHA-256 values, archive checksum and measured outcomes. Every archived file was verified against its original bytes.
- `artifacts/phase-2/focused-results.xml`: the 44 focused software tests; oracle-backed fixtures are explicitly separate from live AI evidence.
- The live development-failure corpus has six entries. Assessment, repeat and abstention-control rows are excluded.

Extract the archive into a fresh temporary directory and run `python -m tools.ai_experiments --summarize /tmp/extracted/live-pilot` to verify its receipts and recompute its summary without inference. Publication exposes **all** planned cases, including unrun assessments; they cannot be reused as unseen inputs. The copied journal was updated to record that publication. The original journal was preserved.

### What we achieved and what remains

All eight Phase 2 features are implemented as an opt-in experiment workflow. We can now compare generation architectures, retain literal failures, distinguish abstention and timeouts from accurate tests, profile costs, and avoid claiming that repetition or software test success proves model reliability.

**We did not achieve improved live AI accuracy or complete the live assessment.** A future explicitly sealed study needs newly reserved inputs and an operationally suitable model/time budget; this pilot must remain unchanged. Any next prompt change should be developed against the exposed development corpus, then frozen before another independent assessment. Nothing in this phase qualifies generated answers for automatic acceptance or production use.

### Final local software verification

- **1,491/1,491 tests passed**, zero failures or skips: 1,195 unit, 203 API and 93 real Chromium checks.
- **44 focused Phase 2 tests passed**; 7/7 existing evaluator seeds and 5/5 workflow seeds were detected.
- Full source fingerprint: `c0fb5e9f6cee33bf84634882edc80f558c8d988e862b15c2ebb2cfdba84f89a5`. The live pilot and final verification share this fingerprint.
- Full verification duration: 291.97 seconds; receipts: `artifacts/phase-2/local-verification.json`, `local-results.xml` and `local-output.txt`.
- Archive byte hashes and saved live summary were checked without making another model request.

The test suite is green; the live AI pilot is incomplete. These statements describe different evidence and must remain separate.
