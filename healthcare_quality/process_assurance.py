"""Bounded real-process claim races checked against independent serial histories.

Authored engineering controls, not AI-generated answers or production load tests.
Each run owns its temporary SQLite store and spawned processes.
"""
from copy import deepcopy
from itertools import permutations
import multiprocessing
import os
from pathlib import Path
from queue import Empty
import sqlite3
from tempfile import TemporaryDirectory
import time

from healthcare_quality.ai_schema import digest
from healthcare_quality.reliability_protocol import step, line

SCENARIOS = ('payment_replay', 'payment_revision_race', 'submission_replay',
             'submission_key_conflict', 'reversal_replay', 'shared_family')


def scenario(name, workers=4):
    if name not in SCENARIOS or type(workers) is not int or not 2 <= workers <= 4:
        raise ValueError('Choose a known scenario and 2–4 workers')
    claim = 'PROCESS-CLAIM-A'
    submit = step('submit', claim, 1, member_id='M100', plan_id='commercial_ppo',
                  service_date='2026-03-19', lines=[line(100000)])
    payment = step('pay', claim, 2, expected_revision=1)
    if name in ('payment_replay', 'payment_revision_race'):
        initial = [submit]
        requests = [deepcopy(payment) for _ in range(workers)]
        if name == 'payment_revision_race':
            for i, request in enumerate(requests):
                request['data']['operation_key'] = 'separate-payment-' + str(i)
    elif name in ('submission_replay', 'submission_key_conflict'):
        initial, requests = [], [deepcopy(submit) for _ in range(workers)]
        if name == 'submission_key_conflict':
            for i, request in enumerate(requests):
                request['data']['lines'][0]['allowed_cents'] = 50000 if i % 2 else 100000
    elif name == 'reversal_replay':
        initial = [submit, payment]
        requests = [step('reverse', claim, 3, expected_revision=2) for _ in range(workers)]
    else:
        initial, requests = [], []
        for i, member in enumerate(('M100', 'M200', 'M300')[:workers]):
            requests.append(step('submit', 'PROCESS-' + member, i + 1, member=member,
                                 member_id=member, plan_id='commercial_ppo',
                                 service_date='2026-03-19', lines=[line(190013)]))
    return dict(name=name, initial=initial, requests=requests)


def _operate(service, request):
    from healthcare_quality.advanced_runner import project
    from healthcare_quality.workflow import WorkflowError
    data = deepcopy(request['data'])
    claim = data.pop('claim_id')
    if request['action'] == 'submit':
        data['id'] = claim
    try:
        raw = service.operate(request['actor'], data, request['action'],
                              None if request['action'] == 'submit' else claim)
        return project(raw, 201 if request['action'] == 'submit' else 200)
    except WorkflowError as error:
        return dict(status=error.status, error=error.code)


def _worker(database, request, index, barrier, queue):
    from healthcare_quality.benefit_claims import BenefitClaims
    try:
        service = BenefitClaims(database)
        barrier.wait(timeout=15)
        queue.put(dict(index=index, pid=os.getpid(), observed=_operate(service, request)))
    except Exception as error:
        queue.put(dict(index=index, pid=os.getpid(), infrastructure_error=type(error).__name__))


def serial_histories(case):
    """All <=24 orders, using the separate Fraction-backed lifecycle oracle."""
    from healthcare_quality.advanced_reference import Oracle
    if not 2 <= len(case['requests']) <= 4:
        raise ValueError('Serial history exploration is bounded to 2–4 requests')
    histories = []
    for order in permutations(range(len(case['requests']))):
        oracle = Oracle()
        for request in case['initial']:
            if oracle.step(request)['status'] >= 400:
                raise ValueError('Invalid authored starting state')
        observed = {}
        for index in order:
            observed[index] = oracle.step(case['requests'][index])
        final = {claim: oracle.step(dict(action='read', actor='auditor-demo', data=dict(claim_id=claim)))
                 for claim in oracle.claims}
        histories.append(dict(order=list(order), observations=observed, final=final,
                              operations=sorted(oracle.operations),
                              ledger_amounts={claim: deepcopy(r['ledger']) for claim, r in oracle.claims.items()}))
    return histories


def check_history(case, observations, final, operations, ledger_amounts):
    if len(observations) != len(case['requests']) or len({r.get('index') for r in observations}) != len(observations):
        raise ValueError('Exactly one observation per worker required')
    actual = {r['index']: r['observed'] for r in observations}
    for expected in serial_histories(case):
        # Canonical JSON equality distinguishes bool from integer money/counters.
        if all(digest(left) == digest(right) for left, right in (
                (actual, expected['observations']), (final, expected['final']),
                (operations, expected['operations']), (ledger_amounts, expected['ledger_amounts']))):
            return dict(matched=True, serial_order=expected['order'])
    return dict(matched=False, serial_order=None)


def run_case(name, workers=4):
    case = scenario(name, workers)
    context = multiprocessing.get_context('spawn')
    count = len(case['requests'])
    with TemporaryDirectory(prefix='hql-process-assurance-') as folder:
        from healthcare_quality.benefit_claims import BenefitClaims
        from healthcare_quality.advanced_runner import project
        database = str(Path(folder) / 'claims.sqlite')
        service = BenefitClaims(database)
        for request in case['initial']:
            if _operate(service, request)['status'] >= 400:
                raise ValueError('Invalid authored starting state')
        barrier, queue = context.Barrier(count), context.Queue()
        processes = [context.Process(target=_worker, args=(database, request, i, barrier, queue))
                     for i, request in enumerate(case['requests'])]
        observations = []
        deadline = time.monotonic() + 30
        try:
            for process in processes:
                process.start()
            for _ in range(count):
                try:
                    observations.append(queue.get(timeout=max(.1, deadline - time.monotonic())))
                except Empty as error:
                    raise RuntimeError('Process assurance timed out; no passing result') from error
            for process in processes:
                process.join(timeout=max(.1, deadline - time.monotonic()))
            if any(p.exitcode != 0 for p in processes) or any('infrastructure_error' in r for r in observations):
                raise RuntimeError('Worker infrastructure failed; no passing result')
            if len({r['pid'] for r in observations}) != count or any(r['pid'] == os.getpid() for r in observations):
                raise RuntimeError('Expected distinct child processes')
        finally:
            for process in processes:
                if process.pid is not None:
                    if process.is_alive():
                        process.terminate()
                    process.join(timeout=5)
            queue.close()
            queue.join_thread()
        # Reopen the store after all workers exit: do not trust only response snapshots.
        reopened = BenefitClaims(database)
        with sqlite3.connect(database) as db:
            claims = [r[0] for r in db.execute('SELECT id FROM benefit_claims ORDER BY id')]
            operations = [r[0] for r in db.execute('SELECT key FROM benefit_operations ORDER BY key')]
        raw = {claim: reopened.get('auditor-demo', claim) for claim in claims}
        final = {claim: project(value) for claim, value in raw.items()}
        ledger_amounts = {claim: [r['amount'] for r in value['ledger']] for claim, value in raw.items()}
        observations.sort(key=lambda r: r['index'])
        checked = check_history(case, observations, final, operations, ledger_amounts)
        return dict(scenario=name, workers=count, start_method='spawn', **checked,
                    requests=case['requests'], observations=observations, final=final,
                    operations=operations, ledger_amounts=ledger_amounts,
                    scope='One bounded overlapping process history compared with all possible serial orders. Disposable SQLite only; not production load, arbitrary schedules or AI accuracy evidence.')
