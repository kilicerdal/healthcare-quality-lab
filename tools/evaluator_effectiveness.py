"""Post-freeze evaluator fault controls. All inputs are authored offline, never AI credit."""
from copy import deepcopy
from pathlib import Path
import argparse,json
from healthcare_quality.advanced_reference import Oracle
from healthcare_quality.compact_evaluator import worksheets,ledger_states
from healthcare_quality.deductible_evaluator import worksheets as extras,evaluate
from healthcare_quality.lab_scenarios import cohort
from tools.fingerprints import source_hash
from tools.reliability_study import save


def authored_answer(plan):
    oracle=Oracle();pricing=worksheets(plan);additional=extras(plan);ledger=ledger_states(plan);rows=[]
    for i,step in enumerate(plan['case']['steps']):
        lines=deepcopy(pricing[i])
        for line,extra in zip(lines,additional[i]):line.update(extra)
        rows.append(dict(step_id='S'+str(i+1).zfill(2),expect=oracle.step(step),calculation=lines,ledger_calculation=ledger[i]))
    return dict(observations=rows)


def benchmark():
    controls=[];baselines=[]
    for task in cohort()['tasks']:
        plan=task['plan'];answer=authored_answer(plan);before=deepcopy(answer)
        base=evaluate(plan,answer);baselines.append(dict(task=task['id'],eligible=base['eligible']))
        changes=[('observation.'+k,lambda a,k=k:a['observations'][0]['expect'].__setitem__(k,a['observations'][0]['expect'][k]+1)) for k in ('payout_cents','member_cents','individual_deductible','family_oop','revision','event_count','ledger_count')]
        changes += [('ledger.delta',lambda a:a['observations'][0]['ledger_calculation'].__setitem__('ledger_delta_cents',1)),
                    ('worksheet.deductible',lambda a:a['observations'][0]['calculation'][0].__setitem__('nominal_deductible_cents',500000000)),
                    ('worksheet.coverage',lambda a:a['observations'][0]['calculation'][0].__setitem__('coverage_decision','rejected' if a['observations'][0]['calculation'][0]['coverage_decision']=='covered' else 'covered')),
                    ('worksheet.boolean',lambda a:a['observations'][0]['calculation'][0].__setitem__('noncovered_cents',False)),
                    ('observation.missing',lambda a:a['observations'].pop()),
                    ('observation.duplicate',lambda a:a['observations'].append(deepcopy(a['observations'][0]))),
                    ('observation.identity',lambda a:a['observations'][0].__setitem__('step_id','S99')),
                    ('observation.missing_money',lambda a:a['observations'][0]['expect'].pop('payout_cents'))]
        for name,change in changes:
            bad=deepcopy(answer);change(bad);frozen=deepcopy(bad);result=evaluate(plan,bad)
            controls.append(dict(task=task['id'],fault=name,detected=not result['eligible'],answer_preserved=bad==frozen))
        assert answer==before
    detected=sum(c['detected'] for c in controls)
    return dict(source_hash=source_hash(),baseline_passed=sum(b['eligible'] for b in baselines),baseline_total=len(baselines),baselines=baselines,
                detected=detected,total=len(controls),survivors=[c for c in controls if not c['detected']],controls=controls,
                passed=all(b['eligible'] for b in baselines) and detected==len(controls) and all(c['answer_preserved'] for c in controls),
                live_model_calls=0,expected_values_repaired=0,scope='Reference-authored evaluator negative controls; no AI accuracy, application mutation score or independent-human-review credit.')


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('Choose a fresh evidence output')
    result=benchmark();save(a.output,result);print(json.dumps({k:result[k] for k in ('baseline_passed','baseline_total','detected','total','passed','live_model_calls')}));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
