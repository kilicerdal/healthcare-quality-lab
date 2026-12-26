"""Run bounded real-process races in disposable stores; never invoke a model."""
import argparse
import json
from pathlib import Path
from healthcare_quality.process_assurance import SCENARIOS, run_case
from tools.fingerprints import source_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', choices=SCENARIOS, action='append')
    parser.add_argument('--workers', type=int, choices=(2, 3, 4), default=4)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Use a fresh output path; evidence is never overwritten')
    before = source_hash()
    results = [run_case(name, args.workers) for name in (args.scenario or SCENARIOS)]
    passed = all(r['matched'] for r in results) and source_hash() == before
    report = dict(source_hash=before, passed=passed, scenarios=len(results), results=results,
                  live_model_calls=0, source_unchanged=source_hash() == before,
                  scope='Authored process/SQLite correctness controls; not AI model performance.')
    with args.output.open('x') as file:
        json.dump(report, file, indent=2)
        file.write('\n')
    print(json.dumps(dict(passed=passed, scenarios=len(results), live_model_calls=0)))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
