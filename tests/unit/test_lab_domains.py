import pytest
from healthcare_quality.lab_domains import cases,coverage,holdout,plans,policy_comparison
from healthcare_quality.advanced_runner import run
pytestmark=[pytest.mark.unit,pytest.mark.regression]
@pytest.mark.parametrize('case',cases(),ids=lambda c:c['id'])
def test_all_coverage_cases_have_complete_reference_observations_and_pass(case):assert run([case])['failed']==0
def test_all_plan_service_pairs_and_boundary_policy_changes_present():
 rows=coverage();pairs={(p,s) for r in rows for p in r['plans'] for s in r['services']}
 assert all((p['id'],s) in pairs for p in plans() for s in p['services'])
 r=policy_comparison();assert r['comparisons'][0]['changes']['copay']==dict(before=1000,after=1500)
def test_large_input_bank_is_deterministic_input_only_and_not_reference_derived(monkeypatch):
 from healthcare_quality.advanced_reference import Oracle
 monkeypatch.setattr(Oracle,'step',lambda *a:(_ for _ in ()).throw(AssertionError('Answer leakage')))
 bank=holdout(123);assert len(bank['inputs'])==32 and bank==holdout(123) and bank['input_hash']!=holdout(124)['input_hash']
 assert all('expect' not in s for c in bank['inputs'] for s in c['steps'])
