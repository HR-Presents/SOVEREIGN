import unittest, ssl
from sovereign.browser.diagnostics import RequestDiagnostics
class BrowserDiagnosticsTests(unittest.TestCase):
    def test_tls(self):
        self.assertEqual(RequestDiagnostics.classify(ssl.SSLCertVerificationError()), "tls_certificate_invalid")
    def test_policy(self):
        self.assertEqual(RequestDiagnostics.classify(PermissionError()), "policy_denied")
    def test_timeout(self):
        self.assertEqual(RequestDiagnostics.classify(TimeoutError()), "timeout")
    def test_bounded(self):
        d = RequestDiagnostics()
        for i in range(300): d.record("document", "delivered", i)
        self.assertEqual(d.report()["sample_count"], 256)
        self.assertEqual(d.report()["slowest"][0]["seconds"], 299)
    def test_reset(self):
        d = RequestDiagnostics(); d.record("secret", "blocked", 1)
        self.assertEqual(d.report()["slowest"][0]["resource"], "other")
        d.reset(); self.assertEqual(d.report()["sample_count"], 0)
