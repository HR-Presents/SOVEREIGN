import unittest
from unittest.mock import Mock
from sovereign.browser.modern_intelligence import follow
from sovereign.browser.runtime_bridge import route_browser
class ModernIntelligenceTests(unittest.TestCase):
    def fixture(self):
        e=Mock(); e.host='example.com'; e.page.url='https://example.com/'; e.page.is_closed.return_value=False; e.broker.active.return_value=True
        e.page.locator.return_value.evaluate_all.return_value=[['https://example.com/a','About']]
        def go(url,**kw):
            e.page.url=url; return Mock(status=200)
        e.page.goto.side_effect=go
        return e
    def test_route(self):
        self.assertEqual(route_browser('browser: modern-follow About'),('modern-follow','About'))
    def test_exact(self):
        e=self.fixture(); m=Mock(); self.assertEqual(follow(e,'About',lambda _:True,lambda:False,m)['status'],'completed'); m.assert_not_called()
    def test_semantic(self):
        e=self.fixture(); m=Mock(return_value={'id':'0'}); self.assertEqual(follow(e,'Company information',lambda _:True,lambda:False,m)['status'],'completed')
    def test_denied(self):
        e=self.fixture(); a=Mock(side_effect=[True,False]); self.assertEqual(follow(e,'About',a,lambda:False)['status'],'denied'); e.page.goto.assert_not_called()
    def test_invalid_model(self):
        e=self.fixture(); self.assertEqual(follow(e,'Unknown',lambda _:True,lambda:False,Mock(return_value={'id':'99'}))['status'],'incomplete'); e.page.goto.assert_not_called()
