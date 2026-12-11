import unittest
from unittest.mock import Mock
from sovereign.browser.interaction import BrowserInteraction

class InteractionTests(unittest.TestCase):
    def setUp(self):
        self.engine=Mock()
        self.engine._recovery_required=False
        self.engine._document_only=False
        self.engine._generation=1
        self.engine.allowed_hosts={"example.com"}
        self.page=self.engine.page
        self.page.url="https://example.com/"
        self.page.is_closed.return_value=False
        self.node=Mock()
        self.node.is_visible.return_value=True
        self.node.is_enabled.return_value=True
        self.node.evaluate.side_effect=[False,True,True]
        self.page.query_selector_all.return_value=[self.node]
        self.action=BrowserInteraction(self.engine)
    def run_action(self, **kwargs):
        s=self.action.observe()
        return self.action.execute(s["snapshot_id"],s["elements"][0]["id"],**kwargs)
    def test_verified(self):
        self.assertTrue(self.run_action(authorize=lambda *a:True)["action_verified"])
        self.node.click.assert_called_once()
    def test_denied(self):
        self.assertEqual(self.run_action(authorize=lambda *a:False)["status"],"denied")
        self.node.click.assert_not_called()
    def test_cancelled(self):
        self.assertEqual(self.run_action(authorize=lambda *a:True,should_stop=lambda:True)["status"],"cancelled")
        self.node.click.assert_not_called()
    def test_stale(self):
        s=self.action.observe(); self.engine._generation=2
        with self.assertRaises(PermissionError): self.action.execute(s["snapshot_id"],s["elements"][0]["id"],authorize=lambda *a:True)
    def test_preview_denied(self):
        self.engine._document_only=True
        with self.assertRaises(PermissionError): self.action.observe()
    def test_replay(self):
        s=self.action.observe(); args=(s["snapshot_id"],s["elements"][0]["id"])
        self.action.execute(*args,authorize=lambda *a:True)
        with self.assertRaises(PermissionError): self.action.execute(*args,authorize=lambda *a:True)
