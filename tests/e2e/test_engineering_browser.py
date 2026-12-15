import pytest
from playwright.sync_api import expect
pytestmark=[pytest.mark.e2e,pytest.mark.regression]
def payload():
 return dict(matches_current_source=True,study_complete=False,study_progress=dict(planned=8,recorded=1,remaining=7),study_summary=dict(passed=1,planned=4,assessed=2,interval=dict(lower=.1,upper=.8)),authored_passed=1,authored_total=1,faults=dict(detected=34,total=34),ai_faults=None,coverage=[dict(case_id='SAFE',title='<script>unsafe</script>',plans=['medicare_a'],services=['hospital'],rules=['BN-002'],models=['fixture'],outcomes=['incorrect_values'],authored_passed=True)],packets=[dict(task='SAFE',diagnosis=dict(outcome='incorrect_values'),facts=[dict(id='F1',step=1,field='payout_cents',predicted=5,reference=0,observed_application=None)],timeline=[dict(step=1,claim_id='CLAIM-A',action='submit',reference=dict(state='adjudicated',revision=1,ledger_cents=0))],rules=[dict(id='BN-002',contract='Synthetic coverage')],model_calls=[])],versions=[dict(version='v8.7',source_hash='old-source',outcomes='8 passes',scope='Historical, different cohort')],promotion=dict(blockers=['Independent human review pending']),backlog=[],reductions=[],input_cases=[dict(id='SAFE')])
@pytest.mark.parametrize('width',[390,1440])
def test_command_center_filters_mismatches_and_tour_are_read_only(page,live_url,width):
 page.route('**/api/advanced/engineering',lambda r:r.fulfill(json=payload()));posts=[];page.on('request',lambda r:posts.append(r.url) if r.method=='POST' else None)
 page.set_viewport_size(dict(width=width,height=900));page.goto(live_url+'/engineering')
 expect(page.locator('#ec-status')).to_contain_text('Study incomplete');expect(page.locator('#ec-diffs')).to_contain_text('payout_cents');expect(page.locator('#ec-coverage')).to_contain_text('<script>unsafe</script>')
 expect(page.locator('#ec-metrics')).to_contain_text('1/8');expect(page.locator('#ec-metrics')).to_contain_text('Pending trial records')
 assert page.locator('#ec-coverage script').count()==0
 page.select_option('#ec-plan','medicare_a');expect(page.locator('#ec-count')).to_contain_text('1 of 1');page.locator('#ec-next').click();expect(page.locator('#ec-guide')).to_contain_text('Filter plans')
 assert not posts and page.evaluate('document.documentElement.scrollWidth<=innerWidth')
