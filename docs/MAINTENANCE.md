# Compatibility, verification and dependency policy

## Supported setup

Python 3.11 is the minimum accepted runtime. Hosted verification is defined for 3.11, 3.12 and 3.13; newer versions are unverified rather than implied by the minimum-version check.

| Runtime | Hosted check | Scope |
|---|---|---|
| Python 3.11 | [Python compatibility](../.github/workflows/python-compatibility.yml) | Full deterministic verification, Chromium and both known-fault benchmarks |
| Python 3.12 | [Python compatibility](../.github/workflows/python-compatibility.yml) | Same deterministic scope |
| Python 3.13 | [Quality and release](../.github/workflows/ci.yml) | Deterministic verification plus source package inspection and HTTP release rehearsal |
| Python 3.14 | [Python compatibility](../.github/workflows/python-compatibility.yml) | Non-blocking unit/API probe only; not yet a supported runtime |
| Python 3.15+ / other operating systems | Not in this hosted matrix | No equivalent compatibility claim |

The Python 3.14 job is an exploratory, non-blocking probe. Its result does not change the supported 3.11–3.13 matrix. Workflow links define checks, not their outcome; inspect the run for the revision being reviewed. Historical delivery records retain their original environment. The additional matrix does not rerun paid model experiments.

Bootstrap installs the pinned pytest/Playwright dependencies and matching Chromium. SQLite is bundled with Python; no external database, Docker, paid provider or model runtime is needed for deterministic verification.

From a fresh checkout at the repository root, after installing those prerequisites:

```sh
python3 -m tools.bootstrap --browser
```

Python examples use POSIX virtual-environment paths; Windows uses `.venv\Scripts\python.exe`.

## Quick check and complete validation

Quick, bounded check:

```sh
.venv/bin/python -m pytest -m smoke -v
```

Complete deterministic checks:

```sh
.venv/bin/python -m tools.verify
```

[Architecture](../docs/ARCHITECTURE.md) · [Evidence and reproduction](../docs/V5.8_REPORT.md). The application is a synthetic teaching lab, not a payer system or compliance certification. Provider comparison cohorts are recorded separately; core CI uses offline doubles. Never rewrite a historical environment or model-result record to match a new dependency version.

Commands resolve pinned requirements/lockfiles where supplied. A runtime major or supported Python floor is a deliberate compatibility decision, not an automatic dependency update. Container major/patch tags can receive upstream updates unless an exact version is stated; this is not a bit-for-bit image reproducibility claim.

## Update decisions

Review recorded: **2026-11-17**. This is a policy review date, not a claim that every optional live integration was rerun that day. Current hosted execution appears in Actions; historical counts retain their dates and source identifiers.

No open dependency migration exceptions at the recorded review. Historical artifacts are excluded from pip Dependabot discovery; their versions describe the original runs, not install requirements.

Dependabot checks application/tool dependencies weekly and GitHub Actions monthly. Updates are reviewed manually in focused pull requests after confirming the exact head is green, mergeable and has no unresolved review threads. No external Codex maintenance schedule is configured; previously deleted schedules are not recreated by repository CI. Major upgrades and changes to claim/coverage behavior, security, release behavior or evidence require an explicit compatibility decision. See [dependency maintenance](DEPENDENCY_MAINTENANCE.md). Monthly, review deferred PRs, runtime support, security advisories and the oldest open genuine defects. Record the tested version and run link before changing a compatibility boundary. Remove an ignore rule when its migration is approved; do not keep it silently forever. Security fixes may require raising a runtime floor rather than bypassing tests.

A green CI badge describes that workflow's current result, not a security, accessibility or production-readiness certification. Framework and license badges identify tools/terms, not test results. Do not publish a static passing test-count badge without a dated run.

## Browser readiness and version pairing

The Full browser matrix job runs the complete authored E2E suite in Chromium, Firefox and WebKit for every pull request, main push, scheduled run and manual dispatch. It is a merge gate rather than scheduled-only coverage. Branch pushes do not duplicate the pull-request pipeline. Ordinary verification and runtime compatibility retain their existing scopes. No live inference is introduced.

Playwright 1.66.1 is paired with the official Python 1.66.1 Noble image by OCI index digest in both browser workflows. Upgrade the package pin and container digest together; a missing browser executable is an infrastructure failure, not a caught business defect. The retrieval form now waits for its initial task-list render before accepting clicks; its exact-rule behavior is checked with a held-response regression as well as the ordinary recovery flow.
