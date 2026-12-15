"""Strict engineering evidence readers; source history is never rewritten."""
from copy import deepcopy
from healthcare_quality.ai_schema import digest
from healthcare_quality.study_integrity import load_object
from tools.fingerprints import source_hash


def read_dashboard(path):
    record = load_object(path)
    payload = record.get('payload')
    if not isinstance(payload, dict) or not isinstance(payload.get('source_hash'), str) or digest(payload) != record.get('content_hash'):
        raise ValueError('Dashboard evidence integrity mismatch')
    for key in ('studies', 'coverage', 'packets', 'input_cases', 'model_records'):
        if key in payload and (not isinstance(payload[key], list) or any(not isinstance(x, dict) for x in payload[key])):
            raise ValueError('Invalid dashboard collection: ' + key)
    from healthcare_quality.study_integrity import validate_saved_study
    studies=payload.get('studies',[])
    for study in studies:validate_saved_study(study)
    if studies:
        primary=next((s for s in studies if s.get('name')=='bank'),studies[0])
        if digest(payload.get('study_summary'))!=digest(primary['assessment']) or payload.get('study_complete') is not primary['complete']:
            raise ValueError('Displayed summary differs from primary study')
        if 'study_progress' in payload and payload['study_progress']!=primary.get('progress'):
            raise ValueError('Displayed progress differs from primary study')
    result = deepcopy(payload)
    result['matches_current_source'] = result['source_hash'] == source_hash()
    return result


def verify_prediction_record(plan, record):
    """Reassemble literal per-step model fields; no oracle, pricing or correction."""
    import json
    from jsonschema import Draft202012Validator, ValidationError
    from healthcare_quality import lab_generation as generation
    from healthcare_quality.compact_expectations import QUOTE_KEYS
    steps = plan['case']['steps']
    row = record['rows'][0]
    if len(row['calls']) != len(steps):
        raise ValueError('Prediction is missing frozen calls')
    previous = []
    for n, (step, call) in enumerate(zip(steps, row['calls']), 1):
        step_id = 'S' + str(n).zfill(2)
        metadata = call.get('generation', {})
        reuse = bool(n > 1 and step['action'] in ('pay','read','appeal') and steps[n-2]['data']['claim_id'] == step['data']['claim_id'])
        phase = 'lifecycle_reuse' if reuse else 'joint_step'
        if metadata.get('step') != step_id or metadata.get('claim_id') != step['data']['claim_id'] or metadata.get('phase') != phase:
            raise ValueError('Frozen call identity differs from planned step')
        try:
            envelope = json.loads(call['response']['text'])
            spec = generation.schema(plan, step_id)
            if reuse:
                wire = generation.prediction_schema(spec)
                del wire['properties']['quotes']; wire['required'].remove('quotes')
                wire['properties']['observations']['items']['properties']['quote_id'] = {'const':'Q01'}
            Draft202012Validator(spec).validate(envelope)
            if envelope['decision'] != 'predict':
                raise ValueError('Prediction contains an abstention')
            prediction = deepcopy(envelope['prediction'])
            if reuse:
                prior = previous[-1]
                prediction['quotes'] = [dict(quote_id='Q01', calculation=deepcopy(prior['calculation']), values={k:prior['expect'][k] for k in QUOTE_KEYS})]
            previous.append(generation.old.parse(json.dumps(prediction))['observations'][0])
        except (KeyError, TypeError, IndexError, ValidationError) as error:
            raise ValueError('Invalid frozen prediction evidence') from error
    if digest(dict(observations=previous)) != digest(row['first']['answer']):
        raise ValueError('Stored answer differs from literal frozen model fields')
