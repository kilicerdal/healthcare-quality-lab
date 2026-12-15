"""Post-freeze diagnostics. Classification and consistency checks never repair values."""
import math,json

def interval(passed,total):
 if total==0:return dict(lower=None,upper=None,n=0,method='Wilson95')
 z=1.959963984540054;p=passed/total;den=1+z*z/total;middle=(p+z*z/(2*total))/den;radius=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/den
 return dict(lower=max(0,middle-radius),upper=min(1,middle+radius),n=total,method='Wilson95; independent-trial assumption may not hold for repeated model inputs')

def consistency(answer):
 issues=[]
 def issue(step,field,kind):issues.append(dict(step=step,field=field,kind=kind))
 if answer is None:return issues
 if not isinstance(answer,dict) or not isinstance(answer.get('observations',[]),list):return [dict(step=0,field='observations',kind='invalid_shape')]
 for index,o in enumerate(answer.get('observations',[]),1):
  if not isinstance(o,dict):issue(index,'observation','invalid_shape');continue
  e=o.get('expect',{});lines=o.get('calculation',[]);ledger=o.get('ledger_calculation',{})
  if not isinstance(e,dict) or not isinstance(lines,list) or not isinstance(ledger,dict):issue(index,'observation','invalid_shape');continue
  for key,value in e.items():
   if (key in ('payout_cents','member_cents','noncovered_cents','other_payer_cents','ledger_count') or key.startswith(('individual_','family_'))) and (type(value) is not int or value<0):issue(index,key,'invalid_money')
  for key in ('payout_cents','member_cents','noncovered_cents'):
   if lines and all(isinstance(x,dict) and type(x.get(key)) is int for x in lines) and sum(x[key] for x in lines)!=e.get(key):issue(index,key,'line_total_contradiction')
  for line in lines:
   if not isinstance(line,dict):issue(index,'calculation','invalid_shape');continue
   money={k:v for k,v in line.items() if k.endswith('_cents')}
   if any(type(v) is not int or v<0 for v in money.values()):issue(index,'calculation','invalid_money');continue
   def has(*keys):return all(k in money for k in keys)
   if has('eligible_cents','payout_cents','member_cents','noncovered_cents') and line['eligible_cents']!=sum(line[k] for k in ('payout_cents','member_cents','noncovered_cents')):issue(index,'eligible_cents','money_conservation')
   if line.get('coverage_decision')=='rejected':
    zero=('nominal_deductible_cents','copay_cents','coinsurance_base_cents','payer_before_caps_cents','member_before_oop_cents','capped_member_cents','payer_after_oop_cents','member_cents','payout_cents')
    if any(line.get(k,0)!=0 for k in zero) or has('eligible_cents','noncovered_cents') and line['noncovered_cents']!=line['eligible_cents']:issue(index,'coverage_decision','rejected_cost_sharing')
   else:
    if has('nominal_deductible_cents','eligible_cents','individual_deductible_remaining_cents','family_deductible_remaining_cents') and line['nominal_deductible_cents']>min(line[k] for k in ('eligible_cents','individual_deductible_remaining_cents','family_deductible_remaining_cents')):issue(index,'nominal_deductible_cents','deductible_bound')
    if has('nominal_deductible_cents','copay_cents','coinsurance_base_cents','eligible_cents') and sum(line[k] for k in ('nominal_deductible_cents','copay_cents','coinsurance_base_cents'))!=line['eligible_cents']:issue(index,'coinsurance_base_cents','cost_sharing_contradiction')
    if has('capped_member_cents','member_before_oop_cents','individual_oop_remaining_cents','family_oop_remaining_cents') and line['capped_member_cents']!=min(line[k] for k in ('member_before_oop_cents','individual_oop_remaining_cents','family_oop_remaining_cents')):issue(index,'capped_member_cents','oop_cap')
    if has('member_cents','capped_member_cents') and line['member_cents']!=line['capped_member_cents']:issue(index,'member_cents','oop_allocation')
    if has('payer_after_oop_cents','eligible_cents','member_cents') and line['payer_after_oop_cents']!=line['eligible_cents']-line['member_cents']:issue(index,'payer_after_oop_cents','payer_allocation')
    if has('payout_cents','payer_after_oop_cents','annual_benefit_remaining_cents') and line['payout_cents']!=min(line['payer_after_oop_cents'],line['annual_benefit_remaining_cents']):issue(index,'payout_cents','benefit_cap')
  if ledger:
   keys=('ledger_before_cents','ledger_delta_cents','ledger_after_cents')
   if any(type(ledger.get(k)) is not int for k in keys):issue(index,'ledger','invalid_money')
   else:
    if ledger[keys[0]]+ledger[keys[1]]!=ledger[keys[2]]:issue(index,'ledger','ledger_contradiction')
    if 'ledger_cents' in e and ledger[keys[2]]!=e['ledger_cents']:issue(index,'ledger_cents','ledger_snapshot_contradiction')
 return issues


def parts(record):
 if not isinstance(record,dict) or not isinstance(record.get('rows'),list) or not record['rows'] or not isinstance(record['rows'][0],dict):return None
 row=record['rows'][0];first=row.get('first',{});calls=row.get('calls')
 if not isinstance(first,dict) or not isinstance(first.get('assessment',{}),dict) or not isinstance(calls,list) or any(not isinstance(c,dict) for c in calls):return None
 return row,first,first.get('assessment',{}),calls


def classify(record):
 parsed=parts(record)
 if parsed is None:return 'invalid_output'
 row,first,a,calls=parsed
 if record.get('resumed') or record.get('repaired') or record.get('retry_of'):return 'nonoriginal'
 if any(isinstance(c.get('validation'),dict) and c['validation'].get('valid') is False for c in calls):return 'invalid_output'
 if record.get('stop_reason')=='time_budget' or any('timeout' in str(c.get('error','')).lower() for c in calls):return 'timeout'
 if any(c.get('phase')=='provider_error' for c in calls):return 'provider_error'
 if record.get('state')!='completed':return 'interrupted'
 for c in calls:
  response=c.get('response',{})
  if not isinstance(response,dict):return 'invalid_output'
  try:envelope=json.loads(response.get('text','{}'))
  except (ValueError,TypeError,RecursionError):return 'invalid_output'
  if not isinstance(envelope,dict):return 'invalid_output'
  if 'decision' in envelope:
   if envelope['decision']=='abstain':return 'abstained' if envelope.get('prediction') is None else 'invalid_output'
   if envelope['decision']!='predict' or not isinstance(envelope.get('prediction'),dict):return 'invalid_output'
 answer=first.get('answer',{})
 if not isinstance(answer,dict) or not isinstance(answer.get('observations',[]),list):return 'invalid_output'
 if a.get('eligible') and not consistency(answer) and len(calls)==len(answer.get('observations',[])) and bool(calls) and all(isinstance(c.get('generation'),dict) and c['generation'].get('phase') in ('joint_step','lifecycle_reuse') and c.get('phase')=='response_frozen' and not c.get('response',{}).get('reused_frozen_model_response') for c in calls):return 'original_pass'
 if first.get('error') or not a.get('schema_valid'):return 'invalid_output'
 return 'incorrect_values'


def diagnose(record):
 parsed=parts(record)
 if parsed is None:return dict(outcome='invalid_output',categories=['infrastructure'],internal_consistency=[],answer_hash=None,expected_values_changed=0)
 row,first,a,calls=parsed;issues=consistency(first.get('answer'));categories=set()
 references=a.get('assessment',{})
 references=references.get('reference',[]) if isinstance(references,dict) else []
 if isinstance(references,list):
  for c in references:
   for s in (c.get('steps') or []) if isinstance(c,dict) and isinstance(c.get('steps',[]),list) else []:
    for d in (s.get('mismatches') or []) if isinstance(s,dict) and isinstance(s.get('mismatches',[]),list) else []:
     if not isinstance(d,dict):continue
     f=str(d.get('field',''));categories.add('policy_selection' if f=='policy_id' else 'claim_state' if f in ('state','revision','event_count','status') else 'ledger' if f.startswith('ledger') else 'account_usage' if f.startswith(('individual','family')) else 'arithmetic')
 if a.get('worksheet_mismatches') or issues:categories.add('worksheet')
 return dict(outcome=classify(record),categories=sorted(categories),internal_consistency=issues,answer_hash=a.get('answer_hash'),expected_values_changed=0)
