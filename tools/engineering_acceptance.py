"""Build current-source saved evidence; no inference and no interactive-state mutations."""
import argparse,json,hashlib
from pathlib import Path
from copy import deepcopy
from healthcare_quality.ai_schema import digest
from healthcare_quality.lab_scenarios import cohort,compile_case
from healthcare_quality.lab_domains import input_cases,coverage as domain_coverage,policy_comparison
from healthcare_quality.lab_journeys import cases as journeys,concurrent_submissions
from healthcare_quality.lab_faults import score,reduce_case,completeness
from healthcare_quality.lab_assistant import packet
from healthcare_quality.lab_review import promotion
from healthcare_quality.lab_recovery import exercise
from healthcare_quality.lab_metrics import diagnose,interval
from healthcare_quality.deductible_evaluator import evaluate
from healthcare_quality.advanced_runner import run
from healthcare_quality.reliability_evidence import seal
from tools.fingerprints import ROOT,source_hash
from tools.reliability_study import save

def load_study(folder):
 folder=Path(folder);result=json.loads((folder/'results.json').read_text());plan=json.loads((folder/'plan.json').read_text());records=[];packets=[];eligible=[]
 if result['plan_hash']!=digest(plan) or result['source_hash']!=source_hash():raise ValueError('Changed plan or historical model source; preserve without current credit')
 tasks={t['id']:t for t in plan['cohort']['tasks']}
 for e in result['entries']:
  if not e.get('file'):continue
  if Path(e['file']).name!=e['file']:raise ValueError('Invalid raw evidence path')
  path=folder/e['file'];raw=path.read_bytes()
  if hashlib.sha256(raw).hexdigest()!=e['sha256']:raise ValueError('Changed raw model file')
  r=json.loads(raw)
  if r['protocol']['cohort_hash']!=plan['cohort_hash']:raise ValueError('Model cohort differs from sealed plan')
  if r['protocol']['source_hash']!=source_hash() or diagnose(r)['outcome']!=e['outcome']:raise ValueError('Source/outcome drift')
  p=packet(tasks[e['task']],r);p['task']=e['task']+' / '+e['model']+' / '+e['role']+' / '+e['profile'];packets.append(p);records.append(dict(task=e['task'],packet_id=p['task'],model=e['model'],role=e['role'],profile=e['profile'],outcome=e['outcome'],source_hash=r['protocol']['source_hash'],model_digests=r['protocol']['model_digests'],settings=r['protocol']['provider_settings'],calls=r['rows'][0]['calls'],artifact=str(path.resolve().relative_to(ROOT))))
  if e['role']=='assessment' and e['outcome']=='original_pass':
   gate=evaluate(tasks[e['task']]['plan'],r['rows'][0]['first']['answer'])
   if not gate['eligible']:raise ValueError('Original prediction failed independent recheck')
   eligible+=gate['cases']
 return result,records,packets,eligible,plan

def build(study=None):
 inputs=input_cases();authored=[compile_case(c) for c in inputs]+journeys();executions=[run(authored[n:n+3],'http') for n in range(0,len(authored),3)]
 if any(r['failed'] for r in executions):raise ValueError('Authored HTTP baseline failed')
 fault_result=score(journeys());reductions=[reduce_case(journeys()[0],'AST-294')];results=[];records=[];packets=[];ai=[];all_inputs=deepcopy(inputs)
 if study:
  for folder in sorted(Path(study).iterdir()):
   if folder.is_dir() and (folder/'results.json').exists():
    result,rs,ps,cases,plan=load_study(folder);results.append(dict(name=folder.name,**result));records+=rs;packets+=ps;ai+=cases;all_inputs += [t['plan']['case'] for t in plan['cohort']['tasks']]
 # Keep semantically unique original AI cases; no retry/repaired/reference-authored credit.
 from healthcare_quality.lab_exposure import input_key
 unique={input_key(c):c for c in ai};ai_faults=score(list(unique.values())) if unique else None
 views=domain_coverage()
 for row in views:
  row.update(authored_passed=True,models=[],outcomes=['not_assessed'])
 primary=next((r for r in results if r['name']=='bank'),results[0] if results else {})
 summary=primary.get('assessment',dict(planned=0,assessed=0,passed=0,unique_new_inputs=0,interval=interval(0,0)))
 for r in records:
  plan=next(p for p in packets if p['task']==r['packet_id']);title=r['task']+' / '+r['role']+' / '+r['profile']
  # Model rows are not silently attached to unrelated authored coverage cases.
  views.append(dict(case_id=r['task'],title=title,plans=sorted({v['request']['plan_id'] for v in plan['timeline'] if 'plan_id' in v['request']}),services=sorted({l['service'] for v in plan['timeline'] for l in v['request'].get('lines',[])}),rules=[v['id'] for v in plan['rules']],models=[r['model']],outcomes=[r['outcome']],authored_passed=False))
 verification=ROOT/'artifacts/verification.json';engineering=json.loads(verification.read_text()) if verification.exists() else {};decision=promotion(primary,engineering,[])
 versions=[]
 old=ROOT/'artifacts/v8.7/study/results.json'
 if old.exists():
  data=json.loads(old.read_text());versions.append(dict(version='v8.7',source_hash=data['source_hash'],outcomes=str(data['fresh_passed'])+' passes, incomplete',scope='Historical distinct cohort; not a controlled model comparison'))
 for r in results:versions.append(dict(version='v9.3 / '+r['name'],source_hash=r['source_hash'],outcomes=json.dumps(r['counts']),scope=r['scope']))
 backlog=json.loads((ROOT/'docs/V8.8_V9.3_BACKLOG.json').read_text())
 unique_inputs={c['id']:c for c in all_inputs}
 payload=dict(kind='engineering_command_center',source_hash=source_hash(),coverage=views,input_cases=list(unique_inputs.values()),authored_passed=sum(x['passed'] for x in executions),authored_total=len(authored),http_executions=executions,faults=fault_result,ai_faults=ai_faults,reductions=reductions,concurrency=concurrent_submissions(),recovery=exercise(),policy_comparison=policy_comparison(),model_records=records,packets=packets,studies=results,study_summary=summary,study_complete=bool(results and primary['complete']),versions=versions,promotion=decision,backlog=backlog,source_scope='Exact current source required for new model credit; historical versions displayed separately. No inference on page load or evidence build.')
 return payload

def main():
 p=argparse.ArgumentParser();p.add_argument('--study',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args();payload=build(a.study);save(a.output,seal(payload));print(json.dumps(dict(source_hash=payload['source_hash'],authored_http=payload['authored_passed'],faults=payload['faults']['detected'],total_faults=payload['faults']['total'],model_records=len(payload['model_records']),release_blockers=payload['promotion']['blockers'])))
if __name__=='__main__':main()
