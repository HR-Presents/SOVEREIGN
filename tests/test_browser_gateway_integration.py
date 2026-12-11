import unittest
from unittest.mock import Mock

from sovereign.browser.engine import BrowserEngine
from sovereign.browser.transport import TransportResponse


class GatewayIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.engine = BrowserEngine()
        self.engine.page = Mock()
        self.engine.allowed_hosts = {"example.com"}

        self.transport = Mock()
        self.engine._gateway.transport = self.transport

        self.response = TransportResponse(
            status=200,
            headers=(
                ("Content-Type", "text/html"),
                ("Set-Cookie", "session=private"),
                ("Alt-Svc", "h3")
            ),
            body=b"Example",
            peer_ip="93.184.216.34"
        )

        self.transport.fetch.return_value = self.response

        self.route = Mock()
        self.route.request.frame.page = self.engine.page
        self.route.request.url = "https://example.com/"
        self.route.request.method = "GET"

    def test_no_legacy_network_path(self):
        self.engine.guard_request(self.route)

        self.transport.fetch.assert_called_once()
        self.route.fulfill.assert_called_once()
        self.route.fetch.assert_not_called()
        self.route.continue_.assert_not_called()

    def test_missing_page_denied(self):
        self.engine.page = None
        self.route.request.frame.page = None

        self.engine.guard_request(self.route)

        self.transport.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_budget_resets_on_revocation(self):
        old = self.engine._request_budget
        old.reserve()
        old.charge(100)

        self.engine._revoke_scope()

        self.assertIsNot(
            old,
            self.engine._request_budget
        )

        self.assertEqual(
            self.engine._request_budget.requests, 0
        )

        self.assertEqual(
            self.engine._request_budget.bytes, 0
        )

    def test_request_budget_enforced(self):
        self.engine._request_budget.MAX_REQUESTS = 1

        self.engine.guard_request(self.route)
        self.engine.guard_request(self.route)

        self.transport.fetch.assert_called_once()
        self.route.fulfill.assert_called_once()
        self.route.abort.assert_called_once()

    def test_byte_budget_enforced(self):
        self.engine._request_budget.MAX_TOTAL_BYTES = 2

        self.engine.guard_request(self.route)

        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()

    def test_response_headers_sanitized(self):
        self.engine.guard_request(self.route)

        self.route.fulfill.assert_called_once_with(
            status=200,
            headers={
                "content-type": "text/html",
                "cache-control": "no-store"
            },
            body=b"Example"
        )

    def test_host_revocation_during_transport(self):
        def fetch(*args):
            self.engine.allowed_hosts.clear()
            return self.response

        self.transport.fetch.side_effect = fetch

        self.engine.guard_request(self.route)

        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()

    def test_page_replacement_during_transport(self):
        def fetch(*args):
            self.engine.page = Mock()
            return self.response

        self.transport.fetch.side_effect = fetch

        self.engine.guard_request(self.route)

        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()

    def test_old_budget_not_charged_to_new_scope(self):
        old = self.engine._request_budget

        def fetch(*args):
            self.engine._revoke_scope()
            self.engine.allowed_hosts = {"example.com"}
            return self.response

        self.transport.fetch.side_effect = fetch

        self.engine.guard_request(self.route)

        self.assertEqual(old.bytes, 7)

        self.assertEqual(
            self.engine._request_budget.bytes, 0
        )

        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()

    def test_transport_error_has_no_fallback(self):
        self.transport.fetch.side_effect = TimeoutError()

        self.engine.guard_request(self.route)

        self.route.fetch.assert_not_called()
        self.route.continue_.assert_not_called()
        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()

        self.assertEqual(
            self.engine._active_requests, 0
        )


if __name__ == "__main__":
    unittest.main()
