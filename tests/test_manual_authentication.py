
import unittest
from unittest.mock import Mock

from sovereign.browser.authenticated_engine import AuthenticatedEngine
from sovereign.browser.manual_authentication import ManualAuthentication


class ManualAuthenticationTests(unittest.TestCase):

    def setUp(self):
        self.url = "https://example.com/"
        self.endpoint = self.url + "login/"
        self.engine = AuthenticatedEngine(
            self.url, approved=True, transport=Mock()
        )

        self.engine.page = Mock()
        self.engine.page.url = self.url
        self.engine.page.is_closed.return_value = False
        self.engine.delivered = True
        self.engine.verified_url = self.url

        self.auth = ManualAuthentication(self.engine)

    def validate(self, endpoint=None, approved=True, stopped=False):
        return self.auth.validate(
            endpoint or self.endpoint,
            approved,
            lambda: stopped
        )

    def test_manual_endpoint_allowed(self):
        self.assertIs(self.validate(), self.engine.page)

    def test_approval_required(self):
        with self.assertRaises(PermissionError):
            self.validate(approved=False)

    def test_cancellation(self):
        with self.assertRaises(PermissionError):
            self.validate(stopped=True)

    def test_cross_host_denied(self):
        with self.assertRaises(PermissionError):
            self.validate("https://python.org/login/")

    def test_query_denied(self):
        with self.assertRaises(PermissionError):
            self.validate(self.endpoint + "?next=home")

    def test_fragment_denied(self):
        with self.assertRaises(PermissionError):
            self.validate(self.endpoint + "#login")

    def test_unverified_page_denied(self):
        self.engine.verified_url = None

        with self.assertRaises(PermissionError):
            self.validate()

    def test_stale_page_denied(self):
        self.engine.page.url = self.url + "changed/"

        with self.assertRaises(PermissionError):
            self.validate()

    def test_pending_request_denied(self):
        self.engine.pending = ("GET", self.url)

        with self.assertRaises(PermissionError):
            self.validate()

    def test_parallel_authentication_denied(self):
        self.auth.running = True

        with self.assertRaises(PermissionError):
            self.validate()

    def test_automated_login_denied(self):
        self.engine.handover(approved=True)

        with self.assertRaises(PermissionError):
            self.validate()

    def test_revoked_session_denied(self):
        self.engine.scope.revoke()

        with self.assertRaises(PermissionError):
            self.validate()

    def test_invalid_timeout(self):
        for timeout in (0, 121, True, "120"):
            with self.assertRaises(ValueError):
                self.auth.run(
                    self.endpoint,
                    approved=True,
                    timeout=timeout
                )

    def test_failure_cleans_pending_authorization(self):
        self.engine.page.bring_to_front.side_effect = RuntimeError()

        result = self.auth.run(
            self.endpoint, approved=True
        )

        self.assertFalse(result["submission_verified"])
        self.assertFalse(result["authentication_verified"])
        self.assertIsNone(self.engine.pending)
        self.assertIsNone(self.engine.verified_url)
        self.assertFalse(self.auth.running)
        self.assertFalse(self.engine.should_stop())


if __name__ == "__main__":
    unittest.main()
