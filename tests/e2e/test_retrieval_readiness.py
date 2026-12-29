import pytest
from playwright.sync_api import expect
pytestmark=[pytest.mark.e2e,pytest.mark.regression]
def test_retrieval_has_explicit_bound_readiness_and_inflight_feedback(page,live_url):
 page.goto(live_url+'/#evaluation');expect(page.locator('#retrieval-form')).to_have_attribute('data-ready','true')
 # A stalled request must produce visible in-flight feedback, not an empty result.
 page.route('**/api/quality/retrieval?*',lambda route:None)
 page.get_by_role('button',name='Retrieve rules',exact=True).click();expect(page.locator('#retrieval-results')).to_contain_text('Retrieving rules')
 expect(page.get_by_role('button',name='Retrieve rules',exact=True)).to_be_disabled()


def test_retrieval_waits_for_initial_layout_and_preserves_exact_query(page,live_url):
 held=[]
 page.route('**/api/quality/dataset',lambda route:held.append(route))
 with page.expect_request(lambda request:request.url.endswith('/api/quality/dataset')):
  page.goto(live_url+'/#evaluation')
 query=page.locator('#retrieval-query');button=page.get_by_role('button',name='Retrieve rules',exact=True)
 query.fill('HC-007')
 # Initial task rendering moves this form. It must not accept a click mid-render.
 expect(button).to_be_disabled()
 assert len(held)==1
 held[0].continue_()
 expect(page.locator('#retrieval-form')).to_have_attribute('data-ready','true')
 expect(button).to_be_enabled()
 expect(query).to_have_value('HC-007')
 with page.expect_response(lambda response:'/api/quality/retrieval?q=HC-007' in response.url) as retrieved:
  button.click()
 assert retrieved.value.status==200
 expect(page.locator('#retrieval-results details')).to_have_count(1)
 expect(page.locator('#retrieval-results summary')).to_contain_text('HC-007')
 query.fill('HC-999');button.click()
 expect(page.locator('#retrieval-results')).to_contain_text('Insufficient matching evidence')
