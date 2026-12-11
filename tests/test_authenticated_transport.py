
import unittest
from unittest.mock import Mock, patch

from sovereign.browser.authenticated_scope import AuthenticatedScope
from sovereign.browser.authenticated_transport import (
    AuthenticatedTransport,
    ProtectedResponse
)


class AuthenticatedTransportTests(unittest.TestCase):

    def setUp(self):
        self.url = "https://example.com/"
        self.scope = AuthenticatedScope(
            self.url, approved=True
        )
        self.transport = AuthenticatedTransport(self.scope)

    def validate(self, method="GET", headers=None, body=b""):
        return self.transport.validate_request(
            self.url, method,
            {} if headers is None else headers,
            body
        )

    def test_get_allowed(self):
        parsed, headers = self.validate()
        self.assertEqual(parsed.hostname, "example.com")
        self.assertEqual(headers["accept-encoding"], "identity")

    def test_manual_post_allowed(self):
        self.validate(
            "POST",
            {"content-type": "application/x-www-form-urlencoded"},
            b"fixture=value"
        )

    def test_automated_post_denied(self):
        self.scope.handover(self.url, approved=True)
        with self.assertRaises(PermissionError):
            self.validate("POST", body=b"fixture=value")

    def test_put_denied(self):
        with self.assertRaises(PermissionError):
            self.validate("PUT")

    def test_get_body_denied(self):
        with self.assertRaises(PermissionError):
            self.validate(body=b"unexpected")

    def test_cross_host_denied(self):
        with self.assertRaises(PermissionError):
            self.transport.validate_request(
                "https://python.org/", "GET", {}, b""
            )

    def test_http_denied(self):
        with self.assertRaises(PermissionError):
            self.transport.validate_request(
                "http://example.com/", "GET", {}, b""
            )

    def test_cookie_preserved(self):
        _, headers = self.validate(
            headers={"Cookie": "fixture=session"}
        )
        self.assertEqual(headers["cookie"], "fixture=session")

    def test_host_override_denied(self):
        with self.assertRaises(PermissionError):
            self.validate(headers={"Host": "python.org"})

    def test_proxy_header_denied(self):
        with self.assertRaises(PermissionError):
            self.validate(headers={"Proxy-Authorization": "fixture"})

    def test_header_injection_denied(self):
        with self.assertRaises(ValueError):
            self.validate(headers={"Cookie": "a=b\r\nHost: bad"})

    def test_duplicate_header_denied(self):
        with self.assertRaises(ValueError):
            self.validate(headers={"Cookie": "a=b", "cookie": "c=d"})

    def test_cross_host_origin_denied(self):
        with self.assertRaises(PermissionError):
            self.validate(headers={"Origin": "https://python.org"})

    def test_oversized_body_denied(self):
        with self.assertRaises(ValueError):
            self.validate(
                "POST",
                body=b"x" * (self.transport.MAX_REQUEST_BYTES + 1)
            )

    def test_revoked_session_denied(self):
        self.scope.revoke()
        with self.assertRaises(PermissionError):
            self.validate()

    def test_sensitive_response_repr(self):
        response = ProtectedResponse(
            200,
            (("Set-Cookie", "fixture=secret"),),
            b"private fixture"
        )
        self.assertNotIn("secret", repr(response))
        self.assertNotIn("private fixture", repr(response))

    @patch("sovereign.browser.authenticated_transport.BrowserPolicy.resolve_public")
    def test_denial_before_network(self, dns):
        with self.assertRaises(PermissionError):
            self.transport.fetch(
                self.url, authorize=lambda *a: False
            )
        dns.assert_not_called()

    @patch("sovereign.browser.authenticated_transport.BrowserPolicy.resolve_public")
    def test_cancel_before_network(self, dns):
        with self.assertRaises(InterruptedError):
            self.transport.fetch(
                self.url,
                authorize=lambda *a: True,
                should_stop=lambda: True
            )
        dns.assert_not_called()

    @patch("sovereign.browser.authenticated_transport.BrowserPolicy.resolve_public")
    def test_revocation_during_approval(self, dns):
        def authorize(*args):
            self.scope.revoke()
            return True

        with self.assertRaises(PermissionError):
            self.transport.fetch(
                self.url, authorize=authorize
            )
        dns.assert_not_called()

    @patch("sovereign.browser.authenticated_transport.PinnedHTTPSConnection")
    @patch("sovereign.browser.authenticated_transport.BrowserPolicy.resolve_public")
    def test_private_address_denied(self, dns, connection):
        dns.return_value = {"127.0.0.1"}

        with self.assertRaises(PermissionError):
            self.transport.fetch(
                self.url, authorize=lambda *a: True
            )

        connection.assert_not_called()

    @patch("sovereign.browser.authenticated_transport.PinnedHTTPSConnection")
    @patch("sovereign.browser.authenticated_transport.BrowserPolicy.resolve_public")
    def test_bounded_response(self, dns, connection):
        dns.return_value = {"93.184.216.34"}

        response = Mock()
        response.status = 200
        response.getheaders.return_value = [
            ("Content-Length", "2")
        ]
        response.read1.side_effect = [b"OK", b""]

        client = connection.return_value
        client.getresponse.return_value = response

        result = self.transport.fetch(
            self.url, authorize=lambda *a: True
        )

        self.assertEqual(result.body, b"OK")
        client.close.assert_called_once()

    @patch("sovereign.browser.authenticated_transport.PinnedHTTPSConnection")
    @patch("sovereign.browser.authenticated_transport.BrowserPolicy.resolve_public")
    def test_redirect_not_followed(self, dns, connection):
        dns.return_value = {"93.184.216.34"}

        response = Mock()
        response.status = 302
        response.getheaders.return_value = [
            ("Location", "/dashboard/")
        ]

        client = connection.return_value
        client.getresponse.return_value = response

        result = self.transport.fetch(
            self.url, authorize=lambda *a: True
        )

        self.assertEqual(result.status, 302)
        self.assertEqual(client.request.call_count, 1)
        client.close.assert_called_once()

    @patch("sovereign.browser.authenticated_transport.PinnedHTTPSConnection")
    @patch("sovereign.browser.authenticated_transport.BrowserPolicy.resolve_public")
    def test_cross_host_redirect_denied(self, dns, connection):
        dns.return_value = {"93.184.216.34"}

        response = Mock()
        response.status = 302
        response.getheaders.return_value = [
            ("Location", "https://python.org/")
        ]

        client = connection.return_value
        client.getresponse.return_value = response

        with self.assertRaises(PermissionError):
            self.transport.fetch(
                self.url, authorize=lambda *a: True
            )

        self.assertEqual(client.request.call_count, 1)
        client.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
