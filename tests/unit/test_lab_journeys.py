import pytest
from healthcare_quality.lab_journeys import cases,concurrent_submissions
from healthcare_quality.lab_faults import score,reduce_case,completeness
from healthcare_quality.advanced_runner import run
pytestmark=[pytest.mark.unit,pytest.mark.regression]
@pytest.mark.parametrize('case',cases(),ids=lambda c:c['id'])
def test_stateful_journeys_have_complete_assertions_and_pass(case):assert completeness(case)['complete'] and run([case])['failed']==0
def test_all_six_survivors_and_lifecycle_ledger_authorization_faults_have_witnesses():
 result=score(cases())
 import os,json
 from pathlib import Path
 if os.environ.get('HQL_FAULT_EVIDENCE'):Path(os.environ['HQL_FAULT_EVIDENCE']).write_text(json.dumps(result,indent=2)+'\n')
 assert result['detected']==result['total']==34
 assert len(result['minimal_greedy_cover'])<=len(cases())
 assert all(g['detected']==g['total'] for g in result['by_kind'].values())
def test_failure_reduction_keeps_original_and_catches_same_fault():
 case=cases()[0];r=reduce_case(case,'AST-294');assert r['reduced_steps']<=r['original_steps'] and len(case['steps'])==6
def test_concurrent_submission_balances_match_reference():assert concurrent_submissions()['passed']
