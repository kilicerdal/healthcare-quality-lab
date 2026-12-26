# Cross-process assurance batch

## Why this was built

The existing lab exercises concurrent submissions with threads and checks claim operations sequentially. Those are useful, but separate application workers have different connections, locks and process lifetimes. A more professional framework should also verify persisted idempotency, revision conflicts and family balances across actual process boundaries.

This batch adds a reusable bounded process harness, an independent-history checker, focused negative controls and a CLI. It does not change production claim behavior or synthetic financial rules. No production defect is claimed: the demonstrated gap was missing process-level coverage.

## Where and how

The work is isolated at `/Users/erdalkilic/.codex/worktrees/concurrency-assurance/healthcare-quality-lab`, on `codex/concurrency-assurance`, from main `b52a7ba86d8f306355689e099d0d9d6206be44c6`. The original checkout, dirty V4 report and private state are preserved. VS Code was not opened.

`healthcare_quality/process_assurance.py` creates a disposable SQLite database, prepares authored starting state, launches distinct child processes with the explicit `spawn` method and releases them through a shared barrier. Each worker uses its own `BenefitClaims` instance/connection. The parent collects bounded results, checks child identities/exits and reopens the database after workers exit.

The independent `advanced_reference.Oracle` uses the separate Fraction-based benefit reference. It enumerates at most 24 serial orders for 2–4 requests. The observed responses **and** reopened final claim/account state, cached operation keys and individual ledger amounts must match one complete valid history. Canonical JSON comparison distinguishes booleans from integer counters/money. The reference history is never constructed from application answers.

Worker startup and execution have finite time bounds. Infrastructure failures raise errors rather than yielding a passing result. Cleanup terminates only the harness's own workers. There is no arbitrary code execution, interactive-store argument or model invocation.

## New scenarios

| Scenario | Checks |
| --- | --- |
| Same-key payment retries | All workers receive the same saved response; exactly one payment/event transition and one persisted payment entry. |
| Different-key payment race | One payment wins; stale-revision requests are rejected; rejected attempts create no cached operation or extra money. |
| Same-key submission retries | One claim and one reservation; repeated responses match the original snapshot. |
| Same key with conflicting amounts | Only one payload wins; the conflicting payload receives an idempotency conflict. The checker accepts either legitimate winner, not a fixed scheduler order. |
| Reversal retries | One reversal credit, correct stored payment/credit pair, no repeated release of account allocations. |
| Shared-family submissions | Different member claims share family limits correctly under whichever process order commits. Default family case uses the three supported family members; other default races use four workers. |

The tests also exercise two-worker boundaries; reject altered payout, ledger balance/count, revision, family OOP and individual benefit; reject a duplicate persisted payment, phantom cached operation, duplicate worker observation, boolean counters and unbounded enumeration; verify reference independence; and protect existing evidence from CLI overwrite.

## Run and learn

```bash
python -m pytest tests/unit/test_process_assurance.py -q
python -m tools.process_assurance --output /tmp/new-process-evidence.json
python -m tools.process_assurance --scenario payment_replay --workers 2 \
  --output /tmp/new-payment-evidence.json
python -m tools.verify
```

Output paths must be new. No evidence is overwritten. The report contains worker process IDs, requests, observed and reopened state, persisted ledger/operation details and one matching serial-order witness. All identities and money are synthetic. The output is authored engineering evidence, not AI-generated expected-value success.

## Limits

This explores one actual execution per selected case, not every possible OS schedule. Responses/final state are checked against bounded serial orders; no full invocation/response timing trace is collected, so this is not a general linearizability proof. It is a local SQLite test, not a distributed payment network, stress benchmark or production capacity certification. It does not improve or regrade historical AI answers, and makes no claim of higher live AI accuracy.

The fixed scenarios are not a complete generated state-machine suite, crash-injection system or full Phase 3 delivery. The broader proposed work is prioritized in `docs/PROFESSIONAL_UPGRADE_ROADMAP.md`. The separate Playwright dependency PR #25 is not included in this feature.

## Validation

Final source-bound verification and separate receipts follow. Hosted outcomes are maintained in the draft PR body so reporting CI does not alter the tested source.

- **26/26 new focused tests passed.**
- Standalone CLI: **6/6 real-process scenarios matched a valid independent serial history**.
- Full local verification: **1,524/1,524 tests passed**, zero failures/skips: 1227 unit, 203 API, 94 Chromium checks.
- Existing evaluator seeds **7/7**, workflow seeds **5/5** detected.
- `pip check` and `git diff --check` passed. One pre-existing browser-fixture deprecation warning remains unchanged.
- Delivery source fingerprint: `04abde962be210794e3828b8de9ecd3fa5a20851593c89db8ea6b8e4a892df25`. The standalone process report and full verification share this fingerprint.
- New receipts are under `artifacts/process-assurance/`, with SHA-256 checksums and lossless compressed full JUnit. Historical artifacts were preserved.
- Full local verification duration: 312.13 seconds. No paid or local model calls were made.

The project is stronger at detecting race/idempotency failures. This is a scoped assurance delivery, not a completed broader roadmap or improved numerical model result.
