import unittest
from unittest.mock import Mock, patch

from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.engine import BrowserEngine
from sovereign.browser.transport import TransportResponse


class BrowserSecurityTests(unittest.TestCase):

    def test_noncanonical_hosts_denied(self):
        urls = [
            "https://example.com./",
            "https://example..com/",
            "https://-example.com/",
            "https://example-.com/",
            "https://example_com.net/",
            "https://127.1/",
            "https://0x7f.0x1/",
            "https://example%2ecom/",
            "https://example.com:0443/",
            "https://@example.com/",
            "https://example.com/\x7f",
            "https://ex\u00e4mple.com/",
        ]

        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(
                    (ValueError, PermissionError)
                ):
                    BrowserPolicy.validate(url)

    def test_canonical_hosts_allowed(self):
        for url in (
            "https://example.com/",
            "https://www.python.org/",
            "https://example.com:443/",
            "https://html.duckduckgo.com/html/?q=linux",
        ):
            with self.subTest(url=url):
                BrowserPolicy.validate(url)

    def test_mixed_public_private_dns_denied(self):
        records = [
            (2, 1, 6, "", ("93.184.216.34", 443)),
            (2, 1, 6, "", ("127.0.0.1", 443)),
        ]

        with patch(
            "sovereign.browser.policy.socket.getaddrinfo",
            return_value=records
        ):
            with self.assertRaises(PermissionError):
                BrowserPolicy.resolve_public(
                    "https://example.com/"
                )

    def test_mapped_ipv6_denied(self):
        records = [
            (10, 1, 6, "", ("::ffff:8.8.8.8", 443, 0, 0))
        ]

        with patch(
            "sovereign.browser.policy.socket.getaddrinfo",
            return_value=records
        ):
            with self.assertRaises(PermissionError):
                BrowserPolicy.resolve_public(
                    "https://example.com/"
                )


class RequestGuardTests(unittest.TestCase):

    def setUp(self):
        self.engine = BrowserEngine()
        self.engine.page = Mock()
        self.engine.allowed_hosts = {"example.com"}

        self.route = Mock()
        self.route.request.frame.page = self.engine.page
        self.route.request.method = "GET"
        self.route.request.url = "https://example.com/"

        self.response = TransportResponse(
            status=200,
            headers=(("Content-Type", "text/html"),),
            body=b"<html>Example</html>",
            peer_ip="93.184.216.34"
        )

        self.transport = Mock()
        self.transport.fetch.return_value = self.response
        self.engine._gateway.transport = self.transport

        resolver = patch(
            "sovereign.browser.engine."
            "BrowserPolicy.resolve_public",
            return_value={"93.184.216.34"}
        )

        self.resolver = resolver.start()
        self.addCleanup(resolver.stop)

    def test_successful_request_fulfilled(self):
        self.engine.guard_request(self.route)

        self.transport.fetch.assert_called_once_with(
            "https://example.com/",
            "GET"
        )

        self.route.fulfill.assert_called_once_with(
            status=200,
            headers={
                "content-type": "text/html",
                "cache-control": "no-store"
            },
            body=b"<html>Example</html>"
        )

        self.route.continue_.assert_not_called()
        self.route.fetch.assert_not_called()

    def test_redirects_blocked(self):
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                self.route.reset_mock()
                self.transport.fetch.return_value = (
                    TransportResponse(
                        status=status,
                        headers=(),
                        body=b"",
                        peer_ip="93.184.216.34"
                    )
                )

                self.engine.guard_request(self.route)

                self.route.abort.assert_called_once_with(
                    "blockedbyclient"
                )
                self.route.fulfill.assert_not_called()
                self.route.continue_.assert_not_called()

    def test_external_host_denied_before_fetch(self):
        self.route.request.url = "https://other.example/"

        self.engine.guard_request(self.route)

        self.transport.fetch.assert_not_called()
        self.route.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_post_denied_before_fetch(self):
        self.route.request.method = "POST"

        self.engine.guard_request(self.route)

        self.transport.fetch.assert_not_called()
        self.route.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_private_dns_denied_before_connection(self):
        from sovereign.browser.transport import SecureTransport

        self.engine._gateway.transport = SecureTransport()

        self.resolver.side_effect = PermissionError(
            "Private destination"
        )

        with patch(
            "sovereign.browser.transport.PinnedHTTPSConnection"
        ) as connector:
            self.engine.guard_request(self.route)
            connector.assert_not_called()

        self.route.fetch.assert_not_called()
        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()

    def test_fetch_failure_fails_closed(self):
        self.transport.fetch.side_effect = RuntimeError(
            "Network unavailable"
        )

        self.engine.guard_request(self.route)

        self.route.abort.assert_called_once()
        self.route.continue_.assert_not_called()
        self.route.fulfill.assert_not_called()


if __name__ == "__main__":
    unittest.main()
