"""Disposable backup, restart and interruption exercises; no interactive-state changes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Lock
import sqlite3,shutil,time
from healthcare_quality.benefit_claims import BenefitClaims
from healthcare_quality.lab_generation import ScopedLab,protocol
from healthcare_quality.deductible_evaluator import evaluate
from healthcare_quality.lab_scenarios import cohort

def exercise():
 with TemporaryDirectory(prefix='hql-recovery-') as tmp:
  root=Path(tmp);path=root/'claims.sqlite';s=BenefitClaims(path);body=dict(id='RECOVERY-CLAIM',operation_key='recovery-submit',member_id='M100',plan_id='commercial_ppo',service_date='2026-03-19',lines=[dict(id='LINE-ONE',service='medical',allowed_cents=61003)])
  original=s.operate('customer-m100',body,'submit')
  with sqlite3.connect(path) as source,sqlite3.connect(root/'backup.sqlite') as target:source.backup(target)
  s.operate('finance-demo',dict(operation_key='recovery-payment',expected_revision=1),'pay','RECOVERY-CLAIM');assert BenefitClaims(path).get('customer-m100','RECOVERY-CLAIM')['state']=='paid'
  path.unlink()
  with sqlite3.connect(root/'backup.sqlite') as source,sqlite3.connect(path) as target:source.backup(target)
  assert BenefitClaims(path).get('customer-m100','RECOVERY-CLAIM')==original
  entered=Event();release=Event()
  class Slow:
   settings={};profile='offline-interruption-exercise'
   def status(self):return dict(models=[dict(name='qwen2.5-coder:3b',digest='fixture')])
   def generate(self,*a):entered.set();release.wait(3);return dict(text='{}',latency_ms=2000)
  state=root/'model.sqlite';lab=ScopedLab(state,Slow(),Lock(),protocol=protocol(),evaluator=evaluate)
  job=lab.start(dict(models=['qwen2.5-coder:3b'],tasks=['D88-copay'],repeats=1,strategy='stepwise',self_review=False),background=True,max_seconds=1)
  assert entered.wait(1);time.sleep(1.1);interrupted=lab.get(job['id']);assert interrupted['state']=='interrupted';release.set();time.sleep(.15)
  assert lab.get(job['id'])['state']=='interrupted'
  return dict(passed=True,backup_restored_original_claim=True,restart_preserved_payment=True,model_interruption_preserved=True,late_response_fenced=True,actual_model_calls=0,scope='Temporary synthetic SQLite backup/restore and offline provider interruption. Not a claim of production disaster-recovery capacity.')
