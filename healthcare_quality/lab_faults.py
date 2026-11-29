"""Trusted production dependency faults; execute only in isolated engineering processes."""
from contextlib import contextmanager
from copy import deepcopy
from unittest.mock import patch
from healthcare_quality.benefit_claims import BenefitClaims
from healthcare_quality.effectiveness import variants,pricing_variant
from healthcare_quality.advanced_runner import run
from healthcare_quality.advanced_lab import check
from healthcare_quality.lab_exposure import input_key
from healthcare_quality.advanced_schema import SUCCESS_FIELDS

LIFECYCLE={'LIFE-revision':'Incorrect stored revision','LIFE-events':'Missing stored event','LIFE-state':'Payment leaves adjudicated state','LEDGER-duplicate':'Duplicate persisted payment','LEDGER-sign':'Reversal credit has wrong sign','LEDGER-adjust':'Adjustment credit omitted','AUTH-owner':'Ownership check bypassed'}
def catalog():return [dict(id=v['id'],kind='pricing',before=v['before'],after=v['after']) for v in variants()]+[dict(id=k,kind='authorization' if k.startswith('AUTH') else 'ledger' if k.startswith('LEDGER') else 'lifecycle',description=v) for k,v in LIFECYCLE.items()]
@contextmanager
def fault(id):
 if id.startswith('AST-'):
  with pricing_variant(next(v for v in variants() if v['id']==id)):yield
 elif id=='AUTH-owner':
  with patch.object(BenefitClaims,'visible',lambda *a:None):yield
 else:
  if id not in LIFECYCLE:raise ValueError('Unknown trusted fault')
  original=BenefitClaims.operate
  def altered(self,actor,body,action,claim=None):
   result=original(self,actor,body,action,claim)
   if id in ('LIFE-revision','LIFE-events','LIFE-state') and action=='pay':
    with self.tx() as db:
     r=self.load(db,claim)
     if id=='LIFE-revision':r['revision']+=1
     elif id=='LIFE-events':r['events']=r['events'][:-1]
     else:r['state']='adjudicated'
     self.save(db,r)
    return self.get(actor,claim)
   if id.startswith('LEDGER') and action in ('pay','reverse','adjust'):
    with self.tx() as db:
     if id=='LEDGER-duplicate' and action=='pay':db.execute('INSERT INTO benefit_ledger(claim_id,operation,amount) VALUES(?,?,?)',(claim,body['operation_key'],result['calculation']['totals']['payout_cents']))
     if id=='LEDGER-sign' and action=='reverse':db.execute('UPDATE benefit_ledger SET amount=ABS(amount) WHERE claim_id=? AND operation=?',(claim,body['operation_key']))
     if id=='LEDGER-adjust' and action=='adjust':db.execute('DELETE FROM benefit_ledger WHERE seq=(SELECT MIN(seq) FROM benefit_ledger WHERE claim_id=? AND operation=?)',(claim,body['operation_key']))
    return self.get(actor,claim)
   return result
  with patch.object(BenefitClaims,'operate',altered):yield

def observe(case,id=None):
 try:
  if id:
   with fault(id):r=run([case])
  else:r=run([case])
  return dict(passed=r['failed']==0,witness=None if r['failed']==0 else dict(step=r['results'][0]['steps'][-1]['step'],fields=[a['field'] for a in r['results'][0]['steps'][-1]['assertions'] if not a['passed']]))
 except Exception as e:return dict(passed=False,witness=dict(exception=type(e).__name__))

def completeness(case):
 missing=[]
 for n,s in enumerate(case['steps'],1):
  required=set(SUCCESS_FIELDS) if s['expect'].get('status',500)<400 else {'status','error'}
  for field in required-set(s['expect']):missing.append(dict(step=n,field=field))
 return dict(complete=not missing,missing=missing)

def score(cases):
 if not 1<=len(cases)<=100:raise ValueError('Use1–100 bounded cases')
 keys={};rows=[];faults=catalog()
 for case in cases:
  key=input_key(case);keys.setdefault(key,[]).append(case['id'])
  if not completeness(case)['complete'] or not check([case])['review_ready'] or not observe(case)['passed']:raise ValueError('Unhealthy or incomplete baseline cannot receive defect credit')
  trials=[dict(id=f['id'],**observe(case,f['id'])) for f in faults];kills={t['id'] for t in trials if not t['passed']};rows.append(dict(case_id=case['id'],kills=sorted(kills),trials=trials))
 union={k for r in rows for k in r['kills']}
 for r in rows:r['unique_kills']=sorted(set(r['kills'])-{k for other in rows if other is not r for k in other['kills']})
 remaining=set(union);selected=[]
 while remaining:
  best=max(rows,key=lambda r:len(remaining&set(r['kills'])));gain=remaining&set(best['kills']);selected.append(dict(case_id=best['case_id'],new_kills=sorted(gain)));remaining-=gain
 return dict(total=len(faults),detected=len(union),survived=sorted({f['id'] for f in faults}-union),catalog=faults,cases=rows,duplicates=[v for v in keys.values() if len(v)>1],minimal_greedy_cover=selected,by_kind={kind:dict(total=sum(f['kind']==kind for f in faults),detected=sum(f['kind']==kind and f['id'] in union for f in faults)) for kind in ('pricing','lifecycle','ledger','authorization')},scope='Trusted persisted dependency mutations in disposable stores, not AI-generated executable code. Greedy cover is not proof of a globally minimal suite; survivor equivalence is not assumed.')

def reduce_case(case,id,budget=16):
 from healthcare_quality.advanced_schema import validate
 if type(budget) is not int or not 1<=budget<=16 or id not in {f['id'] for f in catalog()}:raise ValueError('Trusted fault and1–16 attempts required')
 if observe(case,id)['passed'] or not observe(case)['passed']:raise ValueError('Need healthy baseline and reproducible fault')
 attempts=0;best=deepcopy(case)
 for end in range(1,min(len(case['steps']),budget)+1):
  candidate=deepcopy(case);candidate['steps']=candidate['steps'][:end];attempts+=1
  try:validate([candidate])
  except Exception:continue
  if not observe(candidate,id)['passed']:best=candidate;break
 return dict(case=best,original_steps=len(case['steps']),reduced_steps=len(best['steps']),attempts=attempts,scope='Bounded prefix reduction; original inputs/expectations retained and original evidence unchanged.')
