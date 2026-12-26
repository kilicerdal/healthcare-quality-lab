"""Short original-prediction instructions. No oracle, SUT or numeric solution imports."""
from copy import deepcopy
import json
from healthcare_quality import deductible_expectations as wire
from healthcare_quality.compact_expectations import QUOTE_KEYS

MARKER = 'FOCUSED ORIGINAL EXPECTATIONS v1'


def prior_quote(plan, step_id, previous):
    steps = wire.inputs(plan)['steps']
    index = [s['step_id'] for s in steps].index(step_id)
    if len(previous) != index:
        raise ValueError('Prior observations must match input prefix')
    if any(o['step_id'] != s['step_id'] for s, o in zip(steps, previous)):
        raise ValueError('Prior observation identity changed')
    if not index or steps[index]['action'] not in ('pay', 'read', 'appeal') or steps[index]['data']['claim_id'] != steps[index-1]['data']['claim_id']:
        return None
    last = previous[-1]
    return dict(quote_id='Q01', calculation=deepcopy(last['calculation']),
                values={k: deepcopy(last['expect'][k]) for k in QUOTE_KEYS})


def prompt(plan, step_id, previous):
    spec = json.loads(wire.prompt(plan, step=step_id, previous=previous))
    steps = spec['inputs']['steps']
    prefix = steps[:[s['step_id'] for s in steps].index(step_id)+1]
    facts = spec['facts']
    facts.pop('scope', None)
    identities = {s['data']['claim_id']: {k: s['data'][k] for k in ('member_id','plan_id','service_date')}
                  for s in prefix if s['action'] == 'submit'}
    members = {v['member_id'] for v in identities.values()}
    facts['families'] = {k:v for k,v in facts['families'].items() if k in members}
    data = dict(facts=facts, initial_state=dict(member_usage=dict(deductible=0,oop=0,benefit=0),family_usage=dict(deductible=0,oop=0,benefit=0),claims=[]), input_history=prefix, current_request=prefix[-1],
                claim_identities=identities, own_unverified_previous=previous)
    common = '''Predict one synthetic claim request. All money is integer cents. No tools, reference answer, application response or numerical correction is supplied.
Policy *_limit_cents are INPUT LIMITS. The six OUTPUT individual/family fields are USED ACCOUNT BALANCES, never limits. Accounts initially have zero used balances per member/family/service year; later usage comes only from your own prior predictions. Keep state separate per claim. Select start <= service_date < end.
For each line, use plan services/network/authorization/formulary to decide covered or rejected. Missing boolean flags default true. eligible=allowed-other_payer. Record remaining caps BEFORE that line; preserve previous line allocations.
COVERED sequence: remaining deductible=max(0,limit-used), individual and family separately. nominal deductible=min(eligible,both remaining deductibles). copay=min(eligible-deductible,policy copay). coinsurance_base=eligible-deductible-copay. payer_before_caps=(coinsurance_base*payer_bps)//10000. member_before_oop=eligible-payer_before_caps. remaining OOP=max(0,limit-used). capped_member=min(member_before_oop,both remaining OOP). payer_after_oop=eligible-capped_member. remaining benefit=max(0,individual annual benefit limit-individual benefit used). payout=min(payer_after_oop,remaining benefit). member=capped_member. noncovered=eligible-member-payout. Add min(nominal deductible,member) to BOTH used deductibles, member to BOTH used OOP, payout to BOTH used benefit. Output the UPDATED used accounts, not the remaining limits.
REJECTED: all cost-sharing amounts/payout/member are zero; noncovered=eligible; used accounts unchanged. Still report actual remaining caps. Sum line money into claim values. partial is true only with both covered and rejected lines.
Adjudication reserves accounts; it is NOT payment. A new submit has status201/adjudicated/revision1/event_count1 and ledger before/delta/after/count ALL ZERO, regardless of payout. A pay has status200/paid, revision+1/events+1, ledger delta=payout and count+1. Read changes no stored counters and has delta0. Appeal increments revision/events, state appealed, delta0. Exact replay returns its original snapshot; no new payment or event. A read of an older claim keeps its money/history but sees CURRENT member/family accounts.
For adjust/resolve, undo ONLY that claim's original allocation and reprice its replacement lines, preserving other claims and original policy/date. Adjust stays paid and credits old/debits new payout (ledger count+2). Resolve returns adjudicated, no ledger change. Reverse paid claim credits ONLY its allocation, keeps original claim money, changes state to reversed and ledger delta=-old payout/count+1. Nonreplayed mutations increment revision/events once.
Attempt supplied facts. Ordinary coverage exclusion is answerable. Abstain only for missing_input, contradictory_facts, unsupported_operation or calculation_uncertainty. Predict reason must be empty. Emit only public numeric worksheets and final JSON; no prose or private deliberation.'''
    quote = prior_quote(plan, step_id, previous)
    common += '''\nBEFORE-LINE worksheet fields use ONLY the selected policy LIMIT and usage BEFORE this line, not current line allowed/member/payout or AFTER-line usage:
individual_deductible_remaining_cents=max(0,policy.individual_deductible_limit_cents-before_member.deductible).
family_deductible_remaining_cents=max(0,policy.family_deductible_limit_cents-before_family.deductible).
individual_oop_remaining_cents=max(0,policy.individual_oop_limit_cents-before_member.oop).
family_oop_remaining_cents=max(0,policy.family_oop_limit_cents-before_family.oop).
annual_benefit_remaining_cents=max(0,policy.annual_benefit_limit_cents-before_member.benefit).
For the first ever line, before_member and before_family are exactly the supplied initial_state usage. After a covered line, update usage before processing the next line. Do not overwrite the emitted BEFORE-LINE fields with remaining limits AFTER allocation.'''
    start = common.index('Adjudication reserves accounts;')
    end = common.index('\nAttempt supplied facts.', start)
    actions = {
        'submit': 'SUBMIT ONLY: adjudication reserves accounts but is NOT payment. For this new claim: status201, state adjudicated, revision1, event_count1. Its ledger_before, ledger_delta, ledger_after, ledger_cents and ledger_count are ALL zero, even when payout is positive.',
        'pay': 'PAY ONLY: status200, state paid, revision and events increase once. Stored ledger delta is the quoted payout; ledger count increases once, including zero payout. No account or quote change.',
        'read': 'READ ONLY: status200; no new revision, event or payment. Stored ledger delta is zero. Return this claim original money and current member/family used accounts; do not reprice it.',
        'appeal': 'APPEAL ONLY: status200, state appealed, revision/events increase once. Ledger delta zero; quote and accounts unchanged.',
        'adjust': 'ADJUST ONLY: credit only this claim original allocation, reprice replacement lines under original plan/date preserving others. Stay paid, revision/events+1; ledger credits old payout and debits new payout, count+2.',
        'resolve': 'RESOLVE ONLY: credit only this claim original allocation then reprice corrected lines under original plan/date. Return adjudicated, revision/events+1; ledger unchanged.',
        'reverse': 'REVERSE ONLY: credit only this claim original allocation; keep original claim money, return reduced current accounts. State reversed, revision/events+1; ledger delta=-original payout, count+1.'}
    common = common[:start]+actions[prefix[-1]['action']]+common[end:]
    common += '\ninitial_state is the RAW initial zero usage, not an answer after processing. Update it using your own allocations. Exact replay returns its original snapshot without new events/payment.'
    if quote is not None:
        start=common.index('For each line,')
        end=common.index(actions[prefix[-1]['action']],start)
        common=common[:start]+common[end:]
        common=common.split('\nBEFORE-LINE worksheet fields',1)[0]
    ending = ('Use quote_id Q01 for both objects. Return exactly one quote and one observation for ' + step_id + '.' if quote is None else
              'Return one observation only, referencing Q01. No quotes. The server copies this exact unchanged prior MODEL quote without arithmetic: ' + json.dumps(quote,separators=(',',':')))
    return MARKER+'\nIMMUTABLE FACTS:\n'+json.dumps(data,separators=(',',':'))+'\nRULES:\n'+common+'\n'+ending


def shape_guide(schema):
    """Compact type/field guide for unconstrained runtimes; validator stays complete."""
    if 'const' in schema:
        return schema['const']
    if 'oneOf' in schema:
        return [shape_guide(s) for s in schema['oneOf']]
    if 'enum' in schema:
        return schema['enum'][0] if len(schema['enum'])==1 else '<'+str(schema.get('type','string'))+' choice: '+ '|'.join(str(v) for v in schema['enum'])+'>'
    kind = schema.get('type')
    if kind == 'object':
        return {k:shape_guide(v) for k,v in schema['properties'].items()}
    if kind == 'array':
        return [shape_guide(schema['items'])]
    if kind == 'null':
        return None
    return '<'+str(kind)+'>'
