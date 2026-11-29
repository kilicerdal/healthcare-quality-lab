from copy import deepcopy
from pathlib import Path
import json
import pytest
from tools import engineering_study as study
from healthcare_quality.lab_scenarios import cohort
from healthcare_quality.lab_metrics import interval
from healthcare_quality.lab_recovery import exercise
pytestmark=[pytest.mark.unit,pytest.mark.regression]
class Lab:
 def __init__(self,*a,**k):pass
 def start(self,selection,**kwargs):
  n=len(next(t for t in cohort()['tasks'] if t['id']==selection['tasks'][0])['plan']['case']['steps'])
  return dict(state='completed',protocol=dict(model_digests={'fixture':'same'},provider_settings={},provider_profile='fixture'),rows=[dict(calls=[dict(phase='response_frozen',generation=dict(phase='joint_step'),response=dict(text='{}',latency_ms=1))]*n,first=dict(assessment=dict(eligible=True,schema_valid=True,answer_hash='same'),answer=dict(observations=[{}]*n)))])
def test_sealed_study_equal_budgets_preserves_comparisons_and_no_overwrite(tmp_path,monkeypatch):
 monkeypatch.setattr(study,'ScopedLab',Lab);plan=study.prepare(('qwen2.5-coder:3b',));out=tmp_path/'out'
 r=study.run(plan,out,tmp_path/'state',tmp_path/'journal',provider=object());assert len(r['entries'])==8 and r['assessment']['planned']==2 and r['repeats'][0]['both_passed'];assert r['prompt_comparisons'][0]['same_schema_and_budget']
 with pytest.raises(ValueError):study.run(plan,out,tmp_path/'state',tmp_path/'journal',provider=object())
def test_source_or_budget_plan_tampering_prevents_calls(tmp_path):
 p=study.prepare();p['max_calls']+=1
 with pytest.raises(ValueError):study.run(p,tmp_path/'out',tmp_path/'state',tmp_path/'journal',provider=object())
def test_timeout_stops_all_remaining_trials_and_keeps_denominator(tmp_path,monkeypatch):
 class Timeout(Lab):
  def start(self,*a,**kw):
   r=super().start(*a,**kw);r['state']='interrupted';r['stop_reason']='time_budget';r['rows'][0]['first']={};r['rows'][0]['calls'][0]['phase']='interrupted';return r
 monkeypatch.setattr(study,'ScopedLab',Timeout);r=study.run(study.prepare(('qwen2.5-coder:3b',)),tmp_path/'out',tmp_path/'state',tmp_path/'journal',provider=object());assert r['timeouts']==1 and r['assessment']['planned']==2 and r['assessment']['assessed']==0
 assert all(e['outcome']=='not_run' for e in r['entries'][1:])
def test_disposable_recovery_restores_data_and_fences_late_model_output():assert exercise()['passed']

def test_completed_schema_rejection_does_not_skip_remaining_trials(tmp_path,monkeypatch):
 class InvalidFirst(Lab):
  count=0
  def start(self,*a,**kw):
   r=super().start(*a,**kw);self.count+=1
   if self.count==1:
    r['rows'][0]['calls'][0]['validation']=dict(valid=False,error_type='ValidationError');r['rows'][0]['first']['assessment']={};r['rows'][0]['first']['error']='ValidationError'
   return r
 monkeypatch.setattr(study,'ScopedLab',InvalidFirst)
 r=study.run(study.prepare(('qwen2.5-coder:3b',)),tmp_path/'out',tmp_path/'state',tmp_path/'journal',provider=object())
 assert r['entries'][0]['outcome']=='invalid_output' and all(e['outcome']!='not_run' for e in r['entries'])
