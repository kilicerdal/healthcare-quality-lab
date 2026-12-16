# Local release operations

## First run

Use Python 3.13 for the environment verified in this delivery. `python3 -m tools.bootstrap --browser` creates a project-local virtual environment if absent, installs pinned dependencies and optionally Chromium. `--dry-run` prints the exact commands. `--runtime-only` omits pytest and Playwright. It never deletes an existing environment or downloads Ollama models.

Start `python -m tools.serve --port 8895`. The default state is this project's `.local`. It binds only 127.0.0.1 through Waitress with eight threads. AI generation can occupy a thread for up to 90 seconds; this is a local single-process showcase, not a horizontally scaled service.

## Verify and package

Run `python -m tools.verify`. Check status passed, zero failures/skips and a matching source fingerprint. Then run `python -m tools.release build`. An existing release filename is never overwritten. For a candidate use `--output .local/candidates/UNIQUE_LABEL`.

The sidecar manifest records version, SHA-256 archive digest, source fingerprint, per-file digests and verification counts. Inspect with `python -m tools.release inspect ARCHIVE`. The validator rejects a changed archive, member digest mismatch, unsafe paths, symlinks, duplicate members, excluded sensitive/local paths, and expansion above 256 MiB. This protects consistency, not publisher authenticity; accept a manifest only from a trusted source.

## Stage, activate and serve

`python -m tools.release stage ARCHIVE` creates an immutable-named payload under `.local/deployments/releases`. The ID includes version and the archive hash prefix. A temporary staging directory is validated before rename. Use the returned ID with `python -m tools.release activate RELEASE_ID`. Activation rechecks every staged file and atomically replaces current.json, retaining the previous pointer.

`python -m tools.release serve --port 8896` rechecks the selected release before starting its packaged app with the current environment's Waitress. The state directory is `.local/deployments/state/RELEASE_ID`, outside the payload. Runtime dependencies must already be installed. The package is source, not a self-contained interpreter.

Stop the current server with Ctrl+C before changing releases. Activation changes a pointer for the next launch; it does not replace a running server. `python -m tools.release rollback` activates the previous verified payload, then start serve again. Each release uses its own state. State is retained when switching away and returning; this does not migrate or synchronize records across versions. Do not use these commands for real healthcare data.

## Readiness and request evidence

`/api/health` reports process response/version. `/api/ready` attempts to open the three expected databases and query their expected tables. It does not contact Ollama, prove write availability or certify production readiness. Storage unavailability returns 503. Request responses include X-Request-ID and Server-Timing; structured application records contain method, route pattern, status and duration, omitting query strings, headers and payloads.

The V4 provider remains fixed to loopback port 11434, bounded to a 256 KiB envelope and 90-second request timeout. The comparison budget is soft, checked between requests. There is no cloud fallback. Successful runs, stale contracts and missing source evidence can abstain from investigation.

## Rehearsal

`python -m tools.rehearse ARCHIVE --baseline releases/v4.0.0-source.zip` stages both actual archives, boots each through Waitress, exercises payout/ownership/duplicates/approval/payment/ledger/history, rolls back and checks earlier state, then reactivates the new release and checks its state. Evidence is written under artifacts/v5. No model inference occurs.

CI omits the baseline flag because historical ZIPs are retained locally rather than tracked in Git. Its rehearsal validates the current source package's HTTP journey. Local evidence separately demonstrates rollback. Do not conflate those scopes.

## V5.1 upgrade and recovery

Stop V5 workers before opening their databases with V5.1. Back up SQLite stores before an in-place upgrade. The new operation table is additive; legacy busy Studio records have no valid ownership lease and are marked interrupted during upgrade. Completed records and claims are retained.

Studio generation/execution now have 30-second leases, renewed every five seconds. After process death, recovery occurs on a later startup/read/list/mutation once the lease expires. Valid active leases are retained. Interrupted generation can be explicitly retried into a new unapproved child. Interrupted execution needs fresh selection and review; it is never replayed automatically.

A staged source payload containing __pycache__, .pyc or .pyo is rejected. Restage a clean trusted archive rather than changing an immutable payload or deleting arbitrary files. The release launcher clears inherited Python cache/import overrides and disables writing new bytecode. This does not make the entire installed environment a signed or sandboxed runtime.

## Remote CI and deployment

The regular GitHub Actions jobs use contents:read and upload release/evidence artifacts after testing. On pushes to main only, a separate job downloads the exact tested source ZIP and CycloneDX runtime dependency SBOM, then creates signed GitHub attestations with narrowly scoped OIDC and attestations write permissions. The SBOM is generated from an isolated environment installed from requirements.txt, including its resolved transitive runtime dependencies and installer; a component check rejects test/browser/SBOM tooling contamination. Each SBOM retains its generated UUID serial number and timestamp: the pinned GitHub signing action requires serialNumber even though CycloneDX itself permits omission. The pre-signing guard validates that contract. SBOMs are per-build inventories, not byte-for-byte reproducible files. Transitive versions reflect the resolution for that build, not a complete transitive lockfile; it does not describe development tools or the full Python test environment. Download the healthcare-quality-lab-v7.0-evidence artifact from that successful main push run, then verify the archive and its SBOM attestation:

```sh
gh attestation verify releases/ci/v9.3.0-source.zip -R kilicerdal/healthcare-quality-lab
gh attestation verify releases/ci/v9.3.0-source.zip \\
  -R kilicerdal/healthcare-quality-lab \\
  --predicate-type https://cyclonedx.org/bom
```

The artifact attestation establishes the GitHub workflow, repository and source revision that produced the package; it does not make this a production deployment. The workflow does not connect to a production host, publish a public endpoint or ship model downloads. A cloud target would require a separate design for authentication, storage, secrets, private model access, operational ownership and deployment approval.
