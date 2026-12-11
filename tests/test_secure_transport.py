import unittest
from unittest.mock import Mock, patch

from sovereign.browser.transport import (
    SecureTransport,
    PinnedHTTPSConnection,
    validate_address
)


class SecureTransportTests(unittest.TestCase):

    def setUp(self):
        self.transport = SecureTransport()

        resolver = patch(
            "sovereign.browser.transport."
            "BrowserPolicy.resolve_public",
            return_value={"93.184.216.34"}
        )

        self.resolver = resolver.start()
        self.addCleanup(resolver.stop)

        connector = patch(
            "sovereign.browser.transport."
            "PinnedHTTPSConnection"
        )

        self.connector = connector.start()
        self.addCleanup(connector.stop)

        self.connection = self.connector.return_value
        self.response = self.connection.getresponse.return_value

        self.response.status = 200
        self.response.getheaders.return_value = [
            ("Content-Type", "text/plain"),
            ("Content-Length", "5")
        ]
        self.response.read1.side_effect = [
            b"hello", b""
        ]

    def test_verified_response(self):
        result = self.transport.fetch(
            "https://example.com/"
        )

        self.assertEqual(result.status, 200)
        self.assertEqual(result.body, b"hello")
        self.assertEqual(
            result.peer_ip, "93.184.216.34"
        )

    def test_connection_uses_validated_address(self):
        self.transport.fetch("https://example.com/")

        self.connector.assert_called_once_with(
            "example.com", "93.184.216.34", 15
        )

    def test_private_address_denied(self):
        self.resolver.return_value = {"127.0.0.1"}

        with self.assertRaises(PermissionError):
            self.transport.fetch("https://example.com/")

        self.connector.assert_not_called()

    def test_mixed_addresses_denied(self):
        self.resolver.return_value = {
            "93.184.216.34", "192.168.1.1"
        }

        with self.assertRaises(PermissionError):
            self.transport.fetch("https://example.com/")

        self.connector.assert_not_called()

    def test_post_denied(self):
        with self.assertRaises(PermissionError):
            self.transport.fetch(
                "https://example.com/", "POST"
            )

        self.connector.assert_not_called()

    def test_redirect_denied(self):
        self.response.status = 302

        with self.assertRaises(PermissionError):
            self.transport.fetch("https://example.com/")

        self.response.read1.assert_not_called()

    def test_large_declared_body_denied(self):
        self.response.getheaders.return_value = [
            ("Content-Length", "999999999")
        ]

        with self.assertRaises(ValueError):
            self.transport.fetch("https://example.com/")

        self.response.read1.assert_not_called()

    def test_streaming_limit(self):
        self.transport.MAX_BODY_BYTES = 4
        self.response.getheaders.return_value = []

        with self.assertRaises(ValueError):
            self.transport.fetch("https://example.com/")

    def test_duplicate_content_length_denied(self):
        self.response.getheaders.return_value = [
            ("Content-Length", "5"),
            ("Content-Length", "10")
        ]

        with self.assertRaises(ValueError):
            self.transport.fetch("https://example.com/")

    def test_ambiguous_framing_denied(self):
        self.response.getheaders.return_value = [
            ("Content-Length", "5"),
            ("Transfer-Encoding", "chunked")
        ]

        with self.assertRaises(ValueError):
            self.transport.fetch("https://example.com/")

    def test_compressed_body_denied(self):
        self.response.getheaders.return_value = [
            ("Content-Encoding", "gzip")
        ]

        with self.assertRaises(ValueError):
            self.transport.fetch("https://example.com/")

    def test_head_does_not_read_body(self):
        result = self.transport.fetch(
            "https://example.com/", "HEAD"
        )

        self.assertEqual(result.body, b"")
        self.response.read1.assert_not_called()

    def test_incomplete_body_denied(self):
        self.response.read1.side_effect = [
            b"abc", b""
        ]

        with self.assertRaises(ValueError):
            self.transport.fetch("https://example.com/")

    def test_connection_cleanup(self):
        self.transport.fetch("https://example.com/")

        self.response.close.assert_called_once()
        self.connection.close.assert_called_once()

    def test_failure_cleanup(self):
        self.response.status = 302

        with self.assertRaises(PermissionError):
            self.transport.fetch("https://example.com/")

        self.response.close.assert_called_once()
        self.connection.close.assert_called_once()


class PinnedConnectionTests(unittest.TestCase):

    def test_numeric_connection_and_tls_hostname(self):
        connection = PinnedHTTPSConnection(
            "example.com", "93.184.216.34", 15
        )

        context = Mock()
        connection._context = context

        with patch(
            "sovereign.browser.transport.socket.socket"
        ) as factory:

            raw = factory.return_value
            raw.getpeername.return_value = (
                "93.184.216.34", 443
            )

            connection.connect()

            raw.connect.assert_called_once_with(
                ("93.184.216.34", 443)
            )

            context.wrap_socket.assert_called_once_with(
                raw,
                server_hostname="example.com"
            )

    def test_tls_verification_enabled(self):
        import ssl

        connection = PinnedHTTPSConnection(
            "example.com", "93.184.216.34", 15
        )

        self.assertTrue(
            connection._context.check_hostname
        )

        self.assertEqual(
            connection._context.verify_mode,
            ssl.CERT_REQUIRED
        )

    def test_unsafe_addresses(self):
        for address in (
            "127.0.0.1",
            "192.168.1.1",
            "169.254.1.1",
            "0.0.0.0",
            "::1",
            "::ffff:8.8.8.8",
            "224.0.0.1"
        ):
            with self.subTest(address=address):
                with self.assertRaises(PermissionError):
                    validate_address(address)


if __name__ == "__main__":
    unittest.main()
