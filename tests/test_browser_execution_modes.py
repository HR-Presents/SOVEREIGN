import unittest
from unittest.mock import Mock
from sovereign.browser.execution_modes import BrowserExecution, evidence_reading

class ExecutionModesTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock()
        self.reader = Mock(return_value={"status":"completed"})
        self.runner = BrowserExecution(self.engine, self.reader)
        self.url = "https://www.python.org/"
    def run_mode(self, mode, **kwargs):
        return self.runner.run(self.url, mode=mode, authorize=kwargs.pop("authorize",lambda h,m: True), **kwargs)
    def test_research(self):
        self.assertEqual(self.run_mode("research")["status"],"completed")
        self.engine.navigate.assert_not_called()
        self.assertTrue(self.reader.call_args.kwargs["follow_redirects"])
    def test_denied(self):
        self.assertEqual(self.run_mode("preview",authorize=lambda h,m: 1)["status"],"denied")
        self.engine.navigate.assert_not_called()
    def test_cancelled(self):
        self.assertEqual(self.run_mode("research",should_stop=lambda: True)["status"],"cancelled")
        self.reader.assert_not_called()
    def test_preview(self):
        def navigate(url):
            self.assertTrue(evidence_reading.get())
            return {"navigation_verified":True}
        self.engine.navigate.side_effect=navigate
        self.assertEqual(self.run_mode("preview")["status"],"completed")
        self.assertFalse(evidence_reading.get())
    def test_interactive(self):
        def navigate(url):
            self.assertFalse(evidence_reading.get())
            return {"navigation_verified":True}
        self.engine.navigate.side_effect=navigate
        self.assertEqual(self.run_mode("interactive")["status"],"completed")
    def test_unsupported(self):
        with self.assertRaises(PermissionError): self.run_mode("authenticated")
    def test_reset_on_failure(self):
        self.engine.navigate.side_effect=RuntimeError()
        with self.assertRaises(RuntimeError): self.run_mode("preview")
        self.assertFalse(evidence_reading.get())
    def test_unverified(self):
        self.engine.navigate.return_value={}
        self.assertEqual(self.run_mode("preview")["status"],"unverified")
