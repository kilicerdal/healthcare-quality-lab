"""Input-only cases. Expected values are compiled separately for engineering checks."""
from copy import deepcopy
from healthcare_quality.reliability_protocol import step,line,task,cohort as previous

def cohort():
 old={x['id']:x for x in previous()['tasks']};tasks=[]
 for id,source in [('D88-copay','R87-02'),('D88-family','R87-10'),('D88-adjust','R87-11'),('D88-appeal','R87-12')]:
  t=deepcopy(old[source]);t['id']=id;t['split']='historical_exposed';tasks.append(t)
 for id,source in [('H88-copay','D88-copay'),('H88-family','D88-family')]:
  t=deepcopy(next(x for x in tasks if x['id']==source));t['id']=id;t['split']='reserved_until_exposed';c=t['plan']['case'];c.update(id='AB-'+id,title='New sealed '+id)
  for i,s in enumerate(c['steps']):
   s['data']['claim_id']=s['data']['claim_id'].replace('R87-02',id).replace('R87-10',id)
   if 'operation_key' in s['data']:s['data']['operation_key']=id+'-operation-'+str(i)
  if 'copay' in id:c['steps']=c['steps'][:1];c['steps'][0]['data']['lines'][0]['allowed_cents']=10013
  else:
   c['steps']=c['steps'][:3]
   for s,value in zip(c['steps'],(6203,7351,54839)):s['data']['lines'][0]['allowed_cents']=value
  tasks.append(t)
 # Short development scope measures the copay rule rather than redundant reads.
 tasks[0]['plan']['case']['steps']=tasks[0]['plan']['case']['steps'][:1]
 return dict(version='scoped-cohort-v88-1',tasks=tasks,request_multiplier=1,target=dict(minimum_unique_fresh=12,first_attempt_percent=80))

def compile_case(input_case):
 from healthcare_quality.advanced_reference import Oracle
 oracle=Oracle();case=deepcopy(input_case)
 for s in case['steps']:s['expect']=oracle.step(s)
 return case
