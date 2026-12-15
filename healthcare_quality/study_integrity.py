"""Derive progress from sealed trials; reject contradictory imported summaries."""
from collections import Counter
from copy import deepcopy
import json, math
from pathlib import Path
from healthcare_quality.ai_schema import digest
from healthcare_quality.lab_metrics import interval

ASSESSED = frozenset(('original_pass', 'incorrect_values', 'invalid_output', 'abstained'))
OUTCOMES = ASSESSED | {'timeout', 'provider_error', 'interrupted', 'preflight_error', 'protocol_changed', 'not_run', 'nonoriginal'}
IDENTITY = ('model', 'profile', 'task', 'role')
ROLES = frozenset(('assessment','development','repeat','prompt_comparison'))


def load_object(path, *, root=None, max_bytes=16 * 1024 * 1024, with_bytes=False):
    path = Path(path)
    if root is not None:
        if path.is_symlink() or not path.resolve().is_relative_to(Path(root).resolve()):
            raise ValueError('Evidence file must remain inside its study directory')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    def constant(value):
        raise ValueError('Non-finite JSON number: ' + value)
    try:
        with path.open('rb') as file:
            raw = file.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ValueError('Evidence file exceeds byte budget')
        result = json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
        if not isinstance(result, dict):
            raise ValueError('Evidence must be a JSON object')
        pending = [(result, 0)]
        while pending:
            value, depth = pending.pop()
            if type(value) is float and not math.isfinite(value):
                raise ValueError('Non-finite JSON number')
            if depth > 64:
                raise ValueError('Evidence exceeds nesting budget')
            if isinstance(value, dict):
                pending.extend((v, depth + 1) for v in value.values())
            elif isinstance(value, list):
                pending.extend((v, depth + 1) for v in value)
        return (result, raw) if with_bytes else result
    except (OSError, UnicodeError, RecursionError) as error:
        raise ValueError('Unreadable or excessively nested evidence') from error


def trial_key(trial):
    if not isinstance(trial, dict) or any(type(trial.get(k)) is not str for k in IDENTITY):
        raise ValueError('Trial identity is incomplete')
    return tuple(trial[k] for k in IDENTITY)


def summary(plan, entries, elapsed):
    trials = plan['trials']
    if not isinstance(trials, list) or not trials or not isinstance(entries, list) or len(entries) > len(trials):
        raise ValueError('Invalid sealed trial progress')
    keys = [trial_key(t) for t in trials]
    if len(set(keys)) != len(keys) or any(t['role'] not in ROLES for t in trials):
        raise ValueError('Duplicate or unsupported sealed trial identity')
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError('Invalid elapsed duration')
    for trial, entry in zip(trials, entries):
        if trial_key(trial) != trial_key(entry) or type(entry.get('outcome')) is not str or entry['outcome'] not in OUTCOMES:
            raise ValueError('Trial identity, order or outcome differs from sealed plan')
        if type(entry.get('calls', 0)) is not int or entry.get('calls', 0) < 0:
            raise ValueError('Invalid request count')
        exposure = entry.get('exposure', {})
        if not isinstance(exposure, dict) or ('first_local_exposure' in exposure and type(exposure['first_local_exposure']) is not bool):
            raise ValueError('Invalid exposure metadata')
        if exposure.get('first_local_exposure') and not isinstance(exposure.get('input_hash'), str):
            raise ValueError('Fresh exposure requires an input hash')
    selected = [e for e in entries if e['role'] == 'assessment']
    planned = [e for e in trials if e['role'] == 'assessment']
    assessed = sum(e['outcome'] in ASSESSED for e in selected)
    def metrics(wanted, recorded):
        n = len(wanted)
        count = sum(e['outcome'] in ASSESSED for e in recorded)
        passing = sum(e['outcome'] == 'original_pass' for e in recorded)
        return dict(planned=n, assessed=count, passed=passing,
                    interval=interval(passing, n) if n and count == n else interval(0, 0))
    assessment = metrics(planned, selected)
    assessment['unique_new_inputs'] = len({e['exposure']['input_hash'] for e in selected if e['outcome'] in ASSESSED and e.get('exposure', {}).get('first_local_exposure')})
    models = dict.fromkeys(t['model'] for t in trials)
    by_model = {m: metrics([t for t in planned if t['model'] == m], [e for e in selected if e['model'] == m]) for m in models}
    repeats, controls = [], []
    for e in entries:
        if e['role'] in ('repeat', 'prompt_comparison'):
            role = 'assessment' if e['role'] == 'repeat' else 'development'
            first = next((x for x in entries if x['model'] == e['model'] and x['task'] == e['task'] and x['role'] == role), {})
            if e['role'] == 'repeat':
                repeats.append(dict(model=e['model'], task=e['task'], both_passed=first.get('outcome') == e['outcome'] == 'original_pass', same_answer_hash=bool(e.get('answer_hash')) and e.get('answer_hash') == first.get('answer_hash')))
            else:
                controls.append(dict(model=e['model'], task=e['task'], scoped=first.get('outcome', 'not_run'), control=e['outcome'], same_schema_and_budget=True))
    counts = Counter(e['outcome'] for e in entries)
    assessment_complete = bool(planned) and assessed == len(planned)
    complete = assessment_complete and len(entries) == len(trials) and all(e['outcome'] in ASSESSED for e in entries)
    return dict(summary_version=2, source_hash=plan['source_hash'], plan_hash=digest(plan), entries=deepcopy(entries), assessment=assessment,
                by_model=by_model, repeats=repeats, prompt_comparisons=controls, counts=dict(counts), timeouts=counts['timeout'],
                actual_calls=sum(e.get('calls', 0) for e in entries), elapsed_seconds=round(elapsed, 2), repaired=0,
                complete=complete, assessment_complete=assessment_complete, qualified=False,
                progress=dict(planned=len(trials), recorded=len(entries), remaining=len(trials)-len(entries), unattempted=counts['not_run']+len(trials)-len(entries), finished=len(entries)==len(trials)),
                scope='Sealed plan denominators; assessment and campaign completion are separate. Exposed inputs, repeats and model groups are not independent fresh samples. No automatic qualification.')


def validate_result(result, plan):
    if not isinstance(result, dict) or result.get('source_hash') != plan.get('source_hash') or result.get('plan_hash') != digest(plan):
        raise ValueError('Result does not match the sealed plan/source')
    expected = summary(plan, result.get('entries'), result.get('elapsed_seconds', 0))
    for field in ('assessment', 'by_model', 'counts', 'timeouts', 'actual_calls', 'complete', 'repaired', 'qualified'):
        if digest(result.get(field)) != digest(expected[field]):
            raise ValueError('Contradictory study summary: ' + field)
    for field in ('progress', 'assessment_complete'):
        if field in result and digest(result[field]) != digest(expected[field]):
            raise ValueError('Contradictory study summary: ' + field)
    return expected


def validate_saved_study(study):
    """Check dashboard arithmetic without inventing a missing sealed plan."""
    a=study.get('assessment');entries=study.get('entries')
    if not isinstance(a,dict) or not isinstance(entries,list) or any(not isinstance(e,dict) for e in entries):
        raise ValueError('Invalid saved study structure')
    if any(type(a.get(k)) is not int or a[k]<0 for k in ('planned','assessed','passed','unique_new_inputs')):
        raise ValueError('Invalid saved assessment counts')
    if not 0<=a['passed']<=a['assessed']<=a['planned'] or a['unique_new_inputs']>a['planned']:
        raise ValueError('Contradictory saved assessment counts')
    keys=[trial_key(e) for e in entries]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate saved trial identities')
    for entry in entries:
        if entry['role'] not in ROLES:raise ValueError('Unsupported saved trial role')
        if type(entry.get('outcome')) is not str or entry['outcome'] not in OUTCOMES or type(entry.get('calls',0)) is not int or entry.get('calls',0)<0:
            raise ValueError('Invalid saved trial outcome/count')
    selected=[e for e in entries if e['role']=='assessment']
    if len(selected)>a['planned'] or a['assessed']!=sum(e['outcome'] in ASSESSED for e in selected) or a['passed']!=sum(e['outcome']=='original_pass' for e in selected):
        raise ValueError('Saved assessment disagrees with trial outcomes')
    fresh=set()
    for entry in selected:
        exposure=entry.get('exposure',{})
        if not isinstance(exposure,dict) or ('first_local_exposure' in exposure and type(exposure['first_local_exposure']) is not bool):
            raise ValueError('Invalid saved exposure metadata')
        if exposure.get('first_local_exposure') and (study.get('summary_version')!=2 or entry['outcome'] in ASSESSED):
            key=exposure.get('input_hash')
            if not isinstance(key,str):raise ValueError('Missing fresh input identity')
            fresh.add(key)
    if a['unique_new_inputs']!=len(fresh):raise ValueError('Freshness count disagrees with trial exposures')
    if 'timeouts' in study and (type(study['timeouts']) is not int or study['timeouts']!=sum(e['outcome']=='timeout' for e in entries)):
        raise ValueError('Timeout count disagrees with trials')
    if 'by_model' in study:
        groups=study['by_model']
        if not isinstance(groups,dict) or not {e['model'] for e in entries}<=set(groups):raise ValueError('Invalid model breakdown')
        for model,m in groups.items():
            rows=[e for e in selected if e['model']==model]
            if not isinstance(m,dict) or any(type(m.get(k)) is not int or m[k]<0 for k in ('planned','assessed','passed')):
                raise ValueError('Invalid model counts')
            if len(rows)>m['planned'] or m['assessed']!=sum(e['outcome'] in ASSESSED for e in rows) or m['passed']!=sum(e['outcome']=='original_pass' for e in rows):
                raise ValueError('Model counts disagree with trials')
        if sum(m['planned'] for m in groups.values())!=a['planned']:raise ValueError('Model denominators disagree with total')
    if digest(study.get('counts'))!=digest(dict(Counter(e['outcome'] for e in entries))) or type(study.get('actual_calls')) is not int or study['actual_calls']!=sum(e.get('calls',0) for e in entries):
        raise ValueError('Saved totals disagree with trial outcomes')
    if type(study.get('complete')) is not bool:
        raise ValueError('Invalid saved completion flag')
    if study['complete'] and (not a['planned'] or a['assessed']!=a['planned'] or any(e['outcome'] not in ASSESSED for e in entries)):
        raise ValueError('Incomplete study marked complete')
    progress=study.get('progress')
    if progress is not None:
        if not isinstance(progress,dict) or any(type(progress.get(k)) is not int or progress[k]<0 for k in ('planned','recorded','remaining','unattempted')):
            raise ValueError('Invalid saved progress')
        n=progress['planned'];recorded=progress['recorded']
        if recorded!=len(entries) or recorded>n or progress['remaining']!=n-recorded or progress['unattempted']!=progress['remaining']+sum(e['outcome']=='not_run' for e in entries) or type(progress.get('finished')) is not bool or progress['finished']!=(recorded==n):
            raise ValueError('Contradictory saved progress')
        if study['complete'] and progress['unattempted']:
            raise ValueError('Unattempted trials marked complete')
