# Professional upgrade roadmap

This roadmap distinguishes what exists, what this change adds and what remains proposed. More tests are useful when they detect a distinct defect, not merely when the count grows. All healthcare rules here are synthetic lab policies, not actual Medicare or commercial coverage determinations.

## Current position

The project already has independent financial references, real browser/API checks, seeded fault controls, a command-center dashboard, source-bound evidence, local Ollama experiments and CI/release rehearsals. Phase 1 and Phase 2 are merged. The observed Phase 2 pilot was incomplete: six wrong development predictions, one timeout, 56 unrun trials. Software CI does not turn those into accurate model answers.

The first new batch adds **real spawned-process SQLite races**, rather than duplicating existing thread-based checks. This implements a bounded portion of the earlier deeper-exploration roadmap, not all of Phase 3. The existing Playwright dependency PR #25 has separate browser-image alignment failures; this feature does not silently include or merge that upgrade.

## Prioritized improvements

| Priority | Upgrade | Concrete deliverable and acceptance |
| --- | --- | --- |
| 1 | Complete the AI expected-value investigation | Freeze one small development hypothesis, model digest and budget; preserve every original response; assess separately reserved inputs with exact per-field grading. Report unrun/timeouts alongside correct answers. No calculator repairs counted as original AI output. |
| 2 | Smaller model arithmetic contracts | Experiment with coverage/remaining-limit/allocation/lifecycle stages, each model-authored and schema-bound. Compare matched original answers and actual latency/call cost with the existing joint/staged arms. No guaranteed accuracy gain. |
| 3 | Cross-process idempotency and races | **Added in this batch:** six race scenarios, independent serial-history matching, persisted ledger/account/operation checks and a reproducible CLI. |
| 4 | Generated multi-step lifecycle journeys | Generate valid transitions across multiple claims with fixed seeds; compare each operation with the independent oracle. Include pay/adjust/reverse/appeal/resolve and invalid transitions. This extends existing fixed journeys and single-calculation random properties. |
| 5 | Cross-claim interleaving exploration | Enumerate bounded action schedules with dependency constraints; verify earlier claim money and current family/year balances independently. Retain the exact schedule as a replay artifact. |
| 6 | Transaction-boundary crash injection | Inject failures between account, claim, event, ledger and operation-cache writes. Reopen the database and prove all-or-nothing state; test process termination separately from ordinary validation failures. |
| 7 | Exposure-journal process races | Race semantic-equivalent inputs from separate processes; assert exactly one first-local-exposure record and persistent provenance. Keep this distinct from model training exclusion. |
| 8 | Versioned API contract | Add an explicit OpenAPI document and verify request/response schemas, errors and backward compatibility against actual routes. Keep invalid inputs and permission cases in the contract suite. |
| 9 | State-aware failure reduction | Extend the current prefix reducer to dependency-preserving step/line/amount reduction. Keep the same witnessed mismatch and record the reduction budget without rewriting original evidence. |
| 10 | Metamorphic lifecycle properties | Extend existing calculation relations to lifecycle conservation: payment does not reserve balances twice, reversal restores only its own allocation, exact replay preserves its saved response, later claims are not repriced. |
| 11 | Stronger synthetic benefit-year scenarios | Explicitly test late payment/reversal/adjustment of prior-year claims while new-year accounts are active. Document which date controls accounts and preserve policy snapshots. |
| 12 | Richer synthetic coverage workflows | Introduce documented rules for dental frequency/lifetime limits, vision timing and prescription quantities before extending both application and independent reference. Do not imply real-plan compliance. |
| 13 | Missing/contradictory eligibility facts | Distinguish unknown, inconsistent and excluded facts in synthetic requirements and tests. Verify safe error/abstention behavior rather than invented coverage decisions. |
| 14 | Phase 2 results in the dashboard | Integrate the new sealed experiment format into the existing evidence view: planned/attempted/unrun, raw answers, repairs, per-arm outcomes, task cost, freshness and completion. Do not attach model results to unrelated authored cases. |
| 15 | One-click complete failure replay | Export the exact inputs, versions, call metadata and mismatch paths; replay in disposable state. Preserve original model outputs; replay must not rerun the model silently. |
| 16 | Honest version comparison | Compare only matching scenario cohorts/rules/models/settings. Label changed cohorts, exposed repeats and different budgets rather than displaying misleading aggregate improvements. |
| 17 | Experiment-wide observability | Link trial, request, worker, database operation and artifact identities across the experiment. Extend existing HTTP request tracing to the study lifecycle. |
| 18 | Performance and resilience baselines | Add bounded endpoint workloads and recorded latency/error distributions, including SQLite contention and restart behavior. Use measured budgets, not invented capacity claims. |
| 19 | Accessibility and reproducible demo | Add keyboard/focus/label checks to the current browser suite, plus a short deterministic demo script showing a real caught failure and its evidence. Automated checks are not a complete accessibility audit. |
| 20 | Maintainability and CI efficiency | Consolidate duplicated version infrastructure; select fast checks by meaningful change scope while preserving a required full gate. Keep package pins, browser images, SBOM/signing and security controls aligned. Reconcile existing work instead of opening duplicate PRs. |

## Suggested delivery order

1. Deliver and review the cross-process assurance batch.
2. Run the bounded AI investigation before claiming improved numerical reliability.
3. Add generated stateful histories, transaction-crash tests and replay/reduction tools.
4. Expand documented synthetic healthcare rules and contract coverage.
5. Integrate trustworthy evidence into the dashboard and polish the learning/showcase path.

Each batch should have a draft PR, exact local/hosted validation, preserved old evidence and a report explaining why the change matters. Merges and releases remain separate decisions. Approved local tools suffice for this batch; cloud-model providers should have explicit authorization, budgets and comparable measurements before use.
