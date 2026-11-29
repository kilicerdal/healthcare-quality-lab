"""Post-freeze diagnostics. Classification and consistency checks never repair values."""
import math,json
from collections import Counter
from healthcare_quality.ai_schema import digest

def interval(passed,total):
 if total==0:return dict(lower=None,upper=None,n=0,method='Wilson95')
 z=1.959963984540054;p=passed/total;den=1+z*z/total;middle=(p+z*z/(2*total))/den;radius=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/den
 return dict(lower=max(0,middle-radius),upper=min(1,middle+radius),n=total,method='Wilson95; independent-trial assumption may not hold for repeated model inputs')

def consistency(answer):
 issues=[]
 for index,o in enumerate((answer or {}).get('observations',[]),1):
  e=o.get('expect',{});lines=o.get('calculation',[])
  for key in ('payout_cents','member_cents','noncovered_cents'):
   if lines and sum(x.get(key,0) for x in lines)!=e.get(key):issues.append(dict(step=index,field=key,kind='line_total_contradiction'))
  for line in lines:
   if line.get('eligible_cents')!=sum(line.get(k,0) for k in ('payout_cents','member_cents','noncovered_cents')):issues.append(dict(step=index,field='eligible_cents',kind='money_conservation'))
  ledger=o.get('ledger_calculation',{})
  if ledger and ledger.get('ledger_before_cents',0)+ledger.get('ledger_delta_cents',0)!=ledger.get('ledger_after_cents'):issues.append(dict(step=index,field='ledger',kind='ledger_contradiction'))
 return issues

def classify(record):
 row=record['rows'][0];a=row.get('first',{}).get('assessment',{});calls=row['calls']
 if record.get('resumed') or record.get('repaired') or record.get('retry_of'):return 'nonoriginal'
 if any(c.get('validation',{}).get('valid') is False for c in calls):return 'invalid_output'
 for c in calls:
  try:
   envelope=json.loads(c.get('response',{}).get('text','{}'))
   if envelope.get('decision')=='abstain' and envelope.get('prediction') is None:return 'abstained'
  except (ValueError,TypeError):pass
 if record.get('stop_reason')=='time_budget' or any('timeout' in c.get('error','').lower() for c in calls):return 'timeout'
 if any(c['phase']=='provider_error' for c in calls):return 'provider_error'
 if record['state']!='completed':return 'interrupted'
 if a.get('eligible') and len(calls)==len(row.get('first',{}).get('answer',{}).get('observations',[])) and bool(calls) and all(c.get('generation',{}).get('phase') in ('joint_step','lifecycle_reuse') and c['phase']=='response_frozen' and not c.get('response',{}).get('reused_frozen_model_response') for c in calls):return 'original_pass'
 if row.get('first',{}).get('error') or not a.get('schema_valid'):return 'invalid_output'
 return 'incorrect_values'

def diagnose(record):
 row=record['rows'][0];a=row.get('first',{}).get('assessment',{});issues=consistency(row.get('first',{}).get('answer'));categories=set()
 for c in a.get('assessment',{}).get('reference',[]):
  for s in c['steps']:
   for d in s['mismatches']:
    f=d['field'];categories.add('policy_selection' if f=='policy_id' else 'claim_state' if f in ('state','revision','event_count','status') else 'ledger' if f.startswith('ledger') else 'account_usage' if f.startswith(('individual','family')) else 'arithmetic')
 for m in a.get('worksheet_mismatches',[]):categories.add('worksheet')
 return dict(outcome=classify(record),categories=sorted(categories),internal_consistency=issues,answer_hash=a.get('answer_hash'),expected_values_changed=0)
