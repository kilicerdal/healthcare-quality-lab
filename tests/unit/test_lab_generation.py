import json,threading
from copy import deepcopy
import pytest
from healthcare_quality import lab_generation as g
from healthcare_quality.lab_scenarios import cohort
from healthcare_quality.deductible_evaluator import evaluate
from tests.support.v86_model_fixtures import wire
from healthcare_quality.lab_metrics import classify,consistency,interval
from healthcare_quality.lab_exposure import ExposureJournal
pytestmark=[pytest.mark.unit,pytest.mark.regression]
class Provider:
 profile='offline-scoped-fixture';settings={'fixture':True}
 def __init__(self,plan,abstain=False):self.plan=plan;self.prompts=[];self.abstain=abstain
 def status(self):return dict(models=[dict(name='qwen2.5-coder:3b',digest='offline')])
 def generate(self,model,prompt,schema):
  self.prompts.append(prompt)
  if self.abstain:answer=dict(decision='abstain',reason='calculation_uncertainty',prediction=None)
  else:
   raw=wire(self.plan);step=g.prediction_schema(schema)['properties']['observations']['items']['properties']['step_id']['enum'][0]
   o=next(o for o in raw['observations'] if o['step_id']==step);prediction=dict(quotes=[q for q in raw['quotes'] if q['quote_id']==o['quote_id']],observations=[o])
   if 'quotes' not in g.prediction_schema(schema)['properties']:
    prediction.pop('quotes');o['quote_id']='Q01'
   answer=dict(decision='predict',reason='',prediction=prediction)
  return dict(text=json.dumps(answer),latency_ms=1,input_tokens=1,output_tokens=1)
@pytest.mark.parametrize('task',cohort()['tasks'],ids=lambda t:t['id'])
def test_claim_scoped_generation_freezes_all_steps_before_scoring(task,tmp_path):
 p=Provider(task['plan']);checked=[]
 def gate(*args):checked.append(len(p.prompts));return evaluate(*args)
 lab=g.ScopedLab(tmp_path/'e.sqlite',p,threading.Lock(),protocol=g.protocol(),evaluator=gate)
 r=lab.start(dict(models=['qwen2.5-coder:3b'],tasks=[task['id']],repeats=1,strategy='stepwise',self_review=False));n=len(task['plan']['case']['steps'])
 assert classify(r)=='original_pass' and checked==[n] and len(p.prompts)==n
 assert not consistency(r['rows'][0]['first']['answer'])
 if n>1:assert 'own_unverified_prediction' in p.prompts[-1]
def test_abstention_is_retained_and_not_a_pass(tmp_path):
 t=cohort()['tasks'][0];provider=Provider(t['plan'],True);lab=g.ScopedLab(tmp_path/'e.sqlite',provider,threading.Lock(),protocol=g.protocol(),evaluator=evaluate)
 r=lab.start(dict(models=['qwen2.5-coder:3b'],tasks=[t['id']],repeats=1,strategy='stepwise',self_review=False));assert classify(r)=='abstained' and len(provider.prompts)==1
def test_no_reference_or_sut_answers_in_prompt_construction(monkeypatch):
 from healthcare_quality import advanced_reference,benefit_reference,benefits
 def fail(*a,**k):raise AssertionError('Answer leakage')
 monkeypatch.setattr(advanced_reference.Oracle,'step',fail);monkeypatch.setattr(benefit_reference,'price',fail);monkeypatch.setattr(benefits,'calculate',fail)
 for t in cohort()['tasks']:
  p=g.prompt(t['plan'],'S01');assert 'copay is min' in p.lower();g.schema(t['plan'],'S01')
def test_exposure_survives_new_study_paths_and_renamed_identifiers(tmp_path):
 journal=ExposureJournal(tmp_path/'journal.sqlite');case=cohort()['tasks'][0]['plan']['case'];assert journal.reserve(case,'first',{})['first_local_exposure']
 copy=deepcopy(case);copy['steps'][0]['data']['claim_id']='ANOTHER-ID';copy['steps'][0]['data']['lines'][0]['id']='NEW-ID'
 assert not ExposureJournal(tmp_path/'journal.sqlite').reserve(copy,'second',{})['first_local_exposure']
 assert interval(0,0)['lower'] is None and interval(8,12)['lower']<8/12<interval(8,12)['upper']

def test_prompt_control_changes_only_declared_instruction_block():
 t=cohort()['tasks'][0];scoped=g.prompt(t['plan'],'S01',profile='scoped');control=g.prompt(t['plan'],'S01',profile='control');assert scoped.replace('\n'+g.IMPROVEMENTS,'')==control

def test_custom_private_bank_keeps_exact_cohort_identity(tmp_path):
 from healthcare_quality.lab_domains import holdout
 from healthcare_quality.ai_schema import digest
 from tools.engineering_study import prepare
 plan=prepare(('qwen2.5-coder:3b',),holdout(819));task=plan['cohort']['tasks'][0];provider=Provider(task['plan'])
 lab=g.ScopedLab(tmp_path/'custom.sqlite',provider,threading.Lock(),protocol=g.protocol(cohort_data=plan['cohort']),evaluator=evaluate)
 r=lab.start(dict(models=['qwen2.5-coder:3b'],tasks=[task['id']],repeats=1,strategy='stepwise',self_review=False));assert classify(r)=='original_pass' and r['protocol']['cohort_hash']==plan['cohort_hash']

def test_oversized_reason_is_retained_as_invalid_output_and_next_job_can_run(tmp_path):
 task=cohort()['tasks'][0]
 class BadReason(Provider):
  def generate(self,*args):
   result=super().generate(*args);body=json.loads(result['text']);body['reason']='x'*408;result['text']=json.dumps(body);return result
 provider=BadReason(task['plan']);lab=g.ScopedLab(tmp_path/'bad.sqlite',provider,threading.Lock(),protocol=g.protocol(),evaluator=evaluate)
 request=dict(models=['qwen2.5-coder:3b'],tasks=[task['id']],repeats=1,strategy='stepwise',self_review=False)
 r=lab.start(request);assert r['state']=='completed' and classify(r)=='invalid_output'
 call=r['rows'][0]['calls'][0];assert call['validation']['error_type']=='ValidationError' and len(json.loads(call['response']['text'])['reason'])==408
 lab.provider=Provider(task['plan']);second=lab.start(request);assert classify(second)=='original_pass'

def test_prediction_reason_is_empty_and_abstention_must_have_a_reason_code():
 from jsonschema import Draft202012Validator,ValidationError
 task=cohort()['tasks'][0];raw=wire(task['plan']);spec=g.schema(task['plan'],'S01')
 Draft202012Validator(spec).validate(dict(decision='predict',reason='',prediction=raw))
 with pytest.raises(ValidationError):Draft202012Validator(spec).validate(dict(decision='predict',reason='calculation_uncertainty',prediction=raw))
 with pytest.raises(ValidationError):Draft202012Validator(spec).validate(dict(decision='abstain',reason='',prediction=None))

def test_facts_are_supplied_before_rules_and_irrelevant_plans_are_removed():
 task=cohort()['tasks'][0];text=g.prompt(task['plan'],'S01');assert text.index('IMMUTABLE INPUT')<text.index('TASK RULES')
 payload=json.loads(text.split('IMMUTABLE INPUT FACTS AND OWN PRIOR PREDICTIONS:\n',1)[1].split('\nTASK RULES:',1)[0])
 assert len(payload['facts']['plans'])==1 and payload['facts']['plans'][0]['id']=='commercial_ppo'
 assert payload['facts']['policies']==json.loads(g.old.prompt(task['plan'],step='S01'))['facts']['policies']
 assert payload['current_request']['data']['lines'][0]['allowed_cents']==10007
