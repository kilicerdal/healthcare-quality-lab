# Phase 2 evidence

The live pilot is incomplete: six wrong predictions, one timeout, 56 unrun slots, 12 model requests. There are no live fresh-assessment, abstention-control or repeat results. Software-fixture successes are not AI evidence.

`live-pilot.tar.gz` losslessly retains 66 synthetic JSON files, including wrong original outputs. `artifact-index.json` lists their original byte hashes and the compressed archive hash. Extract into a fresh directory and use `python -m tools.ai_experiments --summarize <directory>/live-pilot` to inspect without inference. All published inputs are now exposed, including planned but unrun assessments. Do not reuse them as fresh holdouts.

See `docs/phases/PHASE_2_REPORT.md` for the implementation, scope and validation. Full local verification receipts are added after verification. Hosted outcomes are maintained in the draft PR body.
