import unittest
from unittest.mock import Mock
from sovereign.browser.modern_journey import eligible, journey
from sovereign.browser.runtime_bridge import route_browser
class ModernJourneyTests(unittest.TestCase):
    def test_scope(self):
        for url in ('https://other.com/', 'https://example.com/?x=1','https://example.com/#x','http://example.com/'):
            self.assertFalse(eligible(url,'example.com'))
    def test_route(self):
        self.assertEqual(route_browser('browser: modern-journey https://example.com/a'),('modern-journey','https://example.com/a'))
    def fixture(self):
        e=Mock(); e.host='example.com'; e.page.url='https://example.com/'; e.page.is_closed.return_value=False; e.broker.active.return_value=True
        return e
    def test_denied(self):
        e=self.fixture(); self.assertEqual(journey(e,'https://example.com/a',lambda _:False,lambda:False)['status'],'denied'); e.page.goto.assert_not_called()
    def test_unobserved(self):
        e=self.fixture(); e.page.locator.return_value.evaluate_all.return_value=[]
        self.assertEqual(journey(e,'https://example.com/a',lambda _:True,lambda:False)['status'],'incomplete'); e.page.goto.assert_not_called(); e.close.assert_called_once()
    def test_verified(self):
        e=self.fixture(); dest='https://example.com/a'; e.page.locator.return_value.evaluate_all.return_value=[dest]
        def go(url,**kw):
            e.page.url=url; return Mock(status=200)
        e.page.goto.side_effect=go
        self.assertEqual(journey(e,dest,lambda _:True,lambda:False)['status'],'completed'); e.close.assert_called_once()
