import unittest
from unittest.mock import Mock, patch
from time import monotonic
from sovereign.browser.engine import BrowserEngine, evidence_reading
from sovereign.browser.gateway import RequestBudget, BrowserRequestGateway
from sovereign.browser.transport import SecureTransport
from sovereign.agent.evidence_workflow import EvidenceWorkflow

class ReliabilityTests(unittest.TestCase):
    def test_expired_budget(self):
        with self.assertRaises(TimeoutError):
            RequestBudget(deadline=monotonic()-1).reserve()

    def test_expired_transport_before_dns(self):
        with patch("sovereign.browser.transport.BrowserPolicy.resolve_public") as dns:
            with self.assertRaises(TimeoutError):
                SecureTransport().fetch("https://example.com/", deadline=monotonic()-1)
            dns.assert_not_called()

    def test_gateway_passes_deadline(self):
        transport = Mock()
        transport.fetch.side_effect = TimeoutError()
        route = Mock()
        route.request.url = "https://example.com/"
        route.request.method = "GET"
        deadline = monotonic()+10
        with self.assertRaises(TimeoutError):
            BrowserRequestGateway(transport).deliver(route, lambda: True, RequestBudget(deadline))
        transport.fetch.assert_called_once_with("https://example.com/", "GET", deadline=deadline)
        route.fulfill.assert_not_called()

    def test_subresource_blocked(self):
        engine = BrowserEngine()
        engine._document_only = True
        engine.page = Mock()
        engine.allowed_hosts = {"example.com"}
        engine._gateway = Mock()
        for kind in ("script", "image", "stylesheet", "font", "xhr", "fetch"):
            route = Mock()
            route.request.url = "https://example.com/asset"
            route.request.resource_type = kind
            engine.guard_request(route)
            route.abort.assert_called_once()
        engine._gateway.deliver.assert_not_called()

    def test_failure_preserved_and_mode_reset(self):
        agent = Mock()
        def run(*args, **kwargs):
            self.assertTrue(evidence_reading.get())
            return {"status":"failed", "task_id":"id", "results":[{"tool":"browser_navigate", "status":"failed", "error":"timeout"}]}
        agent.run.side_effect = run
        reasoner = Mock()
        result = EvidenceWorkflow(agent, reasoner).run("Analyze https://example.com/ and answer: Why?", lambda p: True, lambda *a: True)
        self.assertEqual(result["error"], "timeout")
        self.assertEqual(result["failed_tool"], "browser_navigate")
        self.assertFalse(evidence_reading.get())
        reasoner.analyze.assert_not_called()
