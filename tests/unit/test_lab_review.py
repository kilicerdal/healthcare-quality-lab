"""A new CI receipt cannot requalify model evidence from an older source."""
import pytest
from healthcare_quality import lab_review

pytestmark = [pytest.mark.unit, pytest.mark.regression]


@pytest.mark.parametrize('study_source', ['current-source', 'older-source', None])
def test_promotion_requires_model_study_from_current_source(monkeypatch, study_source):
    monkeypatch.setattr(lab_review, 'source_hash', lambda: 'current-source')
    study = dict(assessment=dict(planned=12, assessed=12, passed=12, unique_new_inputs=12),
                 timeouts=0, repaired=0)
    if study_source is not None:
        study['source_hash'] = study_source
    engineering = dict(source_hash='current-source', status='passed', ci_executed=True)
    # Offline test fixture only: no reviewer attestation is created or persisted.
    signoffs = [dict(decision='accept', rule_hash=lab_review.rule_hash(),
                     source_hash='current-source', independent_human_attestation=True)]

    result = lab_review.promotion(study, engineering, signoffs)

    if study_source == 'current-source':
        assert result['ready_for_review'] and result['blockers'] == []
    else:
        assert not result['ready_for_review']
        assert result['blockers'] == ['Current-source model study required']
    assert result['automatic_release'] is False
