"""Authored stateful witnesses, never AI credit. All expectations compiled independently."""
from copy import deepcopy
from healthcare_quality.lab_scenarios import compile_case
from healthcare_quality.reliability_protocol import task,step,line

def inputs():
 cases=[]
 def submit(claim,n,amount,member='M100',day='2026-03-19',plan='commercial_ppo',**flags):return step('submit',claim,n,member=member,member_id=member,plan_id=plan,service_date=day,lines=[line(amount,**flags)])
 a,b,c='J89-FIRST','J89-SECOND','J89-THIRD'
 steps=[submit(a,1,5003),submit(b,2,60001),step('pay',b,3,expected_revision=1),submit(c,4,300003),step('reverse',b,5,expected_revision=2),step('read',c,6)]
 cases.append(task('J89-individual','Same-member deductible OOP benefit and earlier-credit preservation',steps)['plan']['case'])
 steps=[submit(a,1,75431),step('pay',a,2,expected_revision=1),submit(b,3,39417),step('adjust',a,4,expected_revision=2,lines=[line(53213)]),step('read',b,5)]
 cases.append(task('J89-adjust','Earlier paid adjustment preserves later same-member allocation',steps)['plan']['case'])
 steps=[submit(a,1,300003),step('pay',a,2,expected_revision=1),step('reverse',a,3,expected_revision=2),submit(b,4,30117)]
 cases.append(task('J89-reverse','Reversal releases caps for a new claim',steps)['plan']['case'])
 steps=[]
 for n,m in enumerate(('M100','M200','M300')):steps.append(submit('J89-FAMILY-'+m,n+1,190013,m))
 steps+=[step('pay','J89-FAMILY-M300',4,expected_revision=1),step('reverse','J89-FAMILY-M300',5,expected_revision=2),step('read','J89-FAMILY-M200',6,member='M200')]
 cases.append(task('J89-family','Family embedded OOP cap and zero-allocation reversal',steps)['plan']['case'])
 steps=[submit(a,1,51113,plan='commercial_hmo',in_network=False),step('appeal',a,2,expected_revision=1),step('resolve',a,3,expected_revision=2,lines=[line(51113,in_network=True)]),step('pay',a,4,expected_revision=3),step('read',a,5)]
 cases.append(task('J89-appeal','Appeal resolves corrected network facts and then pays',steps)['plan']['case'])
 steps=[submit(a,1,51113),step('pay',a,2,expected_revision=7),step('read',a,3),step('read',a,4,member='M200'),step('read',a,5)]
 cases.append(task('J89-rejection','Revision rejection and ownership denial leave state unchanged',steps)['plan']['case'])
 steps=[submit(a,1,194213,day='2026-12-31'),submit(b,2,17003,day='2027-01-01'),step('read',a,3)]
 cases.append(task('J89-year','Service-year balances remain separate across payment dates',steps)['plan']['case'])
 steps=[submit(a,1,20007)];steps+=[step('appeal',a,2,expected_revision=1),step('resolve',a,3,expected_revision=2,lines=[line(22013)]),step('appeal',a,4,expected_revision=3),step('resolve',a,5,expected_revision=4,lines=[line(23017)]),step('read',a,6)]
 cases.append(task('J89-repeat-appeal','Repeated appeal resolution remains revision consistent',steps)['plan']['case'])
 steps=[submit('J89-DED-'+m,n+1,amount,m) for n,(m,amount) in enumerate(zip(('M100','M200','M300'),(10003,10009,47123)))]
 cases.append(task('J89-family-ded','Family deductible exhausted before family OOP',steps)['plan']['case'])
 s=submit('J89-COB',1,61739);s['data']['lines'][0]['other_payer_cents']=8137
 cases.append(task('J89-other','Other payer precedes cost sharing',[s])['plan']['case'])
 return cases

def cases():return [compile_case(c) for c in inputs()]

def concurrent_submissions(count=16):
 from concurrent.futures import ThreadPoolExecutor
 from tempfile import TemporaryDirectory
 from pathlib import Path
 from healthcare_quality.benefit_claims import BenefitClaims
 from healthcare_quality.advanced_reference import Oracle
 with TemporaryDirectory(prefix='hql-concurrent-submissions-') as tmp:
  service=BenefitClaims(Path(tmp)/'claims.sqlite');oracle=Oracle();steps=[]
  for n in range(count):steps.append(step('submit','CONCURRENT-'+str(n),n,member_id='M100',plan_id='commercial_ppo',service_date='2026-03-19',lines=[line(30003)]))
  for s in steps:expected=oracle.step(s)
  def execute(s):
   data=deepcopy(s['data']);data['id']=data.pop('claim_id');return service.operate(s['actor'],data,'submit')
  with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(execute,steps))
  last=service.get('customer-m100','CONCURRENT-0')
  assert all(last['current_member_accumulators'][k]==expected['individual_'+k] for k in ('deductible','oop','benefit'))
  assert len(results)==count and all(len(r['ledger'])==0 for r in results)
  return dict(passed=True,submissions=count,unique_claims=len({r['id'] for r in results}),final_accumulators=last['current_member_accumulators'],scope='Identical-amount concurrent submissions compared with independent sequential reference; not arbitrary scheduling proof.')
