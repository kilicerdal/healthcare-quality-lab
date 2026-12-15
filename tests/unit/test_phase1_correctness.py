"""Concrete regression and tampering controls for the correctness phase."""
from copy import deepcopy
from collections import Counter
import json
import pytest
from healthcare_quality import lab_metrics as metrics
from healthcare_quality.lab_domains import holdout, plans
from healthcare_quality.study_integrity import summary, validate_result, load_object
from tools.engineering_study import prepare
from tools.evaluator_effectiveness import authored_answer, benchmark
from healthcare_quality.lab_scenarios import cohort

pytestmark = [pytest.mark.unit, pytest.mark.regression]


def entries(plan, outcome='incorrect_values'):
    return [dict(t, outcome=outcome, calls=1) for t in plan['trials']]


def test_progress_keeps_sealed_denominators_before_any_assessment():
    plan=prepare(('qwen2.5-coder:3b',))
    for count in (0,1,4):
        result=summary(plan,entries(plan)[:count],1)
        assert result['assessment']['planned']==2
        assert result['by_model']['qwen2.5-coder:3b']['planned']==2
        assert not result['complete'] and not result['assessment_complete']
        assert result['progress']==dict(planned=8,recorded=count,remaining=8-count,unattempted=8-count,finished=False)
        assert result['assessment']['interval']['n']==0


def test_assessment_completion_does_not_hide_unrun_repeat_or_control():
    plan=prepare(('qwen2.5-coder:3b',));rows=entries(plan)
    r=summary(plan,rows[:6],1)
    assert r['assessment_complete'] and not r['complete'] and r['progress']['remaining']==2
    rows[-1]['outcome']='not_run';rows[-1]['calls']=0
    r=summary(plan,rows,1)
    assert r['assessment_complete'] and r['progress']['finished'] and not r['complete']
    assert r['progress']['unattempted']==1
    assert summary(plan,entries(plan),1)['complete']


@pytest.mark.parametrize('field', ['assessment','counts','actual_calls','complete','by_model','timeouts','qualified','progress'])
def test_inconsistent_summary_is_rejected_without_rewriting_it(field):
    plan=prepare(('qwen2.5-coder:3b',));r=summary(plan,entries(plan)[:1],1)
    if field=='assessment':r[field]['passed']=2
    elif field=='counts':r[field]['original_pass']=8
    elif field=='by_model':r[field]['qwen2.5-coder:3b']['planned']=0
    elif field=='progress':r[field]['remaining']=0
    elif field in ('complete','qualified'):r[field]=True
    else:r[field]=99
    before=deepcopy(r)
    with pytest.raises(ValueError,match='Contradictory'):validate_result(r,plan)
    assert r==before


@pytest.mark.parametrize('change',['reordered','duplicate','unknown_outcome','boolean_calls'])
def test_summary_rejects_invalid_trial_identities(change):
    p=prepare(('qwen2.5-coder:3b',));rows=entries(p)
    if change=='reordered':rows.reverse()
    if change=='duplicate':rows[1]=deepcopy(rows[0])
    if change=='unknown_outcome':rows[0]['outcome']='approved'
    if change=='boolean_calls':rows[0]['calls']=True
    with pytest.raises(ValueError):summary(p,rows,1)


@pytest.mark.parametrize('text',['[]','null','1','true','"text"','{','{"decision":','{"decision":"predict","prediction":null}','{"decision":"predict","prediction":[]}'])
def test_malformed_historical_responses_are_invalid_not_exceptions(text):
    r=dict(state='completed',rows=[dict(calls=[dict(phase='response_frozen',response=dict(text=text))],first=dict(assessment=dict(schema_valid=False)))])
    before=deepcopy(r);assert metrics.diagnose(r)['outcome']=='invalid_output';assert r==before


@pytest.mark.parametrize('record',[None,[],{},dict(rows=[]),dict(rows=[None]),dict(rows=[dict(calls=None)]),dict(rows=[dict(calls=[[]])])])
def test_malformed_record_shapes_are_classified_safely(record):
    assert metrics.diagnose(record)['outcome']=='invalid_output'


def test_transport_timeout_remains_distinct_from_missing_json():
    r=dict(state='interrupted',stop_reason='time_budget',rows=[dict(calls=[dict(phase='interrupted',error='timeout')])])
    assert metrics.classify(r)=='timeout'


@pytest.mark.parametrize('seed,size',[(0,12),(5,32),(124,100)])
def test_balanced_holdouts_cover_every_plan_with_bounded_imbalance(seed,size):
    b=holdout(seed,size);counts=Counter(c['steps'][0]['data']['plan_id'] for c in b['inputs'])
    assert set(counts)=={p['id'] for p in plans()} and max(counts.values())-min(counts.values())<=1
    assert counts==b['plan_counts'] and b['sampling_version']=='balanced-plan-v1'
    assert b==holdout(seed,size) and b!=holdout(seed+1,size)
    assert all(len(c['steps'])==1 and 'expect' not in c['steps'][0] for c in b['inputs'])


@pytest.mark.parametrize('task',cohort()['tasks'],ids=lambda t:t['id'])
def test_authored_lifecycle_worksheets_satisfy_stronger_invariants(task):
    assert metrics.consistency(authored_answer(task['plan']))==[]


@pytest.mark.parametrize('field,value,kind',[
    ('nominal_deductible_cents',10008,'deductible_bound'),
    ('coinsurance_base_cents',1,'cost_sharing_contradiction'),
    ('capped_member_cents',1,'oop_cap'),
    ('member_cents',1,'oop_allocation'),
    ('payer_after_oop_cents',1,'payer_allocation'),
    ('payout_cents',1,'benefit_cap'),
    ('noncovered_cents',False,'invalid_money'),
])
def test_bad_worksheets_are_detected_without_repair(field,value,kind):
    answer=authored_answer(cohort()['tasks'][0]['plan']);answer['observations'][0]['calculation'][0][field]=value;before=deepcopy(answer)
    assert kind in {x['kind'] for x in metrics.consistency(answer)} and answer==before


def test_rejected_coverage_and_stored_ledger_are_consistent():
    answer=authored_answer(cohort()['tasks'][3]['plan']);answer['observations'][0]['calculation'][0]['copay_cents']=1
    assert 'rejected_cost_sharing' in {x['kind'] for x in metrics.consistency(answer)}
    answer=authored_answer(cohort()['tasks'][0]['plan']);answer['observations'][0]['expect']['ledger_cents']=1
    assert 'ledger_snapshot_contradiction' in {x['kind'] for x in metrics.consistency(answer)}


@pytest.mark.parametrize('text',['[]','null','{"x":1,"x":2}','{"x":NaN}','{"x":1e999}'])
def test_import_parser_rejects_ambiguous_json(tmp_path,text):
    path=tmp_path/'record.json';path.write_text(text)
    with pytest.raises(ValueError):load_object(path)
    assert path.read_text()==text


def test_import_enforces_size_depth_and_symlink_boundaries(tmp_path):
    p=tmp_path/'r.json';p.write_text('{"long":"'+('x'*100)+'"}')
    with pytest.raises(ValueError,match='byte budget'):load_object(p,max_bytes=32)
    p.write_text('{"nested":'+'['*70+'0'+']'*70+'}')
    with pytest.raises(ValueError,match='nesting'):load_object(p)
    outside=tmp_path/'outside.json';outside.write_text('{}');folder=tmp_path/'study';folder.mkdir();link=folder/'r.json';link.symlink_to(outside)
    with pytest.raises(ValueError,match='inside'):load_object(link,root=folder)


def test_evaluator_fault_controls_report_all_survivors_separately():
    result=benchmark()
    assert result['passed'] and result['baseline_passed']==result['baseline_total']==6
    assert result['detected']==result['total']==90 and result['survivors']==[]
    assert result['live_model_calls']==result['expected_values_repaired']==0


def test_sealed_bank_prefix_preserves_all_plan_strata_and_recounts_metadata():
    p=prepare(('qwen2.5-coder:3b',),holdout(913,32));bank=p['bank']
    counts=Counter(c['steps'][0]['data']['plan_id'] for c in bank['inputs'])
    assert len(bank['inputs'])==12 and counts==bank['plan_counts'] and sum(counts.values())==12
    assert set(counts)=={p['id'] for p in plans()}


def test_unassessed_exposure_is_retained_but_not_credited_as_assessed_fresh():
    p=prepare(('qwen2.5-coder:3b',));rows=entries(p)
    rows[4].update(outcome='timeout',exposure=dict(first_local_exposure=True,input_hash='0'*64))
    r=summary(p,rows[:5],1)
    assert r['assessment']['unique_new_inputs']==0 and not r['assessment_complete']
    assert r['entries'][4]['exposure']['first_local_exposure'] is True


def test_balanced_bank_roundtrips_all_plans_without_changing_inputs():
    from healthcare_quality.lab_scenarios import compile_case
    from healthcare_quality.advanced_runner import run
    bank=holdout(939,12);before=deepcopy(bank);cases=[compile_case(c) for c in bank['inputs']]
    results=[run(cases[n:n+3],'http') for n in range(0,len(cases),3)]
    assert sum(r['passed'] for r in results)==12 and not any(r['failed'] for r in results)
    assert bank==before


@pytest.mark.parametrize('field,value',[('payout_cents',True),('individual_oop',-1),('family_benefit',0.0)])
def test_expectation_money_is_typed_and_nonnegative(field,value):
    answer=authored_answer(cohort()['tasks'][0]['plan']);answer['observations'][0]['expect'][field]=value
    assert any(i['field']==field and i['kind']=='invalid_money' for i in metrics.consistency(answer))
