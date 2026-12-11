import unittest
from unittest.mock import Mock, patch

from playwright.sync_api import Error
from sovereign.browser.engine import BrowserEngine
from sovereign.browser.transport import TransportResponse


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

    def test_next_navigation_closes_intercepted_context(self):
        context = self.engine.context
        self.engine._mark_recovery()

        self.engine._navigate_once = Mock(
            return_value={"navigation_verified": True}
        )

        result = self.engine.navigate("https://example.com/")

        self.assertTrue(result["navigation_verified"])
        context.unroute_all.assert_not_called()
        context.close.assert_called_once()
        self.assertFalse(self.engine._recovery_required)

    def test_closed_response_delivery_safe(self):
        self.route.fulfill.side_effect = Error(
            "Target page, context or browser has been closed"
        )

        self.route.abort.side_effect = Error(
            "Target page, context or browser has been closed"
        )

        self.engine.guard_request(self.route)

        self.route.fulfill.assert_called_once()
        self.route.abort.assert_called_once()
        self.route.continue_.assert_not_called()
        self.assertEqual(self.engine._active_requests, 0)

    def test_closed_abort_safe(self):
        self.route.request.method = "POST"
        self.route.abort.side_effect = Error(
            "Target page, context or browser has been closed"
        )

        self.engine.guard_request(self.route)
        self.transport.fetch.assert_not_called()

    def test_stale_generation_denied(self):
        def fetch(*args, **kwargs):
            self.engine._revoke_scope()
            self.engine.allowed_hosts = {"example.com"}
            return self.response

        self.transport.fetch.side_effect = fetch

        self.engine.guard_request(self.route)

        self.route.fulfill.assert_not_called()
        self.route.abort.assert_called_once()
        self.transport.fetch.assert_called_once()

    def test_inactive_page_denied(self):
        self.route.request.frame.page = Mock()

        self.engine.guard_request(self.route)

        self.transport.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_recovery_pending_denies_requests(self):
        self.engine._mark_recovery()

        self.engine.guard_request(self.route)

        self.transport.fetch.assert_not_called()
        self.route.abort.assert_called_once()

    def test_generation_changes_on_revocation(self):
        previous = self.engine._generation

        self.engine._revoke_scope()

        self.assertGreater(
            self.engine._generation, previous
        )
        self.assertFalse(self.engine.allowed_hosts)


    def test_shutdown_revokes_before_context_close(self):
        context = self.engine.context

        def closing():
            self.assertFalse(self.engine.allowed_hosts)
            self.assertTrue(self.engine._recovery_required)

            self.engine.guard_request(self.route)

            self.transport.fetch.assert_not_called()
            self.route.abort.assert_called_once()

        context.close.side_effect = closing
        self.engine.close()

        context.unroute_all.assert_not_called()
        context.close.assert_called_once()
        self.assertFalse(self.engine._recovery_required)

    def test_active_request_counter_returns_to_zero(self):
        self.engine.guard_request(self.route)
        self.assertEqual(self.engine._active_requests, 0)

    def test_active_counter_recovers_after_fetch_error(self):
        self.transport.fetch.side_effect = RuntimeError(
            "Network failure"
        )
        self.engine.guard_request(self.route)
        self.assertEqual(self.engine._active_requests, 0)

    def test_shutdown_drains_active_handler(self):
        context = self.engine.context
        page = self.engine.page
        context.pages = [page]
        self.engine._active_requests = 1

        def finish_handler(milliseconds):
            self.assertTrue(self.engine._recovery_required)
            self.assertFalse(self.engine.allowed_hosts)
            self.engine._active_requests = 0

        page.wait_for_timeout.side_effect = finish_handler

        self.engine.close()

        page.wait_for_timeout.assert_called_once_with(25)
        context.unroute_all.assert_not_called()
        context.close.assert_called_once()

    def test_failed_shutdown_retains_recovery_state(self):
        self.engine.context.close.side_effect = Error(
            "Unexpected shutdown failure"
        )

        with self.assertRaises(Error):
            self.engine.close()

        self.assertTrue(self.engine._recovery_required)
        self.assertFalse(self.engine.allowed_hosts)


if __name__ == "__main__":
    unittest.main()
