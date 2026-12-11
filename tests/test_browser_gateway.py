import unittest
from unittest.mock import Mock

from sovereign.browser.gateway import (
    BrowserRequestGateway,
    RequestBudget,
    sanitize_headers
)

from sovereign.browser.transport import TransportResponse


class BrowserGatewayTests(unittest.TestCase):

    def setUp(self):
        self.transport = Mock()

        self.transport.fetch.return_value = TransportResponse(
            status=200,
            headers=(
                ("Content-Type", "text/html"),
                ("Set-Cookie", "session=example"),
                ("Transfer-Encoding", "chunked")
            ),
            body=b"<html>Example</html>",
            peer_ip="93.184.216.34"
        )

        self.gateway = BrowserRequestGateway(self.transport)
        self.budget = RequestBudget()
        self.authorized = Mock(return_value=True)

        self.route = Mock()
        self.route.request.url = "https://example.com/"
        self.route.request.method = "GET"

    def deliver(self):
        self.gateway.deliver(
            self.route,
            self.authorized,
            self.budget
        )

    def test_successful_delivery(self):
        self.deliver()

        self.route.fulfill.assert_called_once_with(
            status=200,
            headers={
                "content-type": "text/html",
                "cache-control": "no-store"
            },
            body=b"<html>Example</html>"
        )

        self.route.continue_.assert_not_called()

    def test_initial_authorization_denied(self):
        self.authorized.return_value = False

        with self.assertRaises(PermissionError):
            self.deliver()

        self.transport.fetch.assert_not_called()

    def test_revoked_authorization_denied(self):
        self.authorized.side_effect = [True, False]

        with self.assertRaises(PermissionError):
            self.deliver()

        self.route.fulfill.assert_not_called()

    def test_post_denied(self):
        self.route.request.method = "POST"

        with self.assertRaises(PermissionError):
            self.deliver()

        self.transport.fetch.assert_not_called()

    def test_request_budget(self):
        self.budget.MAX_REQUESTS = 1
        self.deliver()

        with self.assertRaises(PermissionError):
            self.deliver()

        self.assertEqual(self.transport.fetch.call_count, 1)

    def test_transfer_budget(self):
        self.budget.MAX_TOTAL_BYTES = 4

        with self.assertRaises(PermissionError):
            self.deliver()

        self.route.fulfill.assert_not_called()

    def test_budget_accounting(self):
        self.deliver()

        self.assertEqual(self.budget.requests, 1)
        self.assertEqual(
            self.budget.bytes,
            len(b"<html>Example</html>")
        )

    def test_transport_failure(self):
        self.transport.fetch.side_effect = TimeoutError()

        with self.assertRaises(TimeoutError):
            self.deliver()

        self.route.fulfill.assert_not_called()
        self.route.continue_.assert_not_called()

    def test_redirect_denied(self):
        self.transport.fetch.return_value = TransportResponse(
            status=302,
            headers=(("Location", "https://other.example/"),),
            body=b"",
            peer_ip="93.184.216.34"
        )

        with self.assertRaises(PermissionError):
            self.deliver()

        self.route.fulfill.assert_not_called()

    def test_private_url_denied(self):
        self.route.request.url = "https://127.0.0.1/"

        with self.assertRaises(PermissionError):
            self.deliver()

        self.transport.fetch.assert_not_called()


class HeaderSanitizationTests(unittest.TestCase):

    def test_sensitive_headers_removed(self):
        result = sanitize_headers((
            ("Set-Cookie", "session=example"),
            ("Connection", "close"),
            ("Content-Length", "100"),
            ("Transfer-Encoding", "chunked"),
            ("Alt-Svc", "h3"),
            ("Location", "https://example.com/"),
            ("Refresh", "0; url=https://example.com/")
        ))

        self.assertEqual(
            result, {"cache-control": "no-store"}
        )

    def test_security_headers_preserved(self):
        result = sanitize_headers((
            ("Content-Security-Policy", "default-src 'self'"),
            ("X-Frame-Options", "DENY")
        ))

        self.assertEqual(
            result["content-security-policy"],
            "default-src 'self'"
        )

        self.assertEqual(result["x-frame-options"], "DENY")

    def test_header_injection_denied(self):
        with self.assertRaises(ValueError):
            sanitize_headers((
                ("Content-Type", "text/html\r\nInjected: yes"),
            ))

    def test_duplicate_header_denied(self):
        with self.assertRaises(ValueError):
            sanitize_headers((
                ("Content-Type", "text/html"),
                ("content-type", "text/plain")
            ))


if __name__ == "__main__":
    unittest.main()
