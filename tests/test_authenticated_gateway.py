
import unittest
from unittest.mock import Mock

from sovereign.browser.authenticated_scope import AuthenticatedScope
from sovereign.browser.authenticated_transport import ProtectedResponse
from sovereign.browser.authenticated_gateway import AuthenticatedGateway


class AuthenticatedGatewayTests(unittest.TestCase):

    def setUp(self):
        self.url = "https://example.com/"
        self.scope = AuthenticatedScope(self.url, approved=True)

        self.transport = Mock()
        self.transport.fetch.return_value = ProtectedResponse(
            200, (("Content-Type", "text/html"),), b"fixture"
        )

        self.gateway = AuthenticatedGateway(
            self.scope, self.transport
        )

        self.route = Mock()
        self.route.request.url = self.url
        self.route.request.method = "GET"
        self.route.request.redirected_from = None
        self.route.request.headers_array.return_value = []
        self.route.request.post_data_buffer = None

    def deliver(self, approved=True, stopped=False):
        return self.gateway.deliver(
            self.route,
            authorize=lambda *a: approved,
            should_stop=lambda: stopped
        )

    def test_approved_delivery(self):
        self.assertTrue(self.deliver())
        self.route.fulfill.assert_called_once()
        self.route.abort.assert_not_called()

    def test_denial(self):
        self.assertFalse(self.deliver(False))
        self.transport.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_cancellation(self):
        self.assertFalse(self.deliver(stopped=True))
        self.transport.fetch.assert_not_called()

    def test_cross_host(self):
        self.route.request.url = "https://python.org/"
        self.assertFalse(self.deliver())
        self.transport.fetch.assert_not_called()

    def test_revocation(self):
        self.scope.revoke()
        self.assertFalse(self.deliver())
        self.transport.fetch.assert_not_called()

    def test_closed_gateway(self):
        self.gateway.close()
        self.assertFalse(self.deliver())
        self.assertEqual(self.scope.state, "revoked")

    def test_redirected_request(self):
        self.route.request.redirected_from = Mock()
        self.assertFalse(self.deliver())
        self.transport.fetch.assert_not_called()

    def test_redirect_response(self):
        self.transport.fetch.return_value = ProtectedResponse(
            302, (("Location", "/dashboard/"),), b""
        )
        self.assertFalse(self.deliver())
        self.route.fulfill.assert_not_called()

    def test_manual_post(self):
        self.route.request.method = "POST"
        self.route.request.post_data_buffer = b"fixture=value"
        self.assertTrue(self.deliver())

    def test_automated_post_denied(self):
        self.scope.handover(self.url, approved=True)
        self.route.request.method = "POST"
        self.assertFalse(self.deliver())
        self.transport.fetch.assert_not_called()

    def test_unsupported_method(self):
        self.route.request.method = "DELETE"
        self.assertFalse(self.deliver())
        self.transport.fetch.assert_not_called()

    def test_cookie_forwarding(self):
        self.route.request.headers_array.return_value = [
            {"name": "Cookie", "value": "fixture=value"}
        ]
        self.assertTrue(self.deliver())
        kwargs = self.transport.fetch.call_args.kwargs
        self.assertEqual(kwargs["headers"]["cookie"], "fixture=value")

    def test_duplicate_request_header(self):
        self.route.request.headers_array.return_value = [
            {"name": "Cookie", "value": "fixture=a"},
            {"name": "cookie", "value": "fixture=b"}
        ]
        self.assertFalse(self.deliver())
        self.transport.fetch.assert_not_called()

    def test_cookie_response(self):
        self.transport.fetch.return_value = ProtectedResponse(
            200,
            (("Set-Cookie", "fixture=value; Secure; HttpOnly"),),
            b"fixture"
        )
        self.assertTrue(self.deliver())
        kwargs = self.route.fulfill.call_args.kwargs
        self.assertIn("set-cookie", kwargs["headers"])

    def test_duplicate_cookie_response_denied(self):
        self.transport.fetch.return_value = ProtectedResponse(
            200,
            (("Set-Cookie", "a=b"), ("Set-Cookie", "c=d")),
            b"fixture"
        )
        self.assertFalse(self.deliver())
        self.route.fulfill.assert_not_called()

    def test_request_budget(self):
        self.gateway.requests = self.gateway.MAX_REQUESTS
        self.assertFalse(self.deliver())
        self.transport.fetch.assert_not_called()

    def test_response_budget(self):
        self.gateway.delivered_bytes = self.gateway.MAX_TOTAL_BYTES
        self.assertFalse(self.deliver())
        self.assertTrue(self.gateway.closed)
        self.route.fulfill.assert_not_called()

    def test_revocation_during_transport(self):
        def fetch(*args, **kwargs):
            self.scope.revoke()
            return ProtectedResponse(200, (), b"fixture")

        self.transport.fetch.side_effect = fetch
        self.assertFalse(self.deliver())
        self.route.fulfill.assert_not_called()

    def test_transport_failure(self):
        self.transport.fetch.side_effect = RuntimeError("fixture")
        self.assertFalse(self.deliver())
        self.route.abort.assert_called_once()

    def test_status_contains_only_metadata(self):
        self.assertEqual(
            set(self.gateway.status()),
            {"closed", "requests", "delivered_bytes"}
        )


if __name__ == "__main__":
    unittest.main()
