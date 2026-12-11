import unittest
from unittest.mock import Mock
from sovereign.browser.advanced_interaction import AdvancedBrowserInteraction

class AdvancedTests(unittest.TestCase):
    def setUp(self):
        e=Mock(); e._generation=1; e._document_only=False; e._recovery_required=False; e.allowed_hosts={'example.com'}
        self.page=e.page; self.page.url='https://example.com/'; self.page.is_closed.return_value=False
        self.node=Mock(); self.node.is_visible.return_value=True; self.node.is_enabled.return_value=True
        self.meta={'operation':'fill','label':'Search','options':[]}; self.node.evaluate.return_value=self.meta
        self.node.input_value.return_value='python'; self.page.query_selector_all.return_value=[self.node]
        self.a=AdvancedBrowserInteraction(e)
    def action(self,value='python',**kw):
        s=self.a.observe(); return self.a.execute(s['snapshot_id'],s['elements'][0]['id'],value,**kw)
    def test_fill(self):
        self.assertTrue(self.action(authorize=lambda *a:True)['action_verified']); self.node.fill.assert_called_once_with('python',timeout=3000)
    def test_denial(self):
        self.assertEqual(self.action(authorize=lambda *a:False)['status'],'denied'); self.node.fill.assert_not_called()
    def test_cancel(self):
        self.assertEqual(self.action(authorize=lambda *a:True,should_stop=lambda:True)['status'],'cancelled'); self.node.fill.assert_not_called()
    def test_check(self):
        self.meta['operation']='check'; self.node.is_checked.return_value=True
        self.assertTrue(self.action(True,authorize=lambda *a:True)['action_verified'])
    def test_select(self):
        self.meta.update(operation='select',options=[{'value':'python','disabled':False}]); self.assertTrue(self.action(authorize=lambda *a:True)['action_verified'])
    def test_invalid_option(self):
        self.meta['operation']='select'
        with self.assertRaises(PermissionError): self.action(authorize=lambda *a:True)
    def test_replay(self):
        s=self.a.observe(); args=(s['snapshot_id'],s['elements'][0]['id'],'python'); self.a.execute(*args,authorize=lambda *a:True)
        with self.assertRaises(PermissionError): self.a.execute(*args,authorize=lambda *a:True)
    def test_scroll(self):
        self.page.evaluate.side_effect=[0,None,100]; self.assertTrue(self.a.scroll(100,authorize=lambda *a:True)['action_verified'])
