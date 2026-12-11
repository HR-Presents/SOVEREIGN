
import unittest
from unittest.mock import Mock

from sovereign.browser.authenticated_engine import AuthenticatedEngine


class AuthenticatedEngineTests(unittest.TestCase):

    def setUp(self):
        self.url = "https://example.com/"
        self.engine = AuthenticatedEngine(
            self.url,
            approved=True,
            transport=Mock()
        )

        self.engine.page = Mock()
        self.engine.page.url = self.url
        self.engine.page.is_closed.return_value = False

        self.engine.gateway.deliver = Mock(return_value=True)

        self.route = Mock()
        request = self.route.request
        request.url = self.url
        request.method = "GET"
        request.frame = self.engine.page.main_frame
        request.frame.page = self.engine.page
        request.resource_type = "document"
        request.is_navigation_request.return_value = True
        request.redirected_from = None

    def test_initial_manual_state(self):
        self.assertEqual(self.engine.scope.state, "manual")

    def test_initial_denial(self):
        with self.assertRaises(PermissionError):
            AuthenticatedEngine(self.url, approved=False)

    def test_no_pending_request_denied(self):
        self.engine.guard_request(self.route)
        self.route.abort.assert_called_once()
        self.engine.gateway.deliver.assert_not_called()

    def test_exact_request_allowed(self):
        self.engine.pending = ("GET", self.url)
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_called_once()
        self.assertIsNone(self.engine.pending)

    def test_request_replay_denied(self):
        self.engine.pending = ("GET", self.url)
        self.engine.guard_request(self.route)
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_called_once()
        self.route.abort.assert_called_once()

    def test_wrong_destination_denied(self):
        self.engine.pending = ("GET", self.url + "other/")
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_not_called()

    def test_wrong_method_denied(self):
        self.engine.pending = ("GET", self.url)
        self.route.request.method = "POST"
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_not_called()

    def test_subresource_denied(self):
        self.engine.pending = ("GET", self.url)
        self.route.request.resource_type = "script"
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_not_called()

    def test_foreign_page_denied(self):
        self.engine.pending = ("GET", self.url)
        self.route.request.frame.page = Mock()
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_not_called()

    def test_subframe_denied(self):
        self.engine.pending = ("GET", self.url)
        self.route.request.frame = Mock()
        self.route.request.frame.page = self.engine.page
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_not_called()

    def test_redirect_denied(self):
        self.engine.pending = ("GET", self.url)
        self.route.request.redirected_from = Mock()
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_not_called()

    def test_cancelled_request_denied(self):
        self.engine.pending = ("GET", self.url)
        self.engine.should_stop = lambda: True
        self.engine.guard_request(self.route)
        self.engine.gateway.deliver.assert_not_called()

    def test_unverified_handover_denied(self):
        with self.assertRaises(PermissionError):
            self.engine.handover(approved=True)

    def test_handover(self):
        self.engine.delivered = True
        self.engine.verified_url = self.url
        self.engine.handover(approved=True)
        self.assertEqual(self.engine.scope.state, "authorized")

    def test_pause(self):
        self.engine.delivered = True
        self.engine.verified_url = self.url
        self.engine.handover(approved=True)
        self.engine.pause()
        self.assertEqual(self.engine.scope.state, "manual")

    def test_popup_closed(self):
        popup = Mock()
        self.engine.guard_page(popup)
        popup.close.assert_called_once()

    def test_close_revokes_session(self):
        self.engine.close()
        self.assertEqual(self.engine.scope.state, "revoked")
        self.assertIsNone(self.engine.page)

    def test_navigation_denial(self):
        with self.assertRaises(PermissionError):
            self.engine.navigate(self.url, approved=False)

        self.engine.page.goto.assert_not_called()

    def test_navigation_success(self):
        def goto(*args, **kwargs):
            self.engine.delivered = True
            return Mock(status=200)

        self.engine.page.goto.side_effect = goto

        result = self.engine.navigate(self.url, approved=True)
        self.assertTrue(result["navigation_verified"])

    def test_navigation_without_delivery_unverified(self):
        self.engine.page.goto.return_value = Mock(status=200)
        result = self.engine.navigate(self.url, approved=True)
        self.assertFalse(result["navigation_verified"])


if __name__ == "__main__":
    unittest.main()
