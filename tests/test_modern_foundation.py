import unittest
from unittest.mock import patch, Mock
from sovereign.browser.modern_broker import HostScope, NetworkBroker
from sovereign.browser.modern_engine import ModernEngine
from sovereign.browser.runtime_bridge import route_browser, BrowserRuntime

class ModernTests(unittest.TestCase):
    def test_exact(self): self.assertEqual(HostScope(['example.com']).target('example.com:443'),'example.com')
    def test_denials(self):
        scope=HostScope(['example.com'])
        for value in ('other.com:443','example.com:80','example.com.evil.com:443','127.0.0.1:443'):
            with self.subTest(value=value), self.assertRaises(PermissionError): scope.target(value)
    def test_private(self):
        with patch('sovereign.browser.policy.BrowserPolicy.resolve_public',return_value={'127.0.0.1'}), self.assertRaises(PermissionError): HostScope(['example.com']).resolve('example.com:443')
    def test_public(self):
        with patch('sovereign.browser.policy.BrowserPolicy.resolve_public',return_value={'8.8.8.8'}): self.assertEqual(str(HostScope(['example.com']).resolve('example.com:443')),'8.8.8.8')
    def test_consent(self):
        with self.assertRaises(PermissionError): ModernEngine('https://example.com/',['example.com'],approved=False)
    def test_routes(self):
        self.assertEqual(route_browser('browser: modern-open https://example.com/'),('modern-open','https://example.com/'))
        for op in ('modern-close','modern-manual','modern-status'): self.assertEqual(route_browser('browser: '+op),(op,''))
    def test_guard(self):
        engine=ModernEngine('https://example.com/',['example.com'],approved=True); engine.broker=Mock(); engine.broker.active.return_value=True
        route=Mock(); route.request.url='https://other.com/'; route.request.method='GET'; engine.guard(route); route.abort.assert_called_once(); route.continue_.assert_not_called()
    def test_broker_close(self):
        broker=NetworkBroker(['example.com']); self.assertTrue(broker.active()); broker.close(); self.assertFalse(broker.active())
    def test_runtime_cleanup(self):
        runtime=BrowserRuntime(); engine=Mock(); runtime.modern_engine=engine; runtime.close(); engine.close.assert_called_once(); self.assertIsNone(runtime.modern_engine)
