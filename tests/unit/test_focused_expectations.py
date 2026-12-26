"""Reference-authored fixtures exercise software only; never model accuracy credit."""
from copy import deepcopy
import json
import pytest
from jsonschema import ValidationError
from healthcare_quality import ai_experiments as design
from healthcare_quality.focused_expectations import MARKER, prompt, prior_quote, shape_guide
from healthcare_quality.ollama_provider import FocusedExpectationProvider, CompactExpectationProvider
from tools import ai_experiments as runner
from tests.unit.test_ai_experiments import Provider, MODEL
from tests.support.v86_model_fixtures import wire

pytestmark=[pytest.mark.unit,pytest.mark.regression]


class FocusedFixture(Provider):
    def generate(self,model,text,schema):
        original=text
        if text.startswith(MARKER):
            body=json.loads(text.split('IMMUTABLE FACTS:\n',1)[1].split('\nRULES:',1)[0])
            if not body['facts']['policies'] or len({p['id'] for p in body['facts']['policies']}) != len(body['facts']['policies']):
                self.calls.append((original,deepcopy(schema)))
                return dict(text=json.dumps(dict(decision='abstain',reason='missing_input' if not body['facts']['policies'] else 'contradictory_facts',prediction=None)))
            raw=deepcopy(self.fixtures[body['input_history'][0]['data']['claim_id']])
            current=body['current_request']['step_id']
            o=next(o for o in raw['observations'] if o['step_id']==current)
            keys=schema['oneOf'][0]['properties']['prediction']['properties']
            prediction={'observations':[o]}
            if 'quotes' in keys:
                prediction['quotes']=[q for q in raw['quotes'] if q['quote_id']==o['quote_id']]
                prediction['quotes'][0]['quote_id']='Q01'
            o['quote_id']='Q01'
            self.calls.append((original,deepcopy(schema)))
            return dict(text=json.dumps(dict(decision='predict',reason='',prediction=prediction)),latency_ms=1)
        return super().generate(model,text,schema)


@pytest.mark.parametrize('case',design.development_cases()+design.family_bank(591071,2),ids=lambda c:c['id'])
def test_focused_exact_composition_and_reference_gate(case):
    provider=FocusedFixture([case]);previous=[]
    for step in design.wire.inputs(case['plan'])['steps']:
        text,schema=design.request(case['plan'],step['step_id'],previous,'focused')
        body=design.decode(provider.generate(MODEL,text,schema)['text'],schema)
        previous.append(design.compose(case['plan'],step['step_id'],body['prediction'],previous,'focused'))
    assert runner.score(case,dict(observations=previous))['outcome']=='original_pass'


def test_no_calculator_or_sut_calls_in_focus_prompt_or_shape(monkeypatch):
    from healthcare_quality import benefits,benefit_reference,advanced_reference
    def fail(*a,**k):raise AssertionError('Answer leakage')
    monkeypatch.setattr(benefits,'calculate',fail);monkeypatch.setattr(benefit_reference,'price',fail);monkeypatch.setattr(advanced_reference.Oracle,'step',fail)
    for c in design.development_cases()+design.family_bank(591071,2):
        text,schema=design.request(c['plan'],'S01',[],'focused')
        assert text.startswith(MARKER)
        guide=shape_guide(schema)
        assert guide[0]['prediction']['quotes'][0]['values']['payout_cents']=='<integer>'


def test_guide_reduces_text_but_keeps_full_local_validation():
    case=design.development_cases()[0]
    text,schema=design.request(case['plan'],'S01',[],'focused')
    provider=FocusedExpectationProvider()
    assert len(provider.format_instruction(text,schema)) < len(CompactExpectationProvider().format_instruction(text,schema))
    raw=dict(decision='predict',reason='',prediction=wire(case['plan']))
    raw['prediction']['quotes'][0]['values']['payout_cents']='40002'
    with pytest.raises(ValidationError):design.decode(json.dumps(raw),schema)
    assert provider.format_instruction('legacy prompt',schema)==CompactExpectationProvider().format_instruction('legacy prompt',schema)


def test_lifecycle_snapshot_reuse_copies_wrong_model_money_without_repair():
    from healthcare_quality.reliability_protocol import step
    c=deepcopy(design.development_cases()[0]['plan']);claim=c['case']['steps'][0]['data']['claim_id'];c['case']['steps'].append(step('pay',claim,2,expected_revision=1))
    previous=design.wire.parse(json.dumps(wire(c)))['observations'][:1]
    previous[0]['expect']['payout_cents']=17
    text,schema=design.request(c,'S02',previous,'focused')
    assert 'quotes' not in schema['oneOf'][0]['properties']['prediction']['properties']
    quote=prior_quote(c,'S02',previous)
    assert quote['values']['payout_cents']==17 and '17' in text
    raw=wire(c);o=deepcopy(raw['observations'][1]);o['quote_id']='Q01'
    out=design.compose(c,'S02',dict(observations=[o]),previous,'focused')
    assert out['expect']['payout_cents']==17
    assert not runner.score(dict(plan=c,answerability='answerable'),dict(observations=previous+[out]))['outcome']=='original_pass'
    with pytest.raises(ValueError):design.compose(c,'S02',dict(quotes=[quote],observations=[o]),previous,'focused')


def test_read_of_older_claim_after_other_claim_does_not_reuse_stale_account_quote():
    case=design.family_bank(591071,2)[1]['plan']
    previous=design.wire.parse(json.dumps(wire(case)))['observations'][:2]
    assert prior_quote(case,'S03',previous) is None
    with pytest.raises(ValueError):prior_quote(case,'S03',previous[:1])


def test_sealed_focused_selection_has_no_hidden_repeats_and_scores_after_freeze(tmp_path,monkeypatch):
    cases=design.development_cases();provider=FocusedFixture(cases)
    plan=runner.seal([MODEL],591071,arms=('joint','focused'),provider=provider,case_ids=['dev-hospital','dev-mixed'],repeats=False)
    assert len(plan['trials'])==4
    real=runner.score;count=[]
    def checked(case,answer):
        active=[json.loads(p.read_text()) for p in (tmp_path/'run').glob('T*.json')]
        assert sum(r['outcome']=='frozen_unscored' for r in active)==1
        count.append(1);return real(case,answer)
    monkeypatch.setattr(runner,'score',checked)
    result=runner.run(plan,tmp_path/'run',tmp_path/'j.sqlite',provider)
    assert result['complete'] and len(count)==4
    assert all(not g['assessment_complete'] for g in result['groups'])
    assert result['comparisons'][0]['matched']==2
    assert runner.read_run(tmp_path/'run')['results']==result


@pytest.mark.parametrize('selection',[[],['unknown'],['dev-hospital','dev-hospital']])
def test_unknown_or_duplicate_selections_refused(selection):
    with pytest.raises(ValueError):design.prepare([MODEL],1,arms=('focused',),case_ids=selection)


def test_full_focused_plan_keeps_abstention_controls_and_repeats(tmp_path):
    cases=design.development_cases()+design.family_bank(591071,2)+design.abstention_cases()
    provider=FocusedFixture(cases)
    plan=runner.seal([MODEL],591071,arms=('focused',),provider=provider)
    result=runner.run(plan,tmp_path/'run',tmp_path/'j.sqlite',provider)
    assert result['complete'] and result['planned']==7
    group=result['groups'][0]
    assert group['correct_abstentions']==2 and group['assessment_passed']==2
    assert group['repeat_pairs'][0]['both_correct']


@pytest.mark.parametrize('model',['qwen2.5-coder:3b','qwen3.5:27b'])
def test_focused_provider_keeps_native_small_model_schema_and_shortens_only_unconstrained_contract(monkeypatch,model):
    import io
    c=design.development_cases()[0]
    text,schema=design.request(c['plan'],'S01',[],'focused')
    def respond(request,timeout):
        body=json.loads(request.data)
        assert body['options']['num_predict']==2600 and timeout==240
        if model=='qwen3.5:27b':
            assert 'format' not in body and body['think'] is False
            assert 'OUTPUT SHAPE GUIDE' in body['prompt']
        else:
            assert body['format']==schema and body['prompt']==text
        return io.BytesIO(json.dumps(dict(done=True,response='{}',thinking='private')).encode())
    monkeypatch.setattr('urllib.request.urlopen',respond)
    result=FocusedExpectationProvider().generate(model,text,schema)
    assert 'thinking' not in result['raw_envelope']


def test_paced_cases_have_separate_finite_request_deadlines(tmp_path):
    cases=design.development_cases();provider=FocusedFixture(cases)
    original=provider.generate;timeouts=[]
    def capture(*args):
        timeouts.append(provider.timeout);return original(*args)
    provider.generate=capture
    plan=runner.seal([MODEL],591071,budgets=('paced',),arms=('focused',),case_ids=['dev-hospital'],repeats=False,provider=provider)
    result=runner.run(plan,tmp_path/'run',tmp_path/'j.sqlite',provider)
    record=json.loads((tmp_path/'run/T000.json').read_text())
    assert result['complete'] and timeouts==[75]
    assert record['calls'][0]['timeout_seconds']==75 and provider.timeout==240


def test_compact_guide_demands_one_object_and_typed_status_and_keeps_initial_facts():
    c=design.development_cases()[0]
    text,schema=design.request(c['plan'],'S01',[],'focused')
    guide=FocusedExpectationProvider().format_instruction(text,schema)
    assert 'exactly ONE JSON OBJECT, never an array' in guide
    example=guide.split('OBJECT SHAPE: ',1)[1].split('\nOnly if',1)[0]
    assert isinstance(json.loads(example),dict)
    assert shape_guide(schema)[0]['prediction']['observations'][0]['status'].startswith('<integer choice:')
    assert 'SUBMIT ONLY' in text and 'ADJUST ONLY' not in text and 'PAY ONLY' not in text
    data=json.loads(text.split('IMMUTABLE FACTS:\n')[1].split('\nRULES:')[0])
    assert data['initial_state']['member_usage']==dict(deductible=0,oop=0,benefit=0)


def test_focused_schema_puts_before_line_limits_before_allocations_without_filling_numbers():
    c=design.development_cases()[0]
    text,schema=design.request(c['plan'],'S01',[],'focused')
    properties=schema['oneOf'][0]['properties']['prediction']['properties']['quotes']['items']['properties']['calculation']['items']['properties']
    order=list(properties)
    for key in ('individual_deductible_remaining_cents','family_deductible_remaining_cents','individual_oop_remaining_cents','family_oop_remaining_cents','annual_benefit_remaining_cents'):
        assert order.index(key)<order.index('eligible_cents')
        assert properties[key]['type']=='integer' and 'const' not in properties[key] and 'enum' not in properties[key]
    assert 'BEFORE-LINE' in text and 'before_member.deductible' in text
