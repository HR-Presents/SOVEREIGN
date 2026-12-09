import unittest

from unittest.mock import patch

from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.service import parse_browser_command


class BrowserPolicyTests(unittest.TestCase):

    def test_public_https(self):
        result = BrowserPolicy.validate(
            "https://www.python.org/"
        )
        self.assertEqual(result.hostname, "www.python.org")

    def test_http_denied(self):
        with self.assertRaises(PermissionError):
            BrowserPolicy.validate("http://example.com")

    def test_file_denied(self):
        with self.assertRaises(PermissionError):
            BrowserPolicy.validate("file:///C:/Windows")

    def test_localhost_denied(self):
        with self.assertRaises(PermissionError):
            BrowserPolicy.validate("https://localhost")

    def test_private_ip_denied(self):
        with self.assertRaises(PermissionError):
            BrowserPolicy.validate("https://192.168.1.1")

    def test_credentials_denied(self):
        with self.assertRaises(PermissionError):
            BrowserPolicy.validate(
                "https://user:pass@example.com"
            )

    def test_custom_port_denied(self):
        with self.assertRaises(PermissionError):
            BrowserPolicy.validate(
                "https://example.com:8443"
            )

    def test_backslash_denied(self):
        with self.assertRaises(PermissionError):
            BrowserPolicy.validate(
                "https://example.com\\test"
            )

    def test_private_dns_denied(self):
        with patch(
            "sovereign.browser.policy.socket.getaddrinfo",
            return_value=[
                (2, 1, 6, "", ("127.0.0.1", 443))
            ]
        ):
            with self.assertRaises(PermissionError):
                BrowserPolicy.resolve_public(
                    "https://example.com"
                )

    def test_navigation_command(self):
        self.assertEqual(
            parse_browser_command(
                "Open https://www.python.org/"
            ),
            ("navigate", "https://www.python.org/")
        )

    def test_negation(self):
        self.assertIsNone(
            parse_browser_command(
                "Do not open https://www.python.org/"
            )
        )

    def test_observation(self):
        self.assertEqual(
            parse_browser_command("Read the page"),
            ("observe", None)
        )

    def test_close(self):
        self.assertEqual(
            parse_browser_command("Close browser"),
            ("close", None)
        )


if __name__ == "__main__":
    unittest.main()
