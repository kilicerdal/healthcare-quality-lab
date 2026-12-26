"""Independent-oracle engineering controls; no AI result credit."""
from copy import deepcopy
import pytest
from healthcare_quality.process_assurance import SCENARIOS, run_case, scenario, serial_histories, check_history

pytestmark = [pytest.mark.unit, pytest.mark.regression]


@pytest.mark.parametrize('name', SCENARIOS)
def test_real_process_races_match_independent_serial_history(name):
    result = run_case(name)
    assert result['matched'] and result['start_method'] == 'spawn'
    assert len({r['pid'] for r in result['observations']}) == result['workers']
    if name in ('payment_replay', 'payment_revision_race'):
        claim = result['final']['PROCESS-CLAIM-A']
        assert claim['ledger_cents'] == claim['payout_cents'] == 71200
        assert claim['ledger_count'] == 1 and claim['event_count'] == claim['revision'] == 2
        assert len(result['operations']) == 2
    if name == 'payment_replay':
        assert all(r['observed'] == result['observations'][0]['observed'] for r in result['observations'])
    if name == 'payment_revision_race':
        assert sum(r['observed'].get('error') == 'REVISION_CONFLICT' for r in result['observations']) == 3
    if name == 'submission_key_conflict':
        assert sum(r['observed'].get('error') == 'IDEMPOTENCY_CONFLICT' for r in result['observations']) == 2
        assert len(result['operations']) == len(result['final']) == 1
    if name == 'reversal_replay':
        claim = result['final']['PROCESS-CLAIM-A']
        assert claim['state'] == 'reversed' and claim['ledger_cents'] == 0 and claim['ledger_count'] == 2
        assert claim['individual_deductible'] == claim['individual_oop'] == claim['individual_benefit'] == 0
        assert result['ledger_amounts']['PROCESS-CLAIM-A'] == [71200, -71200]


@pytest.mark.parametrize('name', ['payment_replay', 'payment_revision_race', 'submission_key_conflict'])
def test_two_worker_boundary_is_also_checked(name):
    assert run_case(name, 2)['matched']


@pytest.mark.parametrize('field', ['payout_cents', 'ledger_cents', 'ledger_count', 'revision', 'family_oop', 'individual_benefit'])
def test_checker_rejects_corrupted_observation(field):
    case = scenario('payment_replay', 2)
    expected = serial_histories(case)[0]
    rows = [dict(index=i, observed=deepcopy(v)) for i, v in expected['observations'].items()]
    rows[0]['observed'][field] += 1
    assert not check_history(case, rows, expected['final'], expected['operations'], expected['ledger_amounts'])['matched']


def test_checker_rejects_duplicate_payment_hidden_in_persisted_store():
    case = scenario('payment_replay', 2)
    expected = serial_histories(case)[0]
    rows = [dict(index=i, observed=v) for i, v in expected['observations'].items()]
    wrong = deepcopy(expected['ledger_amounts']); wrong['PROCESS-CLAIM-A'].append(71200)
    assert not check_history(case, rows, expected['final'], expected['operations'], wrong)['matched']
    with pytest.raises(ValueError):
        check_history(case, rows + rows[:1], expected['final'], expected['operations'], expected['ledger_amounts'])


@pytest.mark.parametrize('workers', [True, 0, 1, 5, 2.5])
def test_worker_bounds(workers):
    with pytest.raises(ValueError): scenario('payment_replay', workers)


def test_unknown_scenario_rejected():
    with pytest.raises(ValueError): scenario('untrusted-action')


def test_independent_histories_do_not_use_production_calculation_or_store(monkeypatch):
    from healthcare_quality import benefits, benefit_claims
    def fail(*args, **kwargs):
        raise AssertionError('Production answer leaked into expected history')
    monkeypatch.setattr(benefits, 'calculate', fail)
    monkeypatch.setattr(benefit_claims.BenefitClaims, 'operate', fail)
    expected = serial_histories(scenario('payment_replay', 2))
    assert len(expected) == 2
    assert expected[0]['final']['PROCESS-CLAIM-A']['payout_cents'] == 71200


def test_typed_counters_and_persisted_operations_are_checked():
    case = scenario('payment_replay', 2)
    expected = serial_histories(case)[0]
    rows = [dict(index=i, observed=deepcopy(v)) for i, v in expected['observations'].items()]
    rows[0]['observed']['ledger_count'] = True
    assert not check_history(case, rows, expected['final'], expected['operations'], expected['ledger_amounts'])['matched']
    rows[0]['observed']['ledger_count'] = 1
    assert not check_history(case, rows, expected['final'], expected['operations'] + ['phantom-operation'], expected['ledger_amounts'])['matched']


def test_serial_exploration_refuses_unbounded_request_lists():
    case = scenario('payment_replay', 4)
    case['requests'].append(deepcopy(case['requests'][0]))
    with pytest.raises(ValueError, match='bounded'):
        serial_histories(case)


def test_cli_preserves_existing_evidence(tmp_path):
    import subprocess
    import sys
    report = tmp_path/'existing.json'
    report.write_text('preserve this evidence')
    result = subprocess.run([sys.executable, '-m', 'tools.process_assurance', '--output', str(report)], capture_output=True, text=True, timeout=10)
    assert result.returncode == 2 and 'never overwritten' in result.stderr
    assert report.read_text() == 'preserve this evidence'
