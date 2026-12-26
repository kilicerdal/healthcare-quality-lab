# Focused AI expected values and bounded request deadlines

## Purpose and starting evidence

The previous Phase 2 pilot had six wrong small-model development predictions, one 27B timeout and 56 unrun trials. Its 27B pricing call processed 3,067 input tokens and took about 67.7 seconds; the lifecycle call then exhausted the remaining 90-second case budget. Those original files remain unchanged.

The goal here is to improve original expected values and reduce avoidable timeout pressure, while preserving the independent financial checker. Passing software tests is not model accuracy. A model answer is still an `original_pass` only if its complete observations and public calculation worksheets pass the existing strict gate.

## Where this was built

All implementation used the attached worktree `/Users/erdalkilic/.codex/worktrees/ai-expected-values/healthcare-quality-lab`, branch `codex/ai-expected-values`, from main `3ab38a1ebd95fae7e7d8067e92dd24d32911263e`. No VS Code was opened. The original standalone checkout, its dirty V4 report, historical model files and private state were preserved. The unrelated Playwright update PR #25 is not included.

Only already-installed local Ollama models were used. No paid API calls, subscriptions or model downloads were added. The user authorized a draft PR, tests and subsequent merge for this scoped improvement; this is not permission to promote model answers or waive review gates.

## Changes and rationale

### 1. An opt-in focused arm

`healthcare_quality/focused_expectations.py` builds a shorter request from immutable input facts, literal initial zero usage, claim identities and the model's own prior observations. The zero starting balances are a declared initial condition of the lab, not calculator-derived answers. Existing joint/staged arms remain available and remain the default selection for backward compatibility.

Only the current action's lifecycle instructions are supplied. For pricing, the guide names the five remaining-limit fields and their exact symbolic input sources. The focused schema places all five **before-line** fields before line allocations. This helps distinguish policy limits, prior used balances, before-line capacity and final used balances. It changes neither the financial formulas nor the grading requirements.

No expected financial number is filled or restricted to a reference answer. The fixed quote identifier Q01 is a compression alias, not a money value. All monetary worksheet and observation fields remain model-authored.

### 2. One call per focused step and literal snapshot reuse

Focused generation authors pricing and lifecycle together, rather than making a separate pricing and lifecycle request for every step. A pay/read/appeal immediately following the same claim may reuse the exact prior **model-authored** financial quote. It still requires a new model-authored lifecycle observation.

The copy is allowed only when the financial snapshot is unchanged and the prior step/claim identities match. A read of an older claim after another claim does not reuse a stale family/account snapshot. No arithmetic, correction, reference lookup or application response enters this composition. A deliberately wrong model payout remains wrong in the unit test and fails the independent checker.

### 3. Compact output guidance for the unconstrained 27B runtime

`FocusedExpectationProvider` is an opt-in subclass. Legacy providers and prompts retain their original full-schema instructions. Small models still receive native schema constraints. The 27B runtime, which uses prompt-based JSON, receives a shorter field/type shape guide for focused requests.

An early prototype displayed alternatives as a JSON array. The model copied the array, and strict validation rejected it. The final guide explicitly requests **one object**, separates prediction and abstention instructions, and distinguishes bare JSON integers from strings. The complete original JSON schema still validates every response locally. The shorter guide is not a relaxed acceptance schema.

### 4. Declared case selection and deadlines

Plans can seal specific case IDs and an explicit repeat policy before inference, allowing a small experiment rather than admitting an unnecessary 63-trial campaign. Unknown/duplicate selections are rejected. Empty assessment selections do not report assessment completion. Default full plans and repeat behavior are preserved.

Single-step development uses the existing roomy profile: **90 seconds per case, 2,600 output tokens per call**. A separate `paced` profile declares **240 seconds per multi-step case, a 75-second per-request cap, and 1,800 output tokens per call**. Its larger whole-case budget is explicit and is not presented as a like-for-like timeout improvement over 90 seconds. Per-request limits and actual settings are frozen in each call record.

A provider error, timeout, late response or observed identity/source drift still stops further inference. There are no automatic retries, resumes, model substitutions or expected-value repairs. A client timeout does not prove the backend has cancelled; the uncertainty fence remains intact.

## Development and assessment method

Development used only exposed hospital/mixed cases. Rejected prototypes are retained, including the invalid array-shaped outputs and wrong worksheets. Their source fingerprints and raw requests are kept separate from final-source results; they are not retroactively regraded as successful final predictions.

The final strategy was frozen before assessment. Two generated multi-claim inputs were held out from current development. Their values were sealed before results and remained byte-identical when the plan was resealed for the final source. They test year transitions/older-claim reads and shared-family/other-payer/mixed coverage. Their results are not used to retune this version.

Automatic approval review rejected copying the original private SQLite exposure journal because its contents had not been established as non-sensitive. That copy was not performed. A separate journal seeded with the public historical cohort is used instead. Therefore novelty means first exposure in **this study's journal**, not proof of exclusion from the original private journal, other experiments, external systems or model training. This limitation does not weaken numeric validation; it limits freshness and qualification claims.

A same-input hospital control using the existing staged-state arm was sealed before assessment results and is run last. Source, model digest, provider identity, case inputs and 90-second budget can be compared with final focused development. This is one small exposed development comparison, not a randomized population study. Prompt/output-guide/call-count changes are bundled, and cache/load/hardware conditions can affect latency.

## What is checked and what is not

The independent V8.6 financial/worksheet checker, application calculator, benefit rules and promotion thresholds are unchanged. Model responses are saved before validation and complete trial answers before scoring. No reference values are fed back into generation. Source/model identity fences remain active.

Focused software tests cover exact composition, reference/SUT isolation, schema-guide size and typing, model-envelope transport, action-specific instructions, before-line field ordering, false snapshot repair, older-claim reads, frozen selection/repeats, empty assessments, abstentions, deadlines and legacy-provider compatibility. Existing malformed output, interruption, drift, late-response, evidence-tamper and financial checks remain in the suite.

This is an opt-in CLI improvement, not an automatic dashboard/default rollout. The selected pilot is small and does not meet the existing minimum independent-assessment/human-review criteria. Nothing automatically approves AI answers, merges unrelated PRs or publishes a release. The lab rules remain invented synthetic policies, not actual Medicare/commercial coverage advice or compliance certification.

## Learning commands

```bash
python -m pytest tests/unit/test_focused_expectations.py tests/unit/test_ai_experiments.py -q
python -m tools.ai_experiments --prepare /tmp/new-private-plan.json \
  --seed 123456789 --models qwen3.5:27b --arms focused \
  --cases dev-hospital dev-mixed --no-repeats --budgets roomy --campaign-seconds 300
python -m tools.ai_experiments --plan /tmp/new-private-plan.json \
  --output /tmp/new-run --journal /path/to/appropriate-study-journal.sqlite
python -m tools.ai_experiments --summarize /tmp/new-run
python -m tools.verify
```

Prepare does not run inference. Use fresh output paths and preserve raw reports. Published inputs/seeds are exposed and must not be reused as unseen assessments. Do not describe a new empty journal as proof of global novelty. Use the paced profile explicitly for the bounded multi-step cases; report its different budget rather than pooling it with roomy results.

## Final measurements and validation

The measured study outcomes, preserved artifacts and final source-bound test results are appended below. Hosted checks and merge status are recorded in the PR body so CI reporting does not change the tested source.

### Final-source model outcomes

| Group / case | Correct final observations | Complete strict pass | Request seconds | Calls | Timeout |
| --- | --- | --- | ---: | ---: | --- |
| Focused development: hospital | Yes | **Yes** | 41.375 | 1 | No |
| Focused development: mixed medical/dental | Yes | No; worksheet errors | 51.655 | 1 | No |
| Focused reserved: year transition/older read | No | No | 154.392 | 3 | No |
| Focused reserved: shared family/other payer/mixed | No | No | 179.289 | 3 | No |
| Existing staged-state hospital control | Not assessed; incomplete | No result | 89.986 | 2 | **Yes** |

The final focused arm produced correct final financial/lifecycle observations on **2/2 exposed development cases**, but only **1/2 complete strict passes**, because mixed-coverage worksheets still contain errors. On the two reserved multi-claim cases, it produced **0/2 complete passes**, and neither case had all final observations correct. This is **not evidence of reliable generalized AI arithmetic**. We did not tune after those assessment failures or relabel them as passes.

The same-source hospital control matched model digests, provider identity/settings, input case and 90-second case ceiling. Its pricing request took about 60.56 seconds and the lifecycle request timed out after another 29.43 seconds; study wall time was 90.07 seconds. The focused hospital prediction completed correctly in one 41.37-second call. Backend-reported input tokens fell from 3,067 for control pricing to 1,851 for focused prediction (about 39.6% fewer on this input). Because the baseline did not finish, this is not a measured ratio of two successful end-to-end runtimes. Cache/load/order/hardware effects are not isolated, and the changes are bundled.

The separate paced assessment completed all six requests without timeout in 333.922 seconds total. Its 240-second case budget differs from the 90-second development budget, so these timeout rates are not pooled as a like-for-like comparison. Its longest request was about 63.57 seconds, below the declared 75-second per-request cap. Completion means all trials were assessed, not that their expected values were accurate.

No inference was attempted after the final control's uncertain timeout. A server may continue processing a timed-out client request; this run did not retry it or kill a shared model service.

### Rejected development iterations retained

| Study | Trials | Recorded result | Live requests | Source role |
| --- | ---: | --- | ---: | --- |
| Small-model exploratory comparison | 4 | 4 incorrect values | 6 | Earlier development prototype |
| First 27B short-guide prototype | 2 | 2 invalid array-shaped outputs | 2 | Earlier development prototype |
| Typed-guide/initial-state revision | 2 | 2 incorrect worksheets | 2 | Earlier development prototype |
| Final focused development | 2 | 1 strict pass, 1 incorrect worksheet | 2 | Final source |
| Reserved final assessment | 2 | 2 incorrect values | 6 | Final source, no retuning |
| Final existing-arm control | 1 | Timeout/incomplete | 2 | Final source |

**20 local model requests total** were made across these explicitly bounded studies. The original Phase 2 pilot remains unchanged and is not included in that count. Earlier prototypes are negative development evidence, not current-source successes. Exact prompts/schemas/responses are retained for all studies; base-commit-plus-patch source capsules are provided for the later development prototypes. The earliest small-model probe has a source fingerprint and raw requests, not a complete source capsule.

Two prototype full-verification runs were deliberately interrupted (exit 130) when development revealed guide/worksheet issues. They are not claimed as passes or independent product failures. The final source was fully verified after development changes stopped.

### Software verification and evidence

- **1,542/1,542 tests passed**, zero failures/skips: 1245 unit, 203 API and 94 Chromium checks.
- **78 focused/legacy checks passed**, including **18 new focused test cases**.
- Existing evaluator seeds **7/7**, workflow seeds **5/5** detected. One pre-existing browser-fixture deprecation warning remains.
- Final source fingerprint: `eceef415f0133a58a7fdba58295e7aa78eeb9e4682768163725e74fcbdee768a`. Final development, reserved assessment, control and software verification all share this fingerprint.
- Full local verification took 298.81 seconds.

`artifacts/expected-values/model-evidence.tar.gz` losslessly retains 42 newly generated study/plan/source files. `artifact-index.json` records original byte hashes and the compressed archive hash; all archived bytes were verified. `study-summary.json` retains every trial outcome by source. `final-comparison.json` distinguishes observation correctness, strict grading, calls and timing. Separate full/focused JUnit and verification receipts are preserved. No private database is included and no original model answer was edited.

All published assessment inputs/seeds are now exposed. They cannot be reused as unseen assessments. Their first-exposure flags refer only to the isolated journal, as explained above; they do not establish global novelty or training exclusion.

### Outcome and remaining work

We delivered a correctly graded hospital result, correct final observations in both exposed development cases, fewer prompt tokens/requests for that example, explicit finite request limits, and complete multi-step execution without timeouts in this small assessment. **We did not solve multi-claim expected-value reliability:** both reserved cases failed, and the mixed development worksheet remains wrong. Those failures are evidence, not acceptable financial expectations.

The feature stays opt-in, legacy defaults remain unchanged and promotion remains blocked. Next work should investigate the exposed worksheet/state failures as development material, then preregister a new independent assessment with enough cases. Any hybrid calculator-backed mode must be labeled separately rather than counted as original unassisted AI accuracy. This merge does not approve individual AI answers or assert production readiness.
