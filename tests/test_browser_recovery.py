import unittest
from unittest.mock import Mock, patch

from playwright.sync_api import Error
from sovereign.browser.engine import BrowserEngine


class BrowserRecoveryTests(unittest.TestCase):

    def setUp(self):
        self.engine = BrowserEngine()
        self.engine.context = Mock()
        self.engine.page = Mock()
        self.engine.allowed_hosts = {"example.com"}

        self.route = Mock()
        self.route.request.frame.page = self.engine.page
        self.route.request.method = "GET"
        self.route.request.url = "https://example.com/"

        self.response = self.route.fetch.return_value
        self.response.status = 200

        resolver = patch(
            "sovereign.browser.engine."
            "BrowserPolicy.resolve_public",
            return_value={"93.184.216.34"}
        )

        resolver.start()
        self.addCleanup(resolver.stop)

    def test_rejection_defers_recovery(self):
        self.engine._navigate_once = Mock(
            side_effect=Error("net::ERR_BLOCKED_BY_CLIENT")
        )

        with self.assertRaises(Error):
            self.engine.navigate("https://example.com/")

        self.assertTrue(self.engine._recovery_required)
        self.assertFalse(self.engine.allowed_hosts)
        self.engine.context.close.assert_not_called()
        self.engine._navigate_once.assert_called_once()

    def test_error_page_marks_recovery(self):
        self.engine._navigate_once = Mock(
            side_effect=Error(
                "interrupted by chrome-error://chromewebdata/"
            )
        )

        with self.assertRaises(Error):
            self.engine.navigate("https://example.com/")

        self.assertTrue(self.engine._recovery_required)

    def test_next_navigation_drains_old_context(self):
        context = self.engine.context
        self.engine._mark_recovery()

        self.engine._navigate_once = Mock(
            return_value={"navigation_verified": True}
        )

        result = self.engine.navigate("https://example.com/")

        self.assertTrue(result["navigation_verified"])
        context.unroute_all.assert_called_once_with(
            behavior="wait"
        )
        context.close.assert_called_once()
        self.assertFalse(self.engine._recovery_required)

    def test_closed_response_disposal_safe(self):
        self.response.dispose.side_effect = Error(
            "Target page, context or browser has been closed"
        )

        self.engine.guard_request(self.route)

        self.route.fulfill.assert_called_once()
        self.route.continue_.assert_not_called()

    def test_closed_abort_safe(self):
        self.route.request.method = "POST"
        self.route.abort.side_effect = Error(
            "Target page, context or browser has been closed"
        )

        self.engine.guard_request(self.route)
        self.route.fetch.assert_not_called()

    def test_stale_generation_denied(self):
        def fetch(**kwargs):
            self.engine._revoke_scope()
            self.engine.allowed_hosts = {"example.com"}
            return self.response

        self.route.fetch.side_effect = fetch

        self.engine.guard_request(self.route)

        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()
        self.response.dispose.assert_called_once()

    def test_inactive_page_denied(self):
        self.route.request.frame.page = Mock()

        self.engine.guard_request(self.route)

        self.route.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_recovery_pending_denies_requests(self):
        self.engine._mark_recovery()

        self.engine.guard_request(self.route)

        self.route.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_generation_changes_on_revocation(self):
        previous = self.engine._generation

        self.engine._revoke_scope()

        self.assertGreater(
            self.engine._generation, previous
        )
        self.assertFalse(self.engine.allowed_hosts)


if __name__ == "__main__":
    unittest.main()
