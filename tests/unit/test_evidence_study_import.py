from copy import deepcopy
import json,hashlib
from pathlib import Path
import pytest
from tools import engineering_study as study,engineering_acceptance as acceptance
from healthcare_quality.lab_generation import ScopedLab
from healthcare_quality.lab_scenarios import cohort
from tests.unit.test_lab_generation import Provider
from healthcare_quality.study_integrity import summary
from healthcare_quality.ai_schema import digest

pytestmark=[pytest.mark.unit,pytest.mark.regression]

@pytest.fixture
def recorded(tmp_path,monkeypatch):
    tasks={t['id']:t for t in cohort()['tasks']}
    class Routed(ScopedLab):
        def start(self,selection,**kwargs):
            self.provider=Provider(tasks[selection['tasks'][0]]['plan'])
            return super().start(selection,**kwargs)
    monkeypatch.setattr(study,'ScopedLab',Routed);monkeypatch.setattr(acceptance,'ROOT',tmp_path)
    plan=study.prepare(('qwen2.5-coder:3b',));folder=tmp_path/'study'
    result=study.run(plan,folder,tmp_path/'state.sqlite',tmp_path/'journal.sqlite',provider=object())
    return folder,plan,result


def test_complete_study_rechecks_literal_fields_and_preserves_files(recorded):
    folder,plan,result=recorded;before={p.name:p.read_bytes() for p in folder.iterdir()}
    loaded,records,packets,eligible,_=acceptance.load_study(folder)
    assert loaded['complete'] and len(records)==8 and len(eligible)==2
    assert before=={p.name:p.read_bytes() for p in folder.iterdir()}


@pytest.mark.parametrize('change',['summary','missing_raw','identity','calls','exposure','changed_answer','changed_raw','symlink','raw_text','profile'])
def test_inconsistent_imports_are_rejected(recorded,change):
    folder,plan,result=recorded;entry=result['entries'][0];path=folder/entry['file'];raw=json.loads(path.read_text())
    if change=='summary':result['assessment']['passed']=0
    elif change=='missing_raw':entry.pop('file')
    elif change=='changed_raw':path.write_text('{}')
    elif change=='symlink':
        other=folder.parent/'outside.json';other.write_bytes(path.read_bytes());path.unlink();path.symlink_to(other)
    else:
        if change=='identity':raw['rows'][0]['task_id']='OTHER'
        if change=='calls':raw['rows'][0]['calls'].append(deepcopy(raw['rows'][0]['calls'][0]))
        if change=='exposure':entry['exposure']['input_hash']='0'*64
        if change=='profile':raw['protocol']['version']='scoped-expectations-2-control'
        if change=='raw_text':
            body=json.loads(raw['rows'][0]['calls'][0]['response']['text']);body['prediction']['quotes'][0]['values']['member_cents']+=1;raw['rows'][0]['calls'][0]['response']['text']=json.dumps(body)
        if change=='changed_answer':raw['rows'][0]['first']['answer']['observations'][0]['expect']['policy_id']='ALTERED'
        path.write_text(json.dumps(raw));entry['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    (folder/'results.json').write_text(json.dumps(result))
    with pytest.raises(ValueError):acceptance.load_study(folder)


def test_bad_import_rejected_before_any_http_execution(tmp_path,monkeypatch):
    folder=tmp_path/'invalid';folder.mkdir();(folder/'results.json').write_text('[]');(folder/'plan.json').write_text('{}')
    def forbidden(*args):raise AssertionError('Invalid evidence reached HTTP execution')
    monkeypatch.setattr(acceptance,'run',forbidden)
    with pytest.raises(ValueError):acceptance.build(tmp_path)


def test_development_pass_metadata_cannot_override_independent_recheck(recorded):
    folder,plan,result=recorded;entry=result['entries'][0];path=folder/entry['file'];raw=json.loads(path.read_text())
    # Keep literal response and expanded answer consistent, but make both wrong.
    # Only the stale eligibility flag still says this development prediction passed.
    body=json.loads(raw['rows'][0]['calls'][0]['response']['text'])
    body['prediction']['quotes'][0]['values']['other_payer_cents']=1
    raw['rows'][0]['calls'][0]['response']['text']=json.dumps(body)
    raw['rows'][0]['first']['answer']['observations'][0]['expect']['other_payer_cents']=1
    hashed=digest(raw['rows'][0]['first']['answer']);raw['rows'][0]['first']['assessment']['answer_hash']=hashed;entry['answer_hash']=hashed
    path.write_text(json.dumps(raw));entry['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    (folder/'results.json').write_text(json.dumps(result))
    with pytest.raises(ValueError,match='independent recheck'):acceptance.load_study(folder)
