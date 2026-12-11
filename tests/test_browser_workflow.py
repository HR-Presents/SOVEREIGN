import unittest
from unittest.mock import Mock
from sovereign.browser.workflow import BrowserWorkflow

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.engine=Mock(); self.engine._generation=1
        self.w=BrowserWorkflow(self.engine); self.i=Mock(); self.w.interaction=self.i
        self.i.page.return_value.url="https://example.com/"
        self.i.observe.return_value={"snapshot_id":"s","elements":[{"id":"e","operation":"fill","label":"Topic"}]}
        self.i.execute.return_value={"status":"completed","action_verified":True}
        self.steps=[{"operation":"fill","label":"Topic","value":"Python"}]
    def test_success(self):
        approve=Mock(return_value=True)
        self.assertEqual(self.w.run(self.steps*2,authorize=approve)["status"],"completed")
        approve.assert_called_once(); self.assertEqual(self.i.execute.call_count,2)
    def test_denied(self):
        self.assertEqual(self.w.run(self.steps,authorize=lambda *a:False)["status"],"denied")
        self.i.execute.assert_not_called()
    def test_cancelled(self):
        self.assertEqual(self.w.run(self.steps,authorize=Mock(),should_stop=lambda:True)["status"],"cancelled")
    def test_ambiguous(self):
        self.i.observe.return_value["elements"]*=2
        self.assertEqual(self.w.run(self.steps,authorize=lambda *a:True)["status"],"target_missing_or_ambiguous")
        self.i.execute.assert_not_called()
    def test_unknown_outcome(self):
        self.i.execute.return_value={"status":"outcome_unknown","action_verified":False}
        self.assertEqual(self.w.run(self.steps*2,authorize=lambda *a:True)["status"],"incomplete")
        self.i.execute.assert_called_once()
    def test_invalid_plan(self):
        with self.assertRaises(ValueError): self.w.run([{"operation":"submit","label":"x","value":"x"}],authorize=Mock())
    def test_scope_change(self):
        def approve(*a): self.engine._generation+=1; return True
        self.assertEqual(self.w.run(self.steps,authorize=approve)["status"],"scope_changed")
        self.i.execute.assert_not_called()
    def test_scroll(self):
        self.i.scroll.return_value={"status":"completed","action_verified":True}
        self.assertEqual(self.w.run([{"operation":"scroll","label":"","value":500}],authorize=lambda *a:True)["status"],"completed")
