"""One fixed campaign, no automatic retries or result-based prompt changes."""
import argparse,json,time
from pathlib import Path
from tools.engineering_study import prepare,run
from tools.reliability_study import save
from healthcare_quality.lab_domains import holdout
from healthcare_quality.ai_schema import digest
from tools.fingerprints import source_hash

def prepare_campaign(seed):
 from healthcare_quality.ollama_provider import CompactExpectationProvider
 provider=CompactExpectationProvider();metadata=provider.status();digests={m['name']:m['digest'] for m in metadata['models']}
 if not all(m in digests for m in ('qwen2.5-coder:3b','qwen3.5:27b')):raise ValueError('Both declared local models must already be installed')
 return dict(source_hash=source_hash(),model_digests=digests,provider_settings=provider.settings,max_calls=56,admission_seconds=1800,bank=prepare(('qwen2.5-coder:3b',),holdout(seed)),paired=prepare(),scope='Private12-input small-model assessment followed by equal-budget two-model development/new-input/repeat/prompt comparison. At most54 planned model calls;56 ceiling reserves explicit analysis capacity, not automatic retries.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--prepare',type=Path);p.add_argument('--seed',type=int);p.add_argument('--plan',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
 if a.prepare:
  if a.seed is None:p.error('Provide an explicit private seed')
  with a.prepare.open('x') as f:json.dump(prepare_campaign(a.seed),f,indent=2)
  print('Sealed campaign, zero inference. Keep inputs private until assessment.');return 0
 if not a.plan or not a.output:p.error('Choose plan and fresh output')
 plan=json.loads(a.plan.read_text());out=a.output
 from healthcare_quality.ollama_provider import CompactExpectationProvider
 provider=CompactExpectationProvider();current={m['name']:m['digest'] for m in provider.status()['models']}
 if current!=plan['model_digests'] or provider.settings!=plan['provider_settings']:raise ValueError('Model digest/settings changed since sealing')
 if out.exists() or plan['source_hash']!=source_hash():raise ValueError('Fresh output and frozen current source required')
 out.mkdir(parents=True);save(out/'plan.json',plan);start=time.monotonic();deadline=start+plan['admission_seconds'];results={}
 for name in ('bank','paired'):
  if results and any(r.get('timeouts') or any(e['outcome'] in ('provider_error','interrupted','preflight_error') for e in r['entries']) for r in results.values()):
   results[name]=dict(not_run=True,reason='Provider uncertainty in preceding study');break
  results[name]=run(plan[name],out/name,Path('.local')/('campaign-'+out.name+'-'+name+'.sqlite'),Path('.local/engineering-exposure.sqlite'),deadline=deadline)
  assert sum(r.get('actual_calls',0) for r in results.values())<=plan['max_calls']
  save(out/'campaign-results.json',dict(source_hash=source_hash(),results=results,elapsed_seconds=time.monotonic()-start,total_calls=sum(r.get('actual_calls',0) for r in results.values()),max_calls=plan['max_calls']))
 return 0
if __name__=='__main__':raise SystemExit(main())
