"""Expanded synthetic coverage catalog and input-only private holdout generation."""
from copy import deepcopy
from pathlib import Path
import json,random
from healthcare_quality.reliability_protocol import task,step,line
from healthcare_quality.lab_scenarios import compile_case
from healthcare_quality.ai_schema import digest
DATA=Path(__file__).with_name('data')
def plans():return json.loads((DATA/'plans.json').read_text())
def input_cases():
 cases=[]
 def add(label,pid,service,amount=61003,flags=None,day='2026-03-19',other=0):
  number=len(cases)+1;id='C91-'+str(number).zfill(3);claim='CLAIM-'+id
  s=step('submit',claim,1,member_id='M100',plan_id=pid,service_date=day,lines=[line(amount,service,other_payer_cents=other,**(flags or {}))])
  c=task(id,label,[s,step('pay',claim,2,expected_revision=1),step('read',claim,3)])['plan']['case'];cases.append(c)
 for p in plans():
  for service in p['services']:add(p['id']+' covered '+service,p['id'],service,61003+len(cases)*17)
  if p['network_required']:add(p['id']+' network rejection',p['id'],p['services'][0],flags=dict(in_network=False))
  for service in p['authorization_services']:add(p['id']+' missing authorization '+service,p['id'],service,flags=dict(authorized=False))
  if 'prescription' in p['services']:add(p['id']+' formulary rejection',p['id'],'prescription',flags=dict(formulary=False))
 for amount in (1,9999,10000,10007,10999,11000,11001,11002,194213,300003):add('Cost-sharing boundary '+str(amount),'commercial_ppo','medical',amount)
 for other in (0,8137,61739):add('Other-payer boundary '+str(other),'commercial_ppo','medical',61739,other=other)
 add('Medical and excluded dental','medicare_b','medical');cases[-1]['steps'][0]['data']['lines'].append(dict(id='LINE-TWO',service='dental',allowed_cents=8513))
 add('Prior half-open interval','commercial_ppo','medical',day='2026-06-30')
 add('New half-open interval','commercial_ppo','medical',day='2026-07-01')
 for name,pid,service,initial in [('authorization','medicare_advantage','hospital',dict(authorized=False)),('network','commercial_hmo','medical',dict(in_network=False))]:
  id='C91-correct-'+name;claim='CLAIM-'+id
  steps=[step('submit',claim,1,member_id='M100',plan_id=pid,service_date='2026-03-19',lines=[line(71317,service,**initial)]),step('appeal',claim,2,expected_revision=1),step('resolve',claim,3,expected_revision=2,lines=[line(71317,service)]),step('read',claim,4)]
  cases.append(task(id,'Corrected '+name+' under original policy',steps)['plan']['case'])
 a='C91-PLAN-OLD';b='C91-PLAN-NEW';steps=[step('submit',a,1,member_id='M100',plan_id='medicare_b',service_date='2026-06-30',lines=[line(27003)]),step('submit',b,2,member_id='M100',plan_id='dental',service_date='2026-07-01',lines=[line(27003,'dental')]),step('read',a,3)]
 cases.append(task('C91-transition','Plan and policy transition retains original claim snapshot',steps)['plan']['case'])
 for c in cases:
  actions={s['action'] for s in c['steps']};ids=['BN-001','BN-002','BN-004','BN-005']
  if any(l.get('other_payer_cents',0) for s in c['steps'] for l in s['data'].get('lines',[])):ids.append('BN-003')
  if actions&{'pay','reverse','adjust'}:ids.append('BN-006')
  if actions&{'appeal','resolve'}:ids.append('BN-007')
  c['rule_ids']=sorted(ids)
 return cases

def cases():return [compile_case(c) for c in input_cases()]
def coverage():
 rows=[]
 for c in input_cases():
  submits=[s for s in c['steps'] if s['action']=='submit'];rows.append(dict(case_id=c['id'],title=c['title'],plans=sorted({s['data']['plan_id'] for s in submits}),services=sorted({l['service'] for s in submits for l in s['data']['lines']}),rules=c['rule_ids'],actions=[s['action'] for s in c['steps']]))
 return rows

def holdout(seed,size=32):
 if type(seed) is not int or type(size) is not int or not 12<=size<=100:raise ValueError('Integer seed and12–100 inputs required')
 rng=random.Random(seed);groups={}
 for c in input_cases():
  pid=c['steps'][0]['data']['plan_id'];groups.setdefault(pid,[]).append(c)
 order=sorted(groups);rng.shuffle(order);result=[]
 for n in range(size):
  pid=order[n%len(order)];c=deepcopy(rng.choice(groups[pid]));id='H91-'+str(n).zfill(3);c.update(id='AB-'+id,title='Private input-only holdout '+id);c['steps']=c['steps'][:1];s=c['steps'][0];member=rng.choice(['M100','M200','M300','M400']);s['actor']='customer-'+member.lower();s['data'].update(claim_id='CLAIM-'+id,operation_key='holdout-operation-'+id,member_id=member)
  for l in s['data']['lines']:l['allowed_cents']=rng.randint(10001,500003);l['other_payer_cents']=0
  result.append(c)
 return dict(kind='input_only_holdout',sampling_version='balanced-plan-v1',plan_counts={p:sum(c['steps'][0]['data']['plan_id']==p for c in result) for p in order},inputs=result,input_hash=digest(result),expected_values_present=False,scope='Keep seed/inputs private until assessment. A published or locally exposed input is not a fresh holdout; training exclusion is not proven.')

def policy_comparison():
 facts=json.loads((DATA/'benefits_v60.json').read_text());rows=[]
 for before,after in zip(facts['policies'],facts['policies'][1:]):rows.append(dict(before=before['id'],after=after['id'],effective_at=after['start'],changes={k:dict(before=before[k],after=after[k]) for k in after if k not in ('id','start','end') and before[k]!=after[k]}))
 return dict(version=facts['version'],scope=facts['scope'],comparisons=rows,policy_hash=digest(facts))
