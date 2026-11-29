import pytest
from playwright.sync_api import expect
pytestmark=[pytest.mark.e2e,pytest.mark.regression]
def test_retrieval_has_explicit_bound_readiness_and_inflight_feedback(page,live_url):
 page.goto(live_url+'/#evaluation');expect(page.locator('#retrieval-form')).to_have_attribute('data-ready','true')
 # A stalled request must produce visible in-flight feedback, not an empty result.
 page.route('**/api/quality/retrieval?*',lambda route:None)
 page.get_by_role('button',name='Retrieve rules',exact=True).click();expect(page.locator('#retrieval-results')).to_contain_text('Retrieving rules')
 expect(page.get_by_role('button',name='Retrieve rules',exact=True)).to_be_disabled()
