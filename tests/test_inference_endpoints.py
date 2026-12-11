import unittest
from unittest.mock import patch

from sovereign.intelligence.transport import (
    validate_local_endpoint,
    build_local_opener,
)


class InferenceEndpointTests(unittest.TestCase):

    def test_valid_ollama_endpoint(self):
        url = "http://127.0.0.1:11434/api/chat"
        self.assertEqual(validate_local_endpoint(url), url)

    def test_valid_local_test_port(self):
        url = "http://127.0.0.1:12345/test"
        self.assertEqual(validate_local_endpoint(url), url)

    def test_external_hostname(self):
        with self.assertRaises(PermissionError):
            validate_local_endpoint(
                "http://example.com:11434/api/chat"
            )

    def test_external_ip(self):
        with self.assertRaises(PermissionError):
            validate_local_endpoint(
                "http://8.8.8.8:11434/api/chat"
            )

    def test_private_network(self):
        with self.assertRaises(PermissionError):
            validate_local_endpoint(
                "http://192.168.1.1:11434/api/chat"
            )

    def test_localhost_dns(self):
        with self.assertRaises(PermissionError):
            validate_local_endpoint(
                "http://localhost:11434/api/chat"
            )

    def test_embedded_credentials(self):
        with self.assertRaises(PermissionError):
            validate_local_endpoint(
                "http://user:pass@127.0.0.1:11434/api/chat"
            )

    def test_misleading_hostname(self):
        with self.assertRaises(PermissionError):
            validate_local_endpoint(
                "http://127.0.0.1.example.com:11434/api/chat"
            )

    def test_unsupported_schemes(self):
        for url in (
            "file:///C:/Windows/test.txt",
            "ftp://127.0.0.1:21/test",
            "https://127.0.0.1:11434/api/chat",
        ):
            with self.subTest(url=url):
                with self.assertRaises(PermissionError):
                    validate_local_endpoint(url)

    def test_invalid_ports(self):
        for port in ("0", "65536", "invalid", ""):
            with self.subTest(port=port):
                with self.assertRaises(PermissionError):
                    validate_local_endpoint(
                        f"http://127.0.0.1:{port}/api/chat"
                    )

    def test_external_request_blocked_before_connection(self):
        opener = build_local_opener()

        with patch("socket.create_connection") as connection:
            with self.assertRaises(PermissionError):
                opener.open(
                    "http://example.com:11434/api/chat",
                    timeout=1,
                )

            connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
