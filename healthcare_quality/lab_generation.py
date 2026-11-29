"""Bounded, claim-scoped model predictions. No reference calls before frozen scoring."""
from copy import deepcopy
from types import SimpleNamespace
import json
from jsonschema import Draft202012Validator,ValidationError
from healthcare_quality import deductible_expectations as old
from healthcare_quality.lean_expectations import LIFECYCLE_RULES,LIFECYCLE_ACTION_RULES
from healthcare_quality.expectation_lab import ExpectationLab
from healthcare_quality.compact_expectations import QUOTE_KEYS
from healthcare_quality.advanced_schema import obj,parse_model_json

IMPROVEMENTS='''Before cost sharing, explicitly retain the amount left after nominal deductible. Copay is min(that remaining amount, policy copay). A small positive remainder is still copay; do not skip it and jump to coinsurance. Coinsurance base is what remains AFTER BOTH deductible and copay.
Keep a separate state record for EACH claim_id. Submit creates a new claim at revision1/event1/adjudicated/ledger0, even if earlier claims exist. Payment, revision, history and ledger belong only to the selected claim. Account usage belongs to member_id/family_id/service year, not claim counters. Different members have distinct individual balances even when their family is shared. A read of an older claim keeps its own stored money/history but sees current family accounts.
Subtract prior USED balances from limits. Allocation of a new claim is its after-minus-before usage; reversal/adjustment credits only that allocation. Do not credit other claims. Do not reprice later claims when an earlier allocation is credited.
Attempt the prediction using the supplied facts. Abstain only for genuine inability; do not invent missing facts. An abstention is NOT a passing test. No tool, evaluator feedback, reference answer or application response is available. Emit only public calculation worksheets and final JSON, no private deliberation.'''

def schema(plan,step):
 wire=old.answer_schema(plan,step);wire['properties']['quotes']['maxItems']=1
 wire['properties']['observations']['maxItems']=1
 result=obj(dict(decision={'enum':['predict','abstain']},reason={'type':'string','maxLength':300,'enum':['','missing_input','contradictory_facts','unsupported_operation','calculation_uncertainty']},prediction={'anyOf':[wire,{'type':'null'}]}))
 result['oneOf']=[{'properties':{'decision':{'const':'predict'},'reason':{'const':''},'prediction':{'type':'object'}}},{'properties':{'decision':{'const':'abstain'},'reason':{'minLength':1},'prediction':{'type':'null'}}}]
 return result

def prompt(plan,step,previous=None,profile='scoped'):
 if profile not in ('control','scoped'):raise ValueError('Unknown instruction profile')
 spec=json.loads(old.prompt(plan,step=step,previous=previous or []));prefix=old.selected_steps(spec)
 identities={s['data']['claim_id']:{k:s['data'][k] for k in ('member_id','plan_id','service_date')} for s in prefix if s['action']=='submit'}
 prior=[dict(step_id=s['step_id'],claim_id=s['data']['claim_id'],identity=identities.get(s['data']['claim_id']),own_unverified_prediction=o) for s,o in zip(prefix,previous or [])]
 payload=dict(facts=spec['facts'],input_history=prefix,current_request=prefix[-1],claim_identities=identities,own_previous_predictions=prior)
 # Copy relevant RAW facts only. Policy selection and all arithmetic remain model work.
 relevant_plans={v['plan_id'] for v in identities.values()}
 facts=deepcopy(spec['facts']);facts['plans']=[p for p in facts['plans'] if p['id'] in relevant_plans]
 payload['facts']=facts
 current=prefix[-1];action=current['action']
 rules="""Predict one synthetic claim operation from the COMPLETE supplied facts. This is an arithmetic/state prediction task, not a request for real insurance advice. All accounts initially have zero USED balances per member/family/service year; later usage comes only from your own prior predictions. No calculator, reference answer or application response is supplied.
The policies are half-open intervals: start <= service_date < end. A date inside that interval is covered by that policy. Select the matching policy; do not treat an inside date as outside. Plan services/network/authorization/formulary decide coverage; missing boolean flags mean TRUE. Rejected coverage is an ordinary prediction, NOT grounds to abstain.
Money is integer cents. eligible=allowed-other_payer. Before EACH line: remaining deductible=max(0,limit-used), separately for individual/family. COVERED: nominal deductible=min(eligible,both remaining deductibles); copay=min(eligible-nominal deductible,policy copay); base=eligible-nominal deductible-copay; preliminary payer=(base*payer_bps)//10000. Member before caps=eligible-preliminary payer. Cap member at both remaining OOP limits. Payer after OOP=eligible-capped member. Payout=min(payer after OOP,remaining individual annual benefit). Noncovered=eligible-member-payout. Increment BOTH individual/family USED deductible by min(nominal deductible,member), OOP by member, benefit by payout.
REJECTED: all cost-sharing worksheet amounts and payout/member are zero, noncovered=eligible, accounts unchanged. Still report actual remaining limits before that line. partial means covered AND rejected lines together. Account values in quote.values are cumulative USED, never limits. Sum line money into claim totals. Quote.calculation describes pricing-action worksheets, not private reasoning.
Keep state/revision/events/ledger separately per claim_id. A new submit is201/adjudicated/revision1/events1/ledger0/count0, even after other claims. Account usage is per member/family/year, not per claim. Read old claim money/history unchanged but return CURRENT account balances. Every successful nonreplayed mutation increments that claim revision/events once. Pay adds payout/count1 even if payout zero. Read/appeal have zero ledger delta. Exact replay returns the original snapshot; no new events or payment. Ledger worksheet records stored before/delta/after.
No prose explanation: for predict, reason MUST be the empty string. Public numerical worksheets are the explanation. Attempt the complete prediction when inputs are supplied, even if arithmetic is difficult. Abstain only for an identifiable missing/contradictory fact, unsupported operation, or genuine inability to calculate; use a short reason CODE, never invent a missing fact. Ordinary policy exclusion, unknown real-world insurance, and absence of tools are not missing input here."""
 action_rules={
  'pay':'Pay: status200, paid, quote/accounts unchanged, ledger+payout/count+1.',
  'read':'Read: status200; this claim counters/money/ledger unchanged; current member/family accounts may reflect other claims.',
  'appeal':'Appeal: status200, appealed, no pricing or ledger change.',
  'adjust':'Adjust while paid: credit ONLY original allocation, then reprice replacement lines. Remain paid. Credit old payout and debit new payout: ledger_count+2.',
  'reverse':'Reverse paid claim: credit ONLY original allocation, keep original claim payout/member money, return reduced current USED balances. State reversed, ledger delta=-original payout/count+1.',
  'resolve':'Resolve appealed claim: credit ONLY original allocation, reprice corrected lines under ORIGINAL plan/date. Return adjudicated, no ledger change.'}
 rules+='\n'+action_rules.get(action,'Submit reserves the new allocation immediately; adjudication is not payment.')
 if profile=='scoped':rules+='\n'+IMPROVEMENTS
 return 'IMMUTABLE INPUT FACTS AND OWN PRIOR PREDICTIONS:\n'+json.dumps(payload,separators=(',',':'))+'\nTASK RULES:\n'+rules+'\nReturn ONLY the requested step. Exactly one quote and one observation if predicting. Do not repeat previous observations. Current step: '+current['step_id']

def protocol(profile='scoped',tasks=None,cohort_data=None):
 from healthcare_quality.lab_scenarios import cohort
 def text(plan,stage='first',original=None,step=None,previous=None):
  if stage!='first' or original is not None:raise ValueError('Only declared original per-step predictions supported')
  return json.dumps(dict(plan=plan,step=step,previous=previous or [],profile=profile))
 selected=deepcopy(cohort_data) if cohort_data is not None else cohort() if tasks is None else dict(version='private-bank-v1',tasks=tasks,request_multiplier=1,target=dict(minimum_unique_fresh=12,first_attempt_percent=80))
 return SimpleNamespace(VERSION='scoped-expectations-2-'+profile,KIND='model_expectations_v88',cohort=lambda:deepcopy(selected),inputs=old.inputs,ANSWER=old.ANSWER,answer_schema=old.answer_schema,parse=old.parse,prompt=text)

class ScopedLab(ExpectationLab):
 def _call(self,r,row,stage,text,token,unused_schema):
  spec=json.loads(text);plan=spec['plan'];step=spec['step'];wire_schema=schema(plan,step)
  prefix=old.selected_steps(json.loads(old.prompt(plan,step=step)));current=prefix[-1];previous=spec['previous'];reuse=bool(previous and len(prefix)>1 and current['action'] in ('pay','read','appeal') and prefix[-2]['data']['claim_id']==current['data']['claim_id'])
  own_quote=None
  if reuse:
   prior=previous[-1];own_quote=dict(quote_id='Q01',calculation=deepcopy(prior['calculation']),values={k:prior['expect'][k] for k in QUOTE_KEYS})
   del wire_schema['properties']['prediction']['anyOf'][0]['properties']['quotes'];wire_schema['properties']['prediction']['anyOf'][0]['required'].remove('quotes')
   wire_schema['properties']['prediction']['anyOf'][0]['properties']['observations']['items']['properties']['quote_id']={'const':'Q01'}
  instruction=prompt(plan,step,spec['previous'],spec['profile'])
  if reuse:instruction=instruction.replace('Exactly one quote and one observation if predicting.','One observation and no quotes inside prediction; reference Q01.')
  if reuse:instruction+='\nUNCHANGED FINANCIAL SNAPSHOT: return observations only inside prediction, referencing Q01. The server will copy this exact previous MODEL quote, without arithmetic or external answers: '+json.dumps(own_quote,separators=(',',':'))
  response=ExpectationLab._call(self,r,row,stage,instruction,token,wire_schema,generation_metadata=dict(phase='lifecycle_reuse' if reuse else 'joint_step',step=step,claim_id=next(s['data']['claim_id'] for s in old.inputs(plan)['steps'] if s['step_id']==step),profile=spec['profile']))
  if response is None:return None
  try:
   answer=parse_model_json(response['text']);Draft202012Validator(wire_schema).validate(answer)
   if answer['decision']=='abstain':
    if answer['prediction'] is not None:raise ValueError('Abstention contains prediction')
    return dict(text='{}',abstained=True)
   if answer['prediction'] is None:raise ValueError('Prediction missing')
   if reuse:answer['prediction']['quotes']=[own_quote]
   return dict(text=json.dumps(answer['prediction']),composition='Exact model-authored prediction; only unchanged previous model snapshots may be copied, no arithmetic repair')
  except (ValidationError,ValueError,KeyError,TypeError) as error:
   # Transport completed; retain the literal response and classify rejection without aborting the study.
   call=row['calls'][-1];call['validation']=dict(valid=False,error_type=type(error).__name__,message=str(error)[:700],path=list(error.absolute_path) if isinstance(error,ValidationError) else [])
   self._save(r,token)
   return dict(text='{}',composition_error='Invalid model envelope')
