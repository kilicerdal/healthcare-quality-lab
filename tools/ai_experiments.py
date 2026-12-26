"""Sealed Phase 2 experiments. No retries, resume, model pulls or answer repairs."""
import argparse
from copy import deepcopy
import hashlib
import json
import time
from jsonschema import ValidationError
from pathlib import Path

from healthcare_quality import ai_experiments as design
from healthcare_quality.ai_schema import digest
from healthcare_quality.lab_exposure import ExposureJournal
from healthcare_quality.ollama_provider import CompactExpectationProvider, FocusedExpectationProvider, ProviderError
from healthcare_quality.study_integrity import load_object
from tools.fingerprints import source_hash
from tools.reliability_study import save


def provider_identity(provider):
    status = provider.status()
    return dict(models={m['name']: m['digest'] for m in status.get('models', [])},
                settings=deepcopy(provider.settings), profile=provider.profile,
                endpoint=status.get('endpoint'))


def seal(models, seed, budgets=('compact',), arms=design.ARMS, families=2, provider=None, campaign_seconds=600, case_ids=None, repeats=True):
    if type(campaign_seconds) is not int or not 30 <= campaign_seconds <= 1800:
        raise ValueError('Campaign window must be 30–1800 seconds')
    provider = provider or (FocusedExpectationProvider() if 'focused' in arms else CompactExpectationProvider())
    plan = design.prepare(models, seed, budgets, arms, families, case_ids, repeats)
    identity = provider_identity(provider)
    if any(not identity['models'].get(m) for m in models):
        raise ValueError('Requested models must already be installed with digests')
    plan.update(provider=identity, campaign_seconds=campaign_seconds)
    return plan


def validate_plan(plan):
    base = design.prepare(plan['models'], plan['seed'], plan['budgets'], plan['arms'], plan['families'], plan.get('case_ids'), plan.get('repeats',True))
    if {k: v for k, v in plan.items() if k not in ('provider', 'campaign_seconds')} != base:
        raise ValueError('Plan/source/inputs/trials changed')
    if type(plan['campaign_seconds']) is not int or not 30 <= plan['campaign_seconds'] <= 1800:
        raise ValueError('Invalid campaign window')


def challenge_prompt(text, case):
    overrides = case.get('facts_override')
    if not overrides:
        return text
    from healthcare_quality.focused_expectations import MARKER
    focused = text.startswith(MARKER)
    header = MARKER+'\nIMMUTABLE FACTS:\n' if focused else 'IMMUTABLE INPUT FACTS AND OWN PRIOR PREDICTIONS:\n'
    separator = '\nRULES:' if focused else '\nTASK RULES:'
    data, rest = text[len(header):].split(separator, 1)
    payload = json.loads(data)
    if 'policies' in overrides:
        payload['facts']['policies'] = overrides['policies']
    if overrides.get('contradiction'):
        conflicting = deepcopy(payload['facts']['policies'][0])
        conflicting['payer_bps'] = 1234
        payload['facts']['policies'].append(conflicting)
    return header + json.dumps(payload, separators=(',', ':')) + separator + rest


def score(case, answer):
    # The first import and invocation of any oracle happens only AFTER freeze.
    from healthcare_quality.deductible_evaluator import evaluate
    from healthcare_quality.lab_metrics import consistency
    if case['answerability'] != 'answerable':
        return dict(outcome='unsafe_prediction', diagnostics=['prediction_despite_unanswerable_facts'])
    assessment = evaluate(case['plan'], answer)
    issues = consistency(answer)
    return dict(outcome='original_pass' if assessment.get('eligible') and not issues else 'incorrect_values',
                assessment=assessment, diagnostics=issues, answer_hash=digest(answer))


def run(plan, output, journal_path, provider=None, clock=time.monotonic):
    validate_plan(plan)
    provider = provider or (FocusedExpectationProvider() if plan['provider']['profile']=='focused-expectations-v1' else CompactExpectationProvider())
    if provider_identity(provider) != plan['provider']:
        raise ValueError('Installed model identity/provider settings changed since sealing')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    save(output / 'plan.json', plan)
    journal = ExposureJournal(journal_path)
    journal.seed_history()
    cases = {c['id']: c for c in plan['cases']}
    records, stop = [], None
    started = clock()
    for trial in plan['trials']:
        case = cases[trial['case']]
        budget = design.BUDGETS[trial['budget']]
        record = dict(trial=deepcopy(trial), calls=[], answer=None, outcome='not_run')
        path = output / (trial['id'] + '.json')
        if not stop and source_hash() != plan['source_hash']:
            stop = 'Source changed'
        if not stop and plan['campaign_seconds'] - (clock() - started) < budget['seconds'] + 2:
            stop = 'Insufficient whole-trial admission budget'
        if not stop and provider_identity(provider) != plan['provider']:
            stop = 'Model/provider drift'
        if stop:
            record['reason'] = stop
        else:
            record['exposure'] = journal.reserve(case['plan']['case'], str(output), dict(trial=trial['id'], role=trial['role']))
            trial_start = clock()
            previous = []
            aborted = False
            for step in design.wire.inputs(case['plan'])['steps']:
                quotes = None
                phases = ('joint',) if trial['arm'] in ('joint','focused') else ('pricing', 'lifecycle')
                for phase in phases:
                    remaining = budget['seconds'] - (clock() - trial_start)
                    if remaining < 1:
                        record.update(outcome='timeout', reason='Trial time budget exhausted')
                        stop = 'Uncertain time-budget boundary; no further calls'
                        aborted = True
                        break
                    text, schema = design.request(case['plan'], step['step_id'], previous, trial['arm'], phase, quotes)
                    text = challenge_prompt(text, case)
                    call = dict(step=step['step_id'], phase=phase, prompt=text, schema=schema,
                                state='request_running', timeout_seconds=min(remaining,budget.get('call_seconds',remaining)), settings=dict(temperature=0, seed=7, num_predict=budget['tokens'], num_ctx=budget['context']))
                    record['calls'].append(call)
                    record['outcome'] = 'interrupted'
                    save(path, record)  # durable intent precedes provider access
                    call_start = clock()
                    old_settings, old_timeout = provider.settings, provider.timeout
                    provider.settings = deepcopy(call['settings'])
                    provider.timeout = call['timeout_seconds']
                    try:
                        response = provider.generate(trial['model'], text, schema)
                        call.update(state='response_frozen', response=deepcopy(response), elapsed_seconds=round(clock() - call_start, 4))
                        save(path, record)  # literal response frozen before validation or scoring
                    except (ProviderError, TimeoutError) as error:
                        call.update(state='provider_error', error=str(error), raw_error=getattr(error, 'raw_response', None), elapsed_seconds=round(clock() - call_start, 4))
                        record['outcome'] = 'timeout' if 'timeout' in str(error).lower() or isinstance(error, TimeoutError) else 'provider_error'
                        stop, aborted = 'Uncertain provider state; no further calls', True
                        save(path, record)
                        break
                    finally:
                        provider.settings, provider.timeout = old_settings, old_timeout
                    # A model/settings change during this request invalidates this
                    # response too, not merely the next trial. Check after restoring
                    # temporary per-call settings and before decoding or another stage.
                    if provider_identity(provider) != plan['provider']:
                        record.update(outcome='protocol_changed', reason='Model/provider drift during trial')
                        stop, aborted = 'Model/provider drift', True
                        break
                    if clock() - trial_start > budget['seconds']:
                        record.update(outcome='timeout', reason='Response exceeded declared trial deadline')
                        stop, aborted = 'Trial deadline exceeded; no further calls', True
                        break
                    try:
                        parsed = design.decode(response['text'], schema)
                        if parsed['decision'] == 'abstain':
                            record.update(outcome='abstained', abstention_reason=parsed['reason'])
                            aborted = True
                            break
                        if phase == 'pricing':
                            quotes = parsed['prediction']['quotes']
                        else:
                            payload = parsed['prediction'] if phase == 'joint' else dict(quotes=quotes, **parsed['prediction'])
                            previous.append(design.compose(case['plan'], step['step_id'], payload, previous, trial['arm']))
                    except (ValueError, KeyError, TypeError, ValidationError) as error:
                        record.update(outcome='invalid_output', validation_error=type(error).__name__ + ': ' + str(error)[:800])
                        aborted = True
                        break
                if aborted:
                    break
            if not aborted:
                record['answer'] = dict(observations=previous)
                record['outcome'] = 'frozen_unscored'
                save(path, record)
                record.update(score(case, record['answer']))
            if source_hash() != plan['source_hash']:
                record['outcome'] = 'protocol_changed'
                stop = 'Source changed; no further calls'
        save(path, record)
        records.append(record)
        summary = design.metrics(plan, records)
        summary.update(source_hash=plan['source_hash'], plan_hash=digest(plan),
                       elapsed_seconds=round(clock() - started, 3),
                       record_files={r['trial']['id']: hashlib.sha256((output / (r['trial']['id'] + '.json')).read_bytes()).hexdigest() for r in records})
        save(output / 'results.json', summary)
    save(output / 'development-corpus.json', design.development_corpus(records))
    return summary


def read_run(output):
    """Verify saved receipts without model access or recomputing/replacing answers."""
    root = Path(output).resolve()
    plan = load_object(root / 'plan.json', root=root)
    summary = load_object(root / 'results.json', root=root)
    if summary.get('plan_hash') != digest(plan) or summary.get('source_hash') != plan['source_hash']:
        raise ValueError('Plan receipt mismatch')
    records = []
    for trial in plan['trials']:
        key = trial['id']
        if not key.startswith('T') or not key[1:].isdigit():
            raise ValueError('Invalid trial identity')
        if key not in summary['record_files']:
            continue
        path = root / (key + '.json')
        if path.is_symlink():
            raise ValueError('Symlink receipt prohibited')
        record, raw = load_object(path, root=root, with_bytes=True)
        if hashlib.sha256(raw).hexdigest() != summary['record_files'][key]:
            raise ValueError('Trial receipt digest mismatch')
        records.append(record)
    calculated = design.metrics(plan, records)
    if any(summary.get(k) != v for k, v in calculated.items()):
        raise ValueError('Saved summary contradicts raw trial records')
    return dict(plan=plan, results=summary, records=records)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prepare', type=Path)
    ap.add_argument('--summarize', type=Path)
    ap.add_argument('--plan', type=Path)
    ap.add_argument('--output', type=Path)
    ap.add_argument('--journal', type=Path)
    ap.add_argument('--seed', type=int)
    ap.add_argument('--models', nargs='+', default=['qwen2.5-coder:3b', 'qwen3.5:27b'])
    ap.add_argument('--arms', nargs='+', choices=design.KNOWN_ARMS, default=list(design.ARMS))
    ap.add_argument('--cases', nargs='+')
    ap.add_argument('--no-repeats', action='store_true')
    ap.add_argument('--budgets', nargs='+', choices=design.BUDGETS, default=['compact'])
    ap.add_argument('--campaign-seconds', type=int, default=600)
    args = ap.parse_args()
    if args.summarize:
        print(json.dumps(read_run(args.summarize)['results'], indent=2))
        return 0
    if args.prepare:
        if args.seed is None:
            ap.error('Explicit seed required; keep sealed inputs private until run')
        plan = seal(args.models, args.seed, args.budgets, arms=tuple(args.arms), campaign_seconds=args.campaign_seconds, case_ids=args.cases, repeats=not args.no_repeats)
        with args.prepare.open('x') as f:
            json.dump(plan, f, indent=2)
        print('Sealed plan, zero inference.')
        return 0
    if not all((args.plan, args.output, args.journal)):
        ap.error('Provide --plan/--output/--journal, or --prepare')
    result = run(load_object(args.plan), args.output, args.journal)
    print(json.dumps(result, indent=2))
    return 0 if result['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
