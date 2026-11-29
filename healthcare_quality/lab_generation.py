"""Bounded, claim-scoped model predictions. No reference calls before frozen scoring."""
from copy import deepcopy
from types import SimpleNamespace
import json
from jsonschema import Draft202012Validator
from healthcare_quality import deductible_expectations as old
from healthcare_quality.lean_expectations import LIFECYCLE_RULES,LIFECYCLE_ACTION_RULES
from healthcare_quality.expectation_lab import ExpectationLab
from healthcare_quality.compact_expectations import QUOTE_KEYS
from healthcare_quality.advanced_schema import obj,parse_model_json

IMPROVEMENTS='''Before cost sharing, explicitly retain the amount left after nominal deductible. Copay is min(that remaining amount, policy copay). A small positive remainder is still copay; do not skip it and jump to coinsurance. Coinsurance base is what remains AFTER BOTH deductible and copay.
Keep a separate state record for EACH claim_id. Submit creates a new claim at revision1/event1/adjudicated/ledger0, even if earlier claims exist. Payment, revision, history and ledger belong only to the selected claim. Account usage belongs to member_id/family_id/service year, not claim counters. Different members have distinct individual balances even when their family is shared. A read of an older claim keeps its own stored money/history but sees current family accounts.
Subtract prior USED balances from limits. Allocation of a new claim is its after-minus-before usage; reversal/adjustment credits only that allocation. Do not credit other claims. Do not reprice later claims when an earlier allocation is credited.
Return an abstention rather than inventing an answer if this scope cannot be predicted. An abstention is NOT a passing test. No tool, evaluator feedback, reference answer or application response is available. Emit only public calculation worksheets and final JSON, no private deliberation.'''

def schema(plan,step):
 wire=old.answer_schema(plan,step);wire['properties']['quotes']['maxItems']=1
 wire['properties']['observations']['maxItems']=1
 return obj(dict(decision={'enum':['predict','abstain']},reason={'type':'string','maxLength':300},prediction={'anyOf':[wire,{'type':'null'}]}))

def prompt(plan,step,previous=None,profile='scoped'):
 if profile not in ('control','scoped'):raise ValueError('Unknown instruction profile')
 spec=json.loads(old.prompt(plan,step=step,previous=previous or []));prefix=old.selected_steps(spec)
 identities={s['data']['claim_id']:{k:s['data'][k] for k in ('member_id','plan_id','service_date')} for s in prefix if s['action']=='submit'}
 prior=[dict(step_id=s['step_id'],claim_id=s['data']['claim_id'],identity=identities.get(s['data']['claim_id']),own_unverified_prediction=o) for s,o in zip(prefix,previous or [])]
 payload=dict(facts=spec['facts'],input_history=prefix,current_request=prefix[-1],claim_identities=identities,own_previous_predictions=prior)
 rules=old.PRICING_RULES+'\n'+LIFECYCLE_RULES+'\n'+'\n'.join(old.PRICING_ACTION_RULES.values())+'\n'+'\n'.join(LIFECYCLE_ACTION_RULES.values())
 if profile=='scoped':rules+='\n'+IMPROVEMENTS
 return rules+'\nPredict ONLY the requested step. Exactly one quote and one observation if predicting. decision=abstain requires prediction=null; predict requires the complete prediction. Do not return previous observations.\nINPUTS: '+json.dumps(payload,separators=(',',':'))

def protocol(profile='scoped',tasks=None,cohort_data=None):
 from healthcare_quality.lab_scenarios import cohort
 def text(plan,stage='first',original=None,step=None,previous=None):
  if stage!='first' or original is not None:raise ValueError('Only declared original per-step predictions supported')
  return json.dumps(dict(plan=plan,step=step,previous=previous or [],profile=profile))
 selected=deepcopy(cohort_data) if cohort_data is not None else cohort() if tasks is None else dict(version='private-bank-v1',tasks=tasks,request_multiplier=1,target=dict(minimum_unique_fresh=12,first_attempt_percent=80))
 return SimpleNamespace(VERSION='scoped-expectations-1-'+profile,KIND='model_expectations_v88',cohort=lambda:deepcopy(selected),inputs=old.inputs,ANSWER=old.ANSWER,answer_schema=old.answer_schema,parse=old.parse,prompt=text)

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
  except (ValueError,KeyError,TypeError):return dict(text='{}',composition_error='Invalid model envelope')
