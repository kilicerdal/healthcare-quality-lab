import json
import pytest
from pathlib import Path
from healthcare_quality.reliability_evidence import seal
from healthcare_quality.lab_scenarios import cohort
from tools.fingerprints import source_hash
pytestmark=[pytest.mark.api,pytest.mark.regression]
class Provider:
 def __init__(self,fail=False):self.calls=0;self.fail=fail
 def generate(self,*a):
  self.calls+=1
  if self.fail:raise TimeoutError('Explicit test timeout')
  return dict(text=json.dumps(dict(suggestions=[dict(condition='Another prior member claim',rule_id='BN-005',assertions=['family_oop'],rationale='Check shared balances across claims')])) ,latency_ms=1)
def setup(app,tmp_path,provider):
 path=tmp_path/'engineering.json';case=cohort()['tasks'][0]['plan']['case'];path.write_text(json.dumps(seal(dict(source_hash=source_hash(),input_cases=[case],coverage=[],packets=[]))));app.config.update(ENGINEERING_EVIDENCE=str(path),ENGINEERING_PROVIDER=provider);return case
BASE='/api/advanced/engineering'
def test_saved_reads_make_zero_model_calls_and_design_is_explicit(client,app,tmp_path):
 p=Provider();case=setup(app,tmp_path,p);assert client.get(BASE).status_code==200 and p.calls==0
 assert client.post(BASE+'/design',json=dict(case_id=case['id'])).json['expected_values_supplied'] is False and p.calls==0
 assert client.post(BASE+'/rule-review',json={}).status_code==403
def test_optional_assistant_retains_raw_result_and_cannot_approve_or_execute(client,app,tmp_path):
 p=Provider();case=setup(app,tmp_path,p);r=client.post(BASE+'/assist',json=dict(mode='gap',model='qwen2.5-coder:3b',case_id=case['id'],max_seconds=10));assert r.status_code==201 and p.calls==1 and r.json['result']['rubric']['accepted']
 assert not r.json['result']['automatic_execution'] and not r.json['result']['automatic_approval']
def test_unresolved_assistant_call_blocks_new_inference_until_acknowledged(client,app,tmp_path):
 p=Provider(True);case=setup(app,tmp_path,p);request=dict(mode='gap',model='qwen2.5-coder:3b',case_id=case['id'],max_seconds=1)
 r=client.post(BASE+'/assist',json=request);assert r.json['state']=='unresolved'
 assert client.post(BASE+'/assist',json=request).status_code==409 and p.calls==1
 assert client.post(BASE+'/acknowledge/'+r.json['id'],json=dict(acknowledge_unknown_backend=True)).status_code==200

def test_evidence_download_whitelists_public_files_and_verifies_zip(client):
 import zipfile,io
 response=client.get(BASE+'/export?selection=backlog');assert response.status_code==200 and 'attachment' in response.headers['Content-Disposition']
 with zipfile.ZipFile(io.BytesIO(response.data)) as archive:assert 'evidence-manifest.json' in archive.namelist() and 'docs/V8.8_V9.3_BACKLOG.json' in archive.namelist()
 assert client.get(BASE+'/export?selection=../../.local/secrets').status_code==400
 assert client.post(BASE+'/design',json=[]).status_code==400

@pytest.mark.parametrize('record',[[],None,dict(payload=[],content_hash='bad'),dict(payload=dict(source_hash='x',studies=[dict(assessment=None)]),content_hash='bad')])
def test_malformed_saved_evidence_returns_409_without_model_calls(client,app,tmp_path,record):
 p=Provider();setup(app,tmp_path,p);path=Path(app.config['ENGINEERING_EVIDENCE']);path.write_text(json.dumps(record));before=path.read_bytes()
 response=client.get(BASE);assert response.status_code==409 and response.json['error']=='INVALID_EVIDENCE' and p.calls==0
 assert path.read_bytes()==before

def test_structurally_invalid_but_resealed_study_is_rejected(client,app,tmp_path):
 p=Provider();setup(app,tmp_path,p);path=Path(app.config['ENGINEERING_EVIDENCE'])
 path.write_text(json.dumps(seal(dict(source_hash=source_hash(),studies=[dict(assessment=None)]))))
 assert client.get(BASE).status_code==409 and p.calls==0

@pytest.mark.parametrize('change',[None,'displayed_counts','study_totals','progress','completion','freshness','model_counts','timeout_counts'])
def test_resealed_contradictory_dashboard_cannot_display_success(client,app,tmp_path,change):
 from tools.engineering_study import prepare,summary
 p=Provider();setup(app,tmp_path,p);plan=prepare(('qwen2.5-coder:3b',))
 result=summary(plan,[dict(plan['trials'][0],outcome='incorrect_values',calls=1)],1)
 payload=dict(source_hash=source_hash(),studies=[dict(name='bank',**result)],study_summary=result['assessment'].copy(),study_complete=result['complete'],study_progress=result['progress'].copy())
 if change=='displayed_counts':payload['study_summary']['passed']=12
 if change=='study_totals':payload['studies'][0]['actual_calls']=99
 if change=='progress':payload['study_progress']['remaining']=0
 if change=='completion':payload['study_complete']=True
 if change=='freshness':payload['studies'][0]['assessment']['unique_new_inputs']=1;payload['study_summary']['unique_new_inputs']=1
 if change=='model_counts':payload['studies'][0]['by_model']['qwen2.5-coder:3b']['passed']=1
 if change=='timeout_counts':payload['studies'][0]['timeouts']=1
 path=Path(app.config['ENGINEERING_EVIDENCE']);path.write_text(json.dumps(seal(payload)));before=path.read_bytes()
 response=client.get(BASE);assert response.status_code==(200 if change is None else 409)
 assert path.read_bytes()==before and p.calls==0
