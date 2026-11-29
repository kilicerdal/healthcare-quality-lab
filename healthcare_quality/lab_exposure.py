"""Persistent first-local-exposure journal, independent of experiment state files."""
import sqlite3,json
from copy import deepcopy
from healthcare_quality.advanced_schema import semantic_key
from healthcare_quality.ai_schema import digest

def input_key(case):
 c=deepcopy(case)
 for step in c['steps']:
  for line in step['data'].get('lines',[]):line.pop('id',None)
 return semantic_key(c)

class ExposureJournal:
 def __init__(self,path):
  from pathlib import Path
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
  with sqlite3.connect(self.path) as db:db.execute('CREATE TABLE IF NOT EXISTS exposure(input_hash TEXT PRIMARY KEY,first_study TEXT NOT NULL,provenance TEXT NOT NULL)')
 def reserve(self,case,study,metadata):
  key=input_key(case)
  with sqlite3.connect(self.path,isolation_level='IMMEDIATE') as db:
   previous=db.execute('SELECT first_study FROM exposure WHERE input_hash=?',(key,)).fetchone()
   if not previous:db.execute('INSERT INTO exposure VALUES(?,?,?)',(key,study,json.dumps(metadata,sort_keys=True)))
  return dict(input_hash=key,first_local_exposure=previous is None,first_study=previous[0] if previous else study,scope='Local journal exposure only; not proof of model training exclusion or external blindness.')
 def seed_history(self):
  from healthcare_quality.reliability_protocol import cohort
  from healthcare_quality.deductible_expectations import cohort as older
  for data in (older(),cohort()):
   for task in data['tasks']:
    case=task['plan']['case']
    for n in range(1,len(case['steps'])+1):
     prefix=deepcopy(case);prefix['steps']=prefix['steps'][:n];self.reserve(prefix,'published-before-v88',dict(task=task['id']))
