"""Grounded optional assistant; input design review never receives numerical answers."""
import json
from copy import deepcopy
from healthcare_quality.advanced_schema import SUCCESS_FIELDS,obj,parse_model_json
from healthcare_quality.ai_schema import digest
from healthcare_quality.benefits import FACTS
from jsonschema import Draft202012Validator
RULES={r['id']:r['contract'] for r in FACTS['rules']}
CATEGORIES=('arithmetic','policy_selection','claim_state','account_usage','ledger','worksheet','infrastructure','unknown')
EXPLAIN=obj(dict(hypotheses={'type':'array','minItems':1,'maxItems':4,'items':obj(dict(category={'enum':list(CATEGORIES)},statement={'type':'string','minLength':5,'maxLength':1000},evidence_ids={'type':'array','minItems':1,'items':{'type':'string'}}))},uncertainty={'type':'string','minLength':5,'maxLength':1000}))
GAPS=obj(dict(suggestions={'type':'array','minItems':1,'maxItems':6,'items':obj(dict(condition={'type':'string','minLength':5,'maxLength':500},rule_id={'enum':list(RULES)},assertions={'type':'array','minItems':1,'uniqueItems':True,'items':{'enum':list(SUCCESS_FIELDS)}},rationale={'type':'string','minLength':5,'maxLength':500}))}))

def packet(task,record):
 from healthcare_quality.advanced_reference import Oracle
 from healthcare_quality.lab_metrics import diagnose
 oracle=Oracle();timeline=[];facts=[];answer=record['rows'][0].get('first',{}).get('answer',{});observations=answer.get('observations',[])
 for n,s in enumerate(task['plan']['case']['steps'],1):
  ref=oracle.step(s);model=observations[n-1].get('expect',{}) if len(observations)>=n else {};diffs=[dict(field=k,predicted=model.get(k),reference=v,observed_application=None) for k,v in ref.items() if model.get(k)!=v]
  timeline.append(dict(step=n,claim_id=s['data']['claim_id'],action=s['action'],reference=ref,model=model,request=s['data']))
  for d in diffs:facts.append(dict(id='F'+str(len(facts)+1),step=n,claim_id=s['data']['claim_id'],**d))
 diagnosis=diagnose(record)
 if not facts:facts=[dict(id='F1',kind='summary',outcome=diagnosis['outcome'])]
 return dict(task=task['id'],facts=facts,timeline=timeline,rules=[dict(id=k,contract=RULES[k]) for k in task['plan']['case']['rule_ids']],diagnosis=diagnosis,model_calls=record['rows'][0]['calls'],label='Post-freeze investigation; reference values never supplied to original generation. Application observation is null unless actually executed.')

def design_review(case):
 steps=case['steps'];actions={s['action'] for s in steps};rules=case['rule_ids'];warnings=[]
 if not any(s['action']=='read' for s in steps) and actions-{'submit'}:warnings.append('Add readback after mutations to expose stored state.')
 if 'reverse' in actions and not any(s['action']=='submit' for s in steps[1:]):warnings.append('Consider another claim to check original-allocation isolation.')
 return dict(input_hash=digest(case),steps=len(steps),estimated_calls=len(steps),required_assertions=list(SUCCESS_FIELDS),rule_ids=rules,warnings=warnings,expected_values_supplied=False,scope='Structural review before inference; not evidence that generated expected values will be correct.')

def context(mode,data):
 if mode=='explain':return dict(schema=EXPLAIN,context={k:data[k] for k in ('facts','timeline','rules','diagnosis') if k in data},instruction='Explain only supplied facts as hypotheses, cite supplied F identifiers, and distinguish error categories. Do not invent file citations or proven root causes. No code or fixes.')
 if mode in ('gap','design'):
  # Whitelist facts; never forward an arbitrary caller's numerical expected answers.
  case=deepcopy(data.get('input_case'))
  if case:
   case={k:case[k] for k in ('id','title','rule_ids','rationale','assumptions','steps') if k in case}
   case['steps']=[{k:s[k] for k in ('action','actor','data')} for s in case['steps']]
  clean=dict(rules=RULES,coverage=[{k:r[k] for k in ('case_id','title','plans','services','rules','actions','outcomes') if k in r} for r in data.get('coverage',[])],input_case=case,required_assertions=list(SUCCESS_FIELDS))
  return dict(schema=GAPS,context=clean,instruction='Suggest test conditions and assertions grounded in supplied synthetic rules. Do not supply numerical expected values, executable code, approval or execution.')
 raise ValueError('Unknown assistant mode')

def assess(mode,answer,data):
 spec=context(mode,data);Draft202012Validator(spec['schema']).validate(answer)
 if mode=='explain':
  ids={f['id'] for f in data['facts']};unknown=sorted({i for h in answer['hypotheses'] for i in h['evidence_ids'] if i not in ids});categories=set(data.get('diagnosis',{}).get('categories',[]))|{'unknown','infrastructure'}
  return dict(accepted=not unknown and all(h['category'] in categories for h in answer['hypotheses']),unknown_citations=unknown,scope='Citation existence and category support only; natural-language truth is not independently proven.')
 return dict(accepted=True,scope='Schema, known rule IDs and assertion names checked; suggestion quality still requires engineering review.')

def request(provider,model,mode,data):
 spec=context(mode,data);prompt=spec['instruction']+'\nEVIDENCE: '+json.dumps(spec['context'],sort_keys=True);raw=provider.generate(model,prompt,spec['schema'])
 try:answer=parse_model_json(raw['text']);rubric=assess(mode,answer,data)
 except Exception as e:answer=None;rubric=dict(accepted=False,error=type(e).__name__)
 return dict(raw=raw,prompt=prompt,answer=answer,rubric=rubric,automatic_fix=False,automatic_approval=False,automatic_execution=False)
