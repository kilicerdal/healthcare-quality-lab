"""Oracle-backed fixtures verify plumbing, never count as live AI performance."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from healthcare_quality import ai_experiments as design
from healthcare_quality.ai_schema import digest
from healthcare_quality.lab_exposure import input_key
from healthcare_quality.ollama_provider import ProviderError
from tools import ai_experiments as runner
from tests.support.v86_model_fixtures import wire

pytestmark = [pytest.mark.unit, pytest.mark.regression]
MODEL = 'qwen2.5-coder:3b'


class Provider:
    settings = {'fixture': True}
    profile = 'offline-phase2-fixture'
    timeout = 240
    def __init__(self, cases, error=None, wrong=False):
        self.calls = []
        self.error, self.wrong = error, wrong
        self.fixtures = {c['plan']['case']['steps'][0]['data']['claim_id']: wire(c['plan']) for c in cases if c['answerability'] == 'answerable'}
    def status(self):
        return dict(models=[dict(name=MODEL, digest='offline-model')], endpoint='offline')
    def generate(self, model, prompt, schema):
        self.calls.append((prompt, deepcopy(schema)))
        if self.error:
            raise self.error
        payload = json.loads(prompt.split('\n', 1)[1].split('\nTASK RULES:', 1)[0])
        policies = payload['facts']['policies']
        if not policies or len({p['id'] for p in policies}) != len(policies):
            body = dict(decision='abstain', reason='missing_input' if not policies else 'contradictory_facts', prediction=None)
        else:
            current = payload['current_request']
            raw = deepcopy(self.fixtures[payload['input_history'][0]['data']['claim_id']])
            o = next(o for o in raw['observations'] if o['step_id'] == current['step_id'])
            prediction = dict(quotes=[q for q in raw['quotes'] if q['quote_id'] == o['quote_id']], observations=[o])
            keys = schema['oneOf'][0]['properties']['prediction']['properties']
            prediction = {k: v for k, v in prediction.items() if k in keys}
            if self.wrong and 'quotes' in prediction:
                prediction['quotes'][0]['values']['payout_cents'] += 1
            body = dict(decision='predict', reason='', prediction=prediction)
        return dict(text=json.dumps(body), latency_ms=1, settings=deepcopy(self.settings), input_tokens=1, output_tokens=1)


def plan_provider(arms=design.ARMS, budgets=('compact',), **kwargs):
    cases = design.development_cases() + design.family_bank(51517, 2) + design.abstention_cases()
    provider = Provider(cases, **kwargs)
    plan = runner.seal([MODEL], 51517, budgets, arms, provider=provider, campaign_seconds=600)
    return plan, provider


@pytest.mark.parametrize('arm', design.ARMS)
@pytest.mark.parametrize('case', design.development_cases() + design.family_bank(51517), ids=lambda c: c['id'])
def test_stages_compose_exact_model_fields_and_evaluate_only_after_freeze(arm, case):
    provider = Provider([case])
    previous = []
    for step in design.wire.inputs(case['plan'])['steps']:
        quotes = None
        for phase in (('joint',) if arm == 'joint' else ('pricing', 'lifecycle')):
            text, schema = design.request(case['plan'], step['step_id'], previous, arm, phase, quotes)
            response = provider.generate(MODEL, text, schema)
            body = design.decode(response['text'], schema)['prediction']
            if phase == 'pricing':
                quotes = body['quotes']
            else:
                payload = body if phase == 'joint' else dict(quotes=quotes, **body)
                previous.append(design.compose(case['plan'], step['step_id'], payload))
    assert runner.score(case, dict(observations=previous))['outcome'] == 'original_pass'


def test_no_answer_source_access_during_prompt_family_or_state_construction(monkeypatch):
    from healthcare_quality import benefit_reference, advanced_reference, benefits
    def fail(*args, **kwargs):
        raise AssertionError('Reference leakage')
    monkeypatch.setattr(benefit_reference, 'price', fail)
    monkeypatch.setattr(advanced_reference.Oracle, 'step', fail)
    monkeypatch.setattr(benefits, 'calculate', fail)
    for c in design.development_cases() + design.family_bank(12419):
        for arm in design.ARMS:
            design.request(c['plan'], 'S01', [], arm, 'joint' if arm == 'joint' else 'pricing')


def test_state_table_is_literal_separate_claim_history_without_account_arithmetic():
    c = design.family_bank(51517, 2)[1]
    answer = design.wire.parse(json.dumps(wire(c['plan'])))['observations']
    answer[0]['expect']['individual_oop'] = 123456
    table = design.state_table(c['plan'], 'S03', answer[:2])
    ids = [s['data']['claim_id'] for s in c['plan']['case']['steps'][:2]]
    assert table['claims'][ids[0]]['last_model_observation'] == answer[0]
    assert table['account_snapshots'][0]['model_reported_usage']['individual_oop'] == 123456
    assert len(table['claims']) == 2
    assert table['claims'][ids[1]]['identity']['member_id'] == 'M200'
    with pytest.raises(ValueError):
        design.state_table(c['plan'], 'S03', answer[:1])


def test_reserved_families_are_input_only_deterministic_and_disjoint():
    a = design.family_bank(51517)
    assert a == design.family_bank(51517) and a != design.family_bank(51518)
    dev = design.development_cases()
    assert not {r['family'] for r in a} & {r['family'] for r in dev}
    assert not {input_key(r['plan']['case']) for r in a} & {input_key(r['plan']['case']) for r in dev}
    assert all('expect' not in s for r in a for s in r['plan']['case']['steps'])


def test_full_fixture_run_freezes_before_scoring_and_preserves_repeats(tmp_path, monkeypatch):
    plan, provider = plan_provider()
    real_score = runner.score
    seen = []
    def checked_score(case, answer):
        files = list((tmp_path/'run').glob('T*.json'))
        frozen = [json.loads(p.read_text()) for p in files]
        current = next(r for r in frozen if r['outcome'] == 'frozen_unscored')
        assert current['answer'] == answer
        assert all(c['state'] == 'response_frozen' for c in current['calls'])
        seen.append(len(current['calls']))
        return real_score(case, answer)
    monkeypatch.setattr(runner, 'score', checked_score)
    result = runner.run(plan, tmp_path/'run', tmp_path/'journal.sqlite', provider)
    assert result['complete'] and result['recorded'] == result['planned'] == 21
    assert len(seen) == 15
    assert sum(g['correct_abstentions'] for g in result['groups']) == 6
    assert sum(g['assessment_passed'] for g in result['groups']) == 6
    assert sum(g['fresh_passed'] for g in result['groups']) == 2
    assert all(g['repeat_pairs'][0]['same_answer'] and g['repeat_pairs'][0]['both_correct'] for g in result['groups'])
    assert provider.settings == {'fixture': True} and provider.timeout == 240
    assert not json.loads((tmp_path/'run/development-corpus.json').read_text())['entries']
    with pytest.raises(FileExistsError):
        runner.run(plan, tmp_path/'run', tmp_path/'journal.sqlite', provider)


@pytest.mark.parametrize('error,outcome', [(ProviderError('request TimeoutError'), 'timeout'), (ProviderError('bad http', {'body':'literal'}), 'provider_error')])
def test_provider_uncertainty_stops_all_further_calls_and_keeps_planned_denominators(tmp_path, error, outcome):
    plan, provider = plan_provider(error=error)
    result = runner.run(plan, tmp_path/'run', tmp_path/'journal.sqlite', provider)
    assert len(provider.calls) == 1 and not result['complete'] and result['planned'] == 21
    first = json.loads((tmp_path/'run/T000.json').read_text())
    assert first['outcome'] == outcome and first['calls'][0]['state'] == 'provider_error'
    assert json.loads((tmp_path/'run/T020.json').read_text())['outcome'] == 'not_run'
    assert all(not g['assessment_complete'] for g in result['groups'])


def test_incorrect_values_are_preserved_not_repaired_and_corpus_is_dev_only(tmp_path):
    plan, provider = plan_provider(arms=('joint',), wrong=True)
    result = runner.run(plan, tmp_path/'run', tmp_path/'journal.sqlite', provider)
    assert result['complete'] and all(not g['original_passed'] for g in result['groups'])
    corpus = json.loads((tmp_path/'run/development-corpus.json').read_text())
    assert len(corpus['entries']) == 2 and all(r['trial']['role'] == 'development' for r in corpus['entries'])
    first = json.loads((tmp_path/'run/T000.json').read_text())
    original = json.loads(first['calls'][0]['response']['text'])['prediction']['quotes'][0]['values']['payout_cents']
    assert first['answer']['observations'][0]['expect']['payout_cents'] == original


def test_invalid_output_is_retained_and_does_not_abort_other_trials(tmp_path):
    plan, provider = plan_provider(arms=('joint',))
    provider.generate = lambda *a: dict(text='[]', latency_ms=1)
    result = runner.run(plan, tmp_path/'run', tmp_path/'journal.sqlite', provider)
    assert result['complete'] and result['recorded'] == 7
    assert all(json.loads(p.read_text())['outcome'] == 'invalid_output' for p in (tmp_path/'run').glob('T*.json'))


def test_changed_plan_or_model_refused_before_inference(tmp_path):
    plan, provider = plan_provider()
    changed = deepcopy(plan); changed['trials'].reverse()
    with pytest.raises(ValueError):
        runner.run(changed, tmp_path/'bad-plan', tmp_path/'journal.sqlite', provider)
    provider.settings = {'changed': True}
    with pytest.raises(ValueError):
        runner.run(plan, tmp_path/'bad-model', tmp_path/'journal.sqlite', provider)
    assert not provider.calls and not (tmp_path/'bad-plan').exists()


def test_controlled_prompt_difference_is_only_declared_table():
    c = design.development_cases()[0]
    plain, schema = design.request(c['plan'], 'S01', [], 'staged', 'pricing')
    table, schema2 = design.request(c['plan'], 'S01', [], 'staged_state', 'pricing')
    start = table.index('\nOWN MODEL STATE TABLE')
    end = table.index('\nSTAGE OVERRIDE', start)
    assert table[:start] + table[end:] == plain and schema == schema2


def test_invalid_stage_and_changed_step_are_rejected():
    c = design.development_cases()[0]
    with pytest.raises(ValueError): design.request(c['plan'], 'S01', [], 'joint', 'pricing')
    with pytest.raises(ValueError): design.request(c['plan'], 'S01', [], 'staged', 'lifecycle', [])
    raw = wire(c['plan']); raw['observations'][0]['step_id'] = 'S02'
    with pytest.raises(ValueError): design.compose(c['plan'], 'S01', raw)


@pytest.mark.parametrize('bad', [0, 13, True, 1.5])
def test_bad_family_counts_rejected(bad):
    with pytest.raises(ValueError): design.family_bank(1, bad)


def test_metrics_refuse_trial_relabel_and_duplicate_records():
    plan, _ = plan_provider()
    r = dict(trial=deepcopy(plan['trials'][0]), outcome='not_run', calls=[])
    with pytest.raises(ValueError): design.metrics(plan, [r, r])
    r['trial']['role'] = 'assessment'
    with pytest.raises(ValueError): design.metrics(plan, [r])


def test_empty_results_never_claim_completion_or_assessment():
    plan, _ = plan_provider()
    r = design.metrics(plan, [])
    assert not r['complete'] and r['planned'] == 21
    assert all(not g['assessment_complete'] for g in r['groups'])


def test_changed_budget_does_not_pool_measurements():
    plan, _ = plan_provider(budgets=('compact','roomy'))
    result = design.metrics(plan, [])
    assert len(result['groups']) == 6 and {g['budget'] for g in result['groups']} == {'compact','roomy'}


def test_saved_receipts_reject_modified_raw_answer_and_modified_summary(tmp_path):
    plan, provider = plan_provider(arms=('joint',))
    root = tmp_path/'run'
    runner.run(plan, root, tmp_path/'journal.sqlite', provider)
    receipt = runner.read_run(root)
    assert receipt['results']['complete']
    raw = (root/'T000.json').read_bytes()
    r = json.loads(raw); r['outcome'] = 'incorrect_values'
    (root/'T000.json').write_text(json.dumps(r))
    with pytest.raises(ValueError, match='digest'): runner.read_run(root)
    (root/'T000.json').write_bytes(raw)
    summary = json.loads((root/'results.json').read_text())
    summary['groups'][0]['assessment_passed'] = 999
    (root/'results.json').write_text(json.dumps(summary))
    with pytest.raises(ValueError, match='contradicts'): runner.read_run(root)


def test_keyboard_interrupt_preserves_intent_and_never_scores_or_resumes(tmp_path, monkeypatch):
    plan, provider = plan_provider()
    def interrupt(*a): raise KeyboardInterrupt()
    def fail(*a): raise AssertionError('Scored interrupted request')
    provider.generate = interrupt
    monkeypatch.setattr(runner, 'score', fail)
    with pytest.raises(KeyboardInterrupt): runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)
    r = json.loads((tmp_path/'run/T000.json').read_text())
    assert r['outcome'] == 'interrupted' and r['calls'][0]['state'] == 'request_running'
    assert provider.settings == {'fixture': True} and provider.timeout == 240
    with pytest.raises(FileExistsError): runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)


def test_insufficient_admission_window_makes_zero_calls_and_keeps_trials(tmp_path):
    plan, provider = plan_provider()
    plan['campaign_seconds'] = 30
    r = runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)
    assert not provider.calls and not r['complete'] and r['recorded'] == r['planned']
    assert all(not g['assessment_complete'] for g in r['groups'])


def test_late_response_is_frozen_but_not_scored_and_stops_campaign(tmp_path, monkeypatch):
    plan, provider = plan_provider()
    now = [0]
    original = provider.generate
    def late(*args):
        r = original(*args); now[0] += 46; return r
    provider.generate = late
    def fail(*args): raise AssertionError('Late response scored')
    monkeypatch.setattr(runner, 'score', fail)
    r = runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider, clock=lambda: now[0])
    assert not r['complete'] and len(provider.calls) == 1
    record = json.loads((tmp_path/'run/T000.json').read_text())
    assert record['outcome'] == 'timeout' and record['calls'][0]['state'] == 'response_frozen'


def test_same_wrong_answer_is_repeatable_but_not_correct(tmp_path):
    plan, provider = plan_provider(arms=('joint',), wrong=True)
    r = runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)
    pair = r['groups'][0]['repeat_pairs'][0]
    assert pair['same_answer'] and pair['same_outcome'] and not pair['both_correct']
    assert len(r['groups'][0]['task_profiles']) == 7


def test_comparisons_match_same_cases_and_never_mix_models_or_budgets(tmp_path):
    plan, provider = plan_provider()
    r = runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)
    assert len(r['comparisons']) == 2
    for comparison in r['comparisons']:
        assert comparison['model'] == MODEL and comparison['budget'] == 'compact'
        assert comparison['matched'] == comparison['left_correct'] == comparison['right_correct'] == 4
        assert {p['role'] for p in comparison['pairs']} == {'development', 'assessment'}


def test_abstaining_on_answerable_inputs_is_never_a_pass(tmp_path):
    plan, provider = plan_provider(arms=('joint',))
    provider.generate = lambda *a: dict(text=json.dumps(dict(decision='abstain', reason='calculation_uncertainty', prediction=None)))
    r = runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)
    assert r['groups'][0]['false_abstentions'] == 4
    assert r['groups'][0]['correct_abstentions'] == 0 and r['groups'][0]['original_passed'] == 0


def test_model_drift_after_first_trial_stops_without_new_requests(tmp_path):
    plan, provider = plan_provider(arms=('joint',))
    original = provider.generate
    def change(*args):
        response = original(*args)
        provider.status = lambda: dict(models=[dict(name=MODEL, digest='changed')], endpoint='offline')
        return response
    provider.generate = change
    r = runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)
    assert len(provider.calls) == 1 and not r['complete']
    assert json.loads((tmp_path/'run/T001.json').read_text())['reason'] == 'Model/provider drift'


@pytest.mark.parametrize('arm', design.ARMS)
@pytest.mark.parametrize('abstain', [False, True], ids=['prediction', 'abstention'])
def test_drift_in_frozen_response_invalidates_current_trial_before_more_calls(tmp_path, arm, abstain):
    plan, provider = plan_provider(arms=(arm,))
    original = provider.generate
    literal = []
    def change(*args):
        response = original(*args)
        if abstain:
            response['text'] = json.dumps(dict(decision='abstain', reason='calculation_uncertainty', prediction=None))
        literal.append(deepcopy(response))
        provider.status = lambda: dict(models=[dict(name=MODEL, digest='replaced-during-request')], endpoint='offline')
        return response
    provider.generate = change
    result = runner.run(plan, tmp_path/'run', tmp_path/'j.sqlite', provider)
    first = json.loads((tmp_path/'run/T000.json').read_text())
    assert first['outcome'] == 'protocol_changed'
    assert len(provider.calls) == 1
    assert first['calls'][0]['state'] == 'response_frozen'
    assert first['calls'][0]['response'] == literal[0]
    assert first['answer'] is None and 'assessment' not in first
    assert not result['complete']
    assert all(g['original_passed'] == g['assessment_passed'] == g['correct_abstentions'] == 0 for g in result['groups'])
    assert all(json.loads(p.read_text())['outcome'] == 'not_run' for p in (tmp_path/'run').glob('T*.json') if p.name != 'T000.json')
