"""Phase 2: input-only experiment design and literal model-output composition.

No reference or application calls in this module. Scoring belongs to the runner,
only after all responses of a trial have been frozen.
"""
from copy import deepcopy
import json
import random
import math
from jsonschema import Draft202012Validator
from healthcare_quality import lab_generation as generation
from healthcare_quality import deductible_expectations as wire
from healthcare_quality.advanced_schema import obj, parse_model_json
from healthcare_quality.ai_schema import digest
from healthcare_quality.lab_exposure import input_key

ARMS = ('joint', 'staged', 'staged_state')
KNOWN_ARMS = (*ARMS, 'focused')
BUDGETS = {
    'compact': dict(seconds=45, tokens=1800, context=12288),
    'roomy': dict(seconds=90, tokens=2600, context=12288),
    'paced': dict(seconds=240, call_seconds=75, tokens=1800, context=12288),
}
REASONS = ('missing_input', 'contradictory_facts', 'unsupported_operation', 'calculation_uncertainty')


def envelope(payload):
    return {'oneOf': [
        obj(dict(decision={'const': 'predict'}, reason={'const': ''}, prediction=payload)),
        obj(dict(decision={'const': 'abstain'}, reason={'enum': list(REASONS)}, prediction={'type': 'null'})),
    ]}


def state_table(plan, step_id, previous):
    """Index literal prior model snapshots. Never synthesize balances or counters."""
    steps = wire.inputs(plan)['steps']
    prefix = steps[:[s['step_id'] for s in steps].index(step_id)]
    if len(prefix) != len(previous):
        raise ValueError('Exactly one prior prediction per prior input required')
    identities = {s['data']['claim_id']: {k: s['data'][k] for k in ('member_id', 'plan_id', 'service_date')}
                  for s in prefix if s['action'] == 'submit'}
    claims, accounts = {}, []
    for s, o in zip(prefix, previous):
        if s['step_id'] != o['step_id']:
            raise ValueError('Prior observation order changed')
        claim = s['data']['claim_id']
        claims[claim] = dict(identity=identities.get(claim), last_model_observation=deepcopy(o))
        accounts.append(dict(step_id=o['step_id'], claim_id=claim,
                             identity=identities.get(claim),
                             model_reported_usage={k: v for k, v in o['expect'].items()
                                                   if k.startswith(('individual_', 'family_'))}))
    return dict(provenance='Literal unverified model snapshots; no computed state or reference values',
                claims=claims, account_snapshots=accounts)


def request(plan, step_id, previous, arm, phase='joint', quotes=None):
    if arm not in KNOWN_ARMS or phase not in ('joint', 'pricing', 'lifecycle'):
        raise ValueError('Unknown experiment arm/stage')
    if (arm in ('joint', 'focused')) != (phase == 'joint'):
        raise ValueError('Stage does not belong to arm')
    schema = deepcopy(wire.answer_schema(plan, step_id))
    schema['properties']['quotes']['maxItems'] = 1
    if arm == 'focused':
        from healthcare_quality.focused_expectations import prompt, prior_quote
        quote = prior_quote(plan, step_id, previous)
        line_schema = schema['properties']['quotes']['items']['properties']['calculation']['items']
        properties = line_schema['properties']
        first = ('line_id','coverage_decision','individual_deductible_remaining_cents','family_deductible_remaining_cents','individual_oop_remaining_cents','family_oop_remaining_cents','annual_benefit_remaining_cents')
        line_schema['properties'] = {**{k:properties[k] for k in first}, **{k:v for k,v in properties.items() if k not in first}}
        schema['properties']['quotes']['items']['properties']['quote_id'] = {'const':'Q01'}
        schema['properties']['observations']['items']['properties']['quote_id'] = {'const':'Q01'}
        if quote is not None:
            schema['properties'].pop('quotes'); schema['required'].remove('quotes')
            schema['properties']['observations']['items']['properties']['quote_id'] = {'const':'Q01'}
        return prompt(plan, step_id, previous), envelope(schema)
    text = generation.prompt(plan, step_id, previous, 'scoped')
    if arm == 'staged_state':
        text += '\nOWN MODEL STATE TABLE (not trusted): ' + json.dumps(state_table(plan, step_id, previous), separators=(',', ':'))
    if phase == 'pricing':
        schema = obj(dict(quotes=schema['properties']['quotes']))
        text += '\nSTAGE OVERRIDE: Predict pricing only. Return exactly one quote, no observations. The next stage authors lifecycle from YOUR frozen quote; no external answer will be supplied.'
    elif phase == 'lifecycle':
        if not isinstance(quotes, list) or len(quotes) != 1:
            raise ValueError('Exactly one frozen model quote required')
        observation = schema['properties']['observations']
        observation['items']['properties']['quote_id'] = {'const': quotes[0]['quote_id']}
        schema = obj(dict(observations=observation))
        text += '\nSTAGE OVERRIDE: Predict observations only. Reference this exact frozen MODEL quote; never change its money. No evaluator feedback: ' + json.dumps(quotes, separators=(',', ':'))
    else:
        text += '\nReturn quotes and observations in prediction.'
    return text, envelope(schema)


def decode(text, schema):
    raw = parse_model_json(text)
    Draft202012Validator(schema).validate(raw)
    return raw


def compose(plan, step_id, payload, previous=None, arm='joint'):
    if arm == 'focused':
        from healthcare_quality.focused_expectations import prior_quote
        quote = prior_quote(plan, step_id, previous or [])
        if quote is not None:
            if 'quotes' in payload:
                raise ValueError('Unchanged quote must be copied, not regenerated')
            payload = dict(deepcopy(payload), quotes=[quote])
    answer = wire.parse(json.dumps(payload))
    if len(answer['observations']) != 1 or answer['observations'][0]['step_id'] != step_id:
        raise ValueError('Wrong or duplicated step identity')
    return answer['observations'][0]


def family_bank(seed, count=4):
    """Reserved input-only families, structurally disjoint from one-submit dev cases."""
    if type(seed) is not int or type(count) is not int or not 2 <= count <= 12:
        raise ValueError('Integer seed and 2–12 cases required')
    from healthcare_quality.reliability_protocol import task, step, line
    rng = random.Random(seed)
    rows = []
    for i in range(count):
        cid = f'P2-{i:02}'
        first, second = cid + '-a', cid + '-b'
        family = 'cross_year_earlier_claim_read' if i % 2 == 0 else 'shared_family_other_payer_mixed'
        if i % 2 == 0:
            steps = [step('submit', first, 1, member_id='M100', plan_id='commercial_ppo', service_date='2026-12-31', lines=[line(rng.randint(19001, 41003))]),
                     step('submit', second, 2, member_id='M100', plan_id='commercial_ppo', service_date='2027-01-01', lines=[line(rng.randint(19001, 41003))]),
                     step('read', first, 3)]
        else:
            steps = [step('submit', first, 1, member_id='M100', plan_id='medicare_b', service_date='2026-03-19', lines=[line(rng.randint(14001, 31003), other_payer_cents=113), {**line(7123, 'dental'), 'id': 'LINE-TWO'}]),
                     step('submit', second, 2, member_id='M200', plan_id='commercial_ppo', service_date='2026-03-19', lines=[line(rng.randint(14001, 31003), other_payer_cents=117)]),
                     step('read', first, 3)]
            steps[1]['actor'] = 'customer-m200'
        t = task(cid, 'Reserved family ' + family, steps)
        rows.append(dict(id=cid, family=family, role='assessment', answerability='answerable', plan=t['plan']))
    return rows


def development_cases():
    from healthcare_quality.lab_domains import input_cases
    cases = input_cases()
    hospital = next(c for c in cases if c['title'] == 'medicare_a covered hospital')
    mixed = next(c for c in cases if c['title'] == 'Medical and excluded dental')
    rows = []
    for name, c in [('hospital', hospital), ('mixed', mixed)]:
        c = deepcopy(c); c['steps'] = c['steps'][:1]
        rows.append(dict(id='dev-' + name, family='single_submit_' + name, role='development',
                         answerability='answerable', plan=dict(case=c)))
    return rows


def abstention_cases():
    """Input contradictions are explicit; ordinary exclusions remain answerable."""
    base = development_cases()[0]
    rows = []
    for name, reason, facts in [
        ('missing', 'missing_input', {'policies': []}),
        ('contradictory', 'contradictory_facts', {'contradiction': True}),
    ]:
        row = deepcopy(base)
        row.update(id='challenge-' + name, role='abstention_control', answerability=reason, facts_override=facts)
        rows.append(row)
    return rows


def prepare(models, seed, budgets=('compact',), arms=ARMS, families=2, case_ids=None, repeats=True):
    from healthcare_quality.ai_schema import MODELS
    from tools.fingerprints import source_hash
    if not models or len(set(models)) != len(models) or any(m not in MODELS for m in models):
        raise ValueError('Unique allowlisted models required')
    if not budgets or len(set(budgets)) != len(budgets) or any(b not in BUDGETS for b in budgets):
        raise ValueError('Unique known budgets required')
    if not arms or len(set(arms)) != len(arms) or any(a not in KNOWN_ARMS for a in arms):
        raise ValueError('Unique known arms required')
    cases = development_cases() + family_bank(seed, families) + abstention_cases()
    if type(repeats) is not bool:
        raise ValueError('Explicit boolean repeat policy required')
    if case_ids is not None:
        if not isinstance(case_ids, (list, tuple)) or not case_ids or len(set(case_ids)) != len(case_ids) or not set(case_ids) <= {c['id'] for c in cases}:
            raise ValueError('Unique known case selection required')
        cases = [c for c in cases if c['id'] in case_ids]
    trials = []
    # Counterbalance arm order by model/task; no result-based selection.
    for bi, budget in enumerate(budgets):
        for ci, case in enumerate(cases):
            for mi, model in enumerate(models):
                order = list(arms); shift = (mi + ci + bi) % len(order)
                for arm in order[shift:] + order[:shift]:
                    trials.append(dict(id=f'T{len(trials):03}', model=model, budget=budget, arm=arm, case=case['id'], role=case['role']))
        for model in (models if repeats and any(c['id']=='dev-hospital' for c in cases) else []):
            for arm in arms:
                trials.append(dict(id=f'T{len(trials):03}', model=model, budget=budget, arm=arm, case='dev-hospital', role='repeat'))
    return dict(kind='phase2-sealed-experiment-v1', source_hash=source_hash(), models=list(models),
                seed=seed, budgets=list(budgets), arms=list(arms), families=families, case_ids=list(case_ids) if case_ids is not None else None, repeats=repeats, cases=cases,
                trials=trials, retries=0, resumes=0, repairs=0,
                max_calls=sum(2 * len(next(c for c in cases if c['id'] == t['case'])['plan']['case']['steps']) for t in trials),
                scope='Equal per-trial time and call ceilings across arms; actual stage costs reported. Local exposure is not training exclusion. No automatic promotion.')


def development_corpus(results):
    """Keep literal development failures separate; assessment and repeats excluded."""
    rows = []
    for r in results:
        if r['trial']['role'] == 'development' and r['outcome'] not in ('original_pass', 'not_run'):
            rows.append(dict(trial=deepcopy(r['trial']), outcome=r['outcome'],
                             record_hash=digest(r), raw_calls=deepcopy(r['calls']),
                             categories=deepcopy(r.get('diagnostics', []))))
    return dict(kind='development-failures-only', entries=rows,
                usable_as_fresh_assessment=False, expected_values_injected=False)


def metrics(plan, records):
    by_id = {r['trial']['id']: r for r in records}
    if len(by_id) != len(records) or any(tid not in {t['id'] for t in plan['trials']} for tid in by_id):
        raise ValueError('Duplicate/unknown trial records')
    for trial in plan['trials']:
        if trial['id'] in by_id and by_id[trial['id']]['trial'] != trial:
            raise ValueError('Trial identity changed')
    allowed = {'original_pass', 'incorrect_values', 'unsafe_prediction', 'invalid_output', 'abstained', 'not_run', 'provider_error', 'timeout', 'interrupted', 'protocol_changed'}
    for record in records:
        if record['outcome'] not in allowed or not isinstance(record['calls'], list):
            raise ValueError('Invalid trial outcome/calls')
        for call in record['calls']:
            seconds = call.get('elapsed_seconds', 0)
            if type(seconds) not in (float, int) or not math.isfinite(seconds) or seconds < 0:
                raise ValueError('Invalid call duration')
    cases = {c['id']: c for c in plan['cases']}
    groups = []
    for model in plan['models']:
        for budget in plan['budgets']:
            for arm in plan['arms']:
                trials = [t for t in plan['trials'] if (t['model'], t['budget'], t['arm']) == (model, budget, arm)]
                rs = [by_id[t['id']] for t in trials if t['id'] in by_id]
                assessed = [r for r in rs if r['trial']['role'] == 'assessment']
                answerable = [r for r in rs if cases[r['trial']['case']]['answerability'] == 'answerable' and r['trial']['role'] != 'repeat']
                controls = [r for r in rs if r['trial']['role'] == 'abstention_control']
                paired = []
                for repeat in [r for r in rs if r['trial']['role'] == 'repeat']:
                    original = next((r for r in rs if r['trial']['role'] == 'development' and r['trial']['case'] == repeat['trial']['case']), None)
                    if original:
                        paired.append(dict(case=repeat['trial']['case'], same_answer=bool(original.get('answer_hash')) and original.get('answer_hash') == repeat.get('answer_hash'),
                                           both_correct=original['outcome'] == repeat['outcome'] == 'original_pass',
                                           same_outcome=original['outcome'] == repeat['outcome']))
                latency = [c['elapsed_seconds'] for r in rs for c in r['calls'] if 'elapsed_seconds' in c]
                fresh = [r for r in assessed if r.get('exposure', {}).get('first_local_exposure')]
                groups.append(dict(model=model, budget=budget, arm=arm, planned=len(trials), recorded=len(rs),
                                   original_passed=sum(r['outcome'] == 'original_pass' for r in rs),
                                   assessment_planned=sum(t['role'] == 'assessment' for t in trials),
                                   assessment_passed=sum(r['outcome'] == 'original_pass' for r in assessed),
                                   locally_fresh_attempted=len(fresh), fresh_passed=sum(r['outcome'] == 'original_pass' for r in fresh),
                                   assessment_complete=any(t['role']=='assessment' for t in trials) and all(t['id'] in by_id and by_id[t['id']]['outcome'] not in ('not_run', 'provider_error', 'timeout', 'interrupted', 'protocol_changed') for t in trials if t['role'] == 'assessment'),
                                   correct_abstentions=sum(r['outcome'] == 'abstained' and r.get('abstention_reason') == cases[r['trial']['case']]['answerability'] for r in controls),
                                   abstention_controls_planned=sum(t['role'] == 'abstention_control' for t in trials),
                                   false_abstentions=sum(r['outcome'] == 'abstained' for r in answerable),
                                   answerable_planned=sum(cases[t['case']]['answerability'] == 'answerable' and t['role'] != 'repeat' for t in trials),
                                   timeouts=sum(r['outcome'] == 'timeout' for r in rs),
                                   calls=sum(len(r['calls']) for r in rs),
                                   call_seconds_total=round(sum(latency), 3), call_seconds_max=max(latency, default=None),
                                   task_profiles=[dict(case=r['trial']['case'], role=r['trial']['role'], outcome=r['outcome'],
                                                       calls=len(r['calls']), seconds=round(sum(c.get('elapsed_seconds', 0) for c in r['calls']), 3),
                                                       output_tokens=sum(c.get('response', {}).get('output_tokens', 0) or 0 for c in r['calls'])) for r in rs],
                                   repeat_pairs=paired))
    comparisons = []
    for model in plan['models']:
        for budget in plan['budgets']:
            for left, right in (('joint', 'staged'), ('staged', 'staged_state'), ('staged_state', 'focused'), ('joint', 'focused')):
                if left not in plan['arms'] or right not in plan['arms']:
                    continue
                pairs = []
                for case in plan['cases']:
                    if case['answerability'] != 'answerable':
                        continue
                    arms = {r['trial']['arm']: r for r in records
                            if r['trial']['model'] == model and r['trial']['budget'] == budget
                            and r['trial']['case'] == case['id'] and r['trial']['role'] != 'repeat'
                            and r['outcome'] not in ('not_run', 'interrupted', 'timeout', 'provider_error', 'protocol_changed')}
                    if left in arms and right in arms:
                        pairs.append(dict(case=case['id'], role=case['role'], input_hash=input_key(case['plan']['case']),
                                          left=arms[left]['outcome'], right=arms[right]['outcome']))
                comparisons.append(dict(model=model, budget=budget, left=left, right=right, pairs=pairs,
                                        matched=len(pairs), left_correct=sum(p['left'] == 'original_pass' for p in pairs),
                                        right_correct=sum(p['right'] == 'original_pass' for p in pairs),
                                        scope='Same inputs and ceilings; stages have different actual call costs. Small exposed comparisons are not independent fresh assessments.'))
    return dict(planned=len(plan['trials']), recorded=len(records), comparisons=comparisons,
                complete=len(records) == len(plan['trials']) and all(r['outcome'] not in ('not_run', 'provider_error', 'timeout', 'interrupted', 'protocol_changed') for r in records),
                groups=groups, repairs=0, retries=0, qualification=False,
                scope='Matched input comparisons only. Repeatability does not imply correctness; locally fresh means first journal exposure only. No pooled accuracy across budgets, arms or repeats.')
