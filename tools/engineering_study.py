"""Sealed model/profile comparisons; exposure is journaled before any request."""
from pathlib import Path
import argparse,json,time,threading,subprocess,hashlib
from collections import Counter
from copy import deepcopy
from healthcare_quality.lab_generation import protocol,ScopedLab
from healthcare_quality.lab_scenarios import cohort
from healthcare_quality.lab_exposure import ExposureJournal
from healthcare_quality.lab_metrics import diagnose,interval
from healthcare_quality.deductible_evaluator import evaluate
from healthcare_quality.ollama_provider import CompactExpectationProvider
from healthcare_quality.ai_schema import digest
from tools.fingerprints import source_hash
from tools.reliability_study import save

MODELS=('qwen2.5-coder:3b','qwen3.5:27b')
def prepare(models=MODELS,bank=None):
 data=cohort()
 if bank is not None:
  if digest(bank.get('inputs',[]))!=bank.get('input_hash'):raise ValueError('Bank input hash mismatch')
  bank=deepcopy(bank);bank['inputs']=bank.get('inputs',[])[:12];bank['input_hash']=digest(bank['inputs'])
  if bank.get('expected_values_present') is not False or len(bank.get('inputs',[]))<12 or digest(bank['inputs'])!=bank['input_hash']:raise ValueError('Sealed input-only bank required')
  if any('expect' in s for c in bank['inputs'] for s in c['steps']):raise ValueError('Expected answers prohibited in bank')
  data=dict(version='private-bank-v1',request_multiplier=1,target=dict(minimum_unique_fresh=12),tasks=[dict(id=c['id'],split='reserved_until_exposed',plan=dict(objective='Predict unseen synthetic inputs',risk='financial',case=c)) for c in bank['inputs'][:12]])
 tasks={t['id']:t for t in data['tasks']};trials=[]
 for model in models:
  for id,role in ([(id,'assessment') for id in tasks] if bank is not None else [('D88-copay','development'),('D88-family','development'),('D88-adjust','development'),('D88-appeal','development'),('H88-copay','assessment'),('H88-family','assessment'),('H88-copay','repeat')]):trials.append(dict(model=model,profile='scoped',task=id,role=role))
  if bank is None:trials.append(dict(model=model,profile='control',task='D88-copay',role='prompt_comparison'))
 return dict(kind='sealed-v88-v93-study',source_hash=source_hash(),code_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),cohort_hash=digest(data),cohort=data,bank=bank,trials=trials,inputs={id:t['plan'] for id,t in tasks.items()},max_calls=48,case_seconds=300,admission_seconds=1800,retries=0,resumes=0,repairs=0,selection_scope='Original per-step joint predictions. Both models receive identical per-case time/step/token limits; prompt control differs only by the additional instruction block. Historical development and repeats are excluded from new-input assessment.')

def summary(plan,entries,elapsed):
 selected=[e for e in entries if e['role']=='assessment'];passing=sum(e['outcome']=='original_pass' for e in selected);assessed=sum(e['outcome'] in ('original_pass','incorrect_values','invalid_output','abstained') for e in selected);counts=Counter(e['outcome'] for e in entries)
 by_model={}
 for model in dict.fromkeys(t['model'] for t in plan['trials']):
  rows=[e for e in selected if e['model']==model];n=sum(e['outcome']=='original_pass' for e in rows);by_model[model]=dict(planned=len(rows),assessed=sum(e['outcome'] in ('original_pass','incorrect_values','invalid_output','abstained') for e in rows),passed=n,interval=interval(n,len(rows)) if all(e['outcome'] in ('original_pass','incorrect_values','invalid_output','abstained') for e in rows) else interval(0,0))
 repeats=[];controls=[]
 for e in entries:
  if e['role']=='repeat':
   first=next(x for x in entries if x['model']==e['model'] and x['task']==e['task'] and x['role']=='assessment');repeats.append(dict(model=e['model'],task=e['task'],both_passed=first['outcome']==e['outcome']=='original_pass',same_answer_hash=bool(e.get('answer_hash')) and e.get('answer_hash')==first.get('answer_hash')))
  if e['role']=='prompt_comparison':
   first=next(x for x in entries if x['model']==e['model'] and x['task']==e['task'] and x['role']=='development');controls.append(dict(model=e['model'],task=e['task'],scoped=first['outcome'],control=e['outcome'],same_schema_and_budget=True))
 return dict(source_hash=plan['source_hash'],plan_hash=digest(plan),entries=entries,assessment=dict(planned=len(selected),assessed=assessed,passed=passing,unique_new_inputs=len({e.get('exposure',{}).get('input_hash') for e in selected if e.get('exposure',{}).get('first_local_exposure')}),interval=interval(passing,len(selected)) if assessed==len(selected) else interval(0,0)),by_model=by_model,repeats=repeats,prompt_comparisons=controls,counts=dict(counts),timeouts=counts['timeout'],actual_calls=sum(e.get('calls',0) for e in entries),elapsed_seconds=round(elapsed,2),repaired=0,complete=assessed==len(selected),qualified=False,scope='Tiny paired assessment; model groups/co-dependent inputs are not an independent large sample. Explicit abstentions and all unattempted trials remain visible. No automatic qualification.')

def run(plan,output,state,journal_path,provider=None,clock=time.monotonic,deadline=None):
 if plan!=prepare(tuple(dict.fromkeys(t['model'] for t in plan['trials'])),plan.get('bank')):raise ValueError('Plan/source/cohort changed')
 output=Path(output);state=Path(state)
 if output.exists() or state.exists() or any(state.with_name(state.stem+'-'+p+state.suffix).exists() for p in ('control','scoped')):raise ValueError('Fresh study and state paths required; no overwrite/resume')
 output.mkdir(parents=True);save(output/'plan.json',plan);journal=ExposureJournal(journal_path);journal.seed_history();provider=provider or CompactExpectationProvider();lock=threading.BoundedSemaphore(1);labs={p:ScopedLab(state.with_name(state.stem+'-'+p+state.suffix),provider,lock,protocol=protocol(p,cohort_data=plan['cohort']),evaluator=evaluate) for p in ('control','scoped')};start=clock();entries=[];stop=None;identities={}
 for n,t in enumerate(plan['trials']):
  e=dict(t)
  if not stop and deadline is not None and deadline-clock()<plan['case_seconds']+5:stop='Campaign wall-clock budget exhausted'
  if not stop and source_hash()!=plan['source_hash']:stop='Source changed'
  if not stop and plan['admission_seconds']-(clock()-start)<plan['case_seconds']+5:stop='Insufficient full case admission budget'
  required=len(plan['inputs'][t['task']]['case']['steps'])
  if not stop and sum(e.get('calls',0) for e in entries)+required>plan['max_calls']:stop='Declared request budget exhausted'
  if stop:e.update(outcome='not_run',reason=stop)
  else:
   exposure=journal.reserve(plan['inputs'][t['task']]['case'],str(output),dict(model=t['model'],role=t['role']));e['exposure']=exposure
   try:
    r=labs[t['profile']].start(dict(models=[t['model']],tasks=[t['task']],repeats=1,strategy='stepwise',self_review=False),max_seconds=plan['case_seconds']);d=diagnose(r);filename=str(n).zfill(2)+'-'+t['task']+'.json';save(output/filename,r);calls=r['rows'][0]['calls'];identity=digest({k:r['protocol'][k] for k in ('model_digests','provider_settings','provider_profile')});old=identities.setdefault(t['model'],identity)
    e.update(outcome=d['outcome'],calls=len(calls),file=filename,sha256=hashlib.sha256((output/filename).read_bytes()).hexdigest(),answer_hash=d['answer_hash'],diagnosis=d,provider_seconds=sum(c.get('response',{}).get('latency_ms',0) or 0 for c in calls)/1000)
    if old!=identity:stop='Model digest/settings drift';e['outcome']='protocol_changed'
    if r['state']!='completed' or any(c['phase'] in ('provider_error','interrupted','request_running') for c in calls):stop='Uncertain provider state; no further calls'
   except Exception as error:e.update(outcome='preflight_error',reason=type(error).__name__);stop='Admission failure; no further calls'
  entries.append(e);save(output/'results.json',summary(plan,entries,clock()-start))
 return summary(plan,entries,clock()-start)

def main():
 p=argparse.ArgumentParser();p.add_argument('--prepare',type=Path);p.add_argument('--bank',type=Path);p.add_argument('--models',nargs='+',choices=MODELS,default=list(MODELS));p.add_argument('--plan',type=Path);p.add_argument('--output',type=Path);p.add_argument('--state',type=Path);p.add_argument('--journal',type=Path,default=Path('.local/engineering-exposure.sqlite'));a=p.parse_args()
 if a.prepare:
  with a.prepare.open('x') as f:json.dump(prepare(tuple(a.models),json.loads(a.bank.read_text()) if a.bank else None),f,indent=2)
  print('Sealed input-only plan. No inference.');return 0
 if not all((a.plan,a.output,a.state)):p.error('Provide --prepare or plan/output/state')
 result=run(json.loads(a.plan.read_text()),a.output,a.state,a.journal);print(json.dumps(result,indent=2));return 0 if all(e['outcome']=='original_pass' for e in result['entries']) else 1
if __name__=='__main__':raise SystemExit(main())
