import pytest
pytestmark=[pytest.mark.api,pytest.mark.regression]
def test_policy_effective_and_termination_boundaries_reject_without_state(client):
 data=dict(id='BOUNDARY-CLAIM',operation_key='boundary-operation',member_id='M100',plan_id='commercial_ppo',service_date='2028-01-01',lines=[dict(id='LINE-ONE',service='medical',allowed_cents=10003)])
 response=client.post('/api/benefits/claims',json=data,headers={'X-Demo-Actor':'customer-m100'});assert response.status_code==400
 assert client.get('/api/benefits/claims/BOUNDARY-CLAIM',headers={'X-Demo-Actor':'customer-m100'}).status_code==404
 data.update(operation_key='before-effective-operation',service_date='2025-12-31')
 assert client.post('/api/benefits/claims',json=data,headers={'X-Demo-Actor':'customer-m100'}).status_code==400
