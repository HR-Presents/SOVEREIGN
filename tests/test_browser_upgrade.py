import unittest
from unittest.mock import Mock
from sovereign.browser.authenticated_observation import eligible_links
from sovereign.browser.authenticated_intelligence import snapshot
from sovereign.browser.authenticated_scope import AuthenticatedScope
from sovereign.browser.runtime_bridge import route_browser

class BrowserUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock()
        self.engine.scope = AuthenticatedScope("https://example.com/", approved=True)
        self.engine.scope.handover("https://example.com/", approved=True)
        self.page = self.engine.require_page.return_value
        self.page.url = self.engine.verified_url = "https://example.com/"
        self.engine.pending = None
        self.rows = self.page.locator.return_value.evaluate_all
        self.item = dict(id="E1048", href="https://example.com/course/", label="Course", eligible=True)
        self.rows.return_value = [self.item]
    def test_batch(self):
        self.assertEqual(snapshot(self.engine)["elements"][0]["id"], "E1048")
        self.rows.assert_called_once()
    def test_hidden(self):
        self.item["eligible"] = False
        self.assertEqual(list(eligible_links(self.engine,self.page)), [])
    def test_cross_host(self):
        self.item["href"] = "https://other.com/"
        self.assertEqual(list(eligible_links(self.engine,self.page)), [])
    def test_query(self):
        self.item["href"] += "?action=delete"
        self.assertEqual(list(eligible_links(self.engine,self.page)), [])
    def test_revocation(self):
        def revoke(*args):
            self.engine.scope.revoke()
            return [self.item]
        self.rows.side_effect = revoke
        with self.assertRaises(PermissionError): snapshot(self.engine)
    def test_routes(self):
        for op in ("auth-read", "auth-pause"):
            self.assertEqual(route_browser("browser: " + op), (op, ""))
        self.assertEqual(route_browser("browser: auth-scoped abc"), ("auth-scoped", "abc"))
    def test_expiry_stable(self):
        clock = Mock(return_value=0)
        scope = AuthenticatedScope("https://example.com/", approved=True, clock=clock)
        clock.return_value = 901
        self.assertEqual(scope.state,"revoked")
        generation = scope._generation
        self.assertEqual(scope.state,"revoked")
        self.assertEqual(scope._generation,generation)
