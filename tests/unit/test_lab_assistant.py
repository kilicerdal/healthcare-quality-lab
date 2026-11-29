import pytest
from healthcare_quality.lab_assistant import assess,context,design_review
from healthcare_quality.lab_review import signoff,rule_hash,promotion
from healthcare_quality.rule_review import VECTORS
from healthcare_quality.lab_scenarios import cohort
pytestmark=[pytest.mark.unit,pytest.mark.regression]
def test_explanation_requires_existing_evidence_and_supported_category():
 data=dict(facts=[dict(id='F1')],diagnosis=dict(categories=['ledger']))
 answer=dict(hypotheses=[dict(category='ledger',statement='Possible wrong ledger sign',evidence_ids=['F1'])],uncertainty='Hypothesis only')
 assert assess('explain',answer,data)['accepted'];answer['hypotheses'][0]['evidence_ids']=['F999'];assert not assess('explain',answer,data)['accepted']
def test_design_review_and_gap_prompt_never_forward_expected_answers():
 case=cohort()['tasks'][0]['plan']['case'];assert design_review(case)['expected_values_supplied'] is False
 ctx=context('gap',dict(coverage=[],input_case=case,expected={'payout':999999}));assert 'expected' not in ctx['context']
def test_independent_review_is_identity_bound_and_stale_rules_rejected():
 body=dict(rule_hash=rule_hash(),vector_ids=[v['id'] for v in VECTORS],decision='accept',notes='All fixed examples independently checked.')
 with pytest.raises(ValueError):signoff(body,None,'author')
 with pytest.raises(ValueError):signoff(body,dict(username='author',roles=['reviewer']),'author')
 r=signoff(body,dict(username='peer',roles=['reviewer']),'author');assert r['independent_human_attestation']
 with pytest.raises(ValueError):signoff({**body,'rule_hash':'old'},dict(username='peer',roles=['reviewer']),'author')
 assert promotion({}, {}, [])['blockers']
