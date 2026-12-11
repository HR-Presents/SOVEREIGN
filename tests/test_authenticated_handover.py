
import unittest
from unittest.mock import Mock

from sovereign.browser.authenticated_engine import AuthenticatedEngine


class AuthenticatedHandoverTests(unittest.TestCase):

    def setUp(self):
        self.url = "https://example.com/"
        self.engine = AuthenticatedEngine(
            self.url, approved=True, transport=Mock()
        )
        self.engine.page = Mock()
        self.engine.page.url = self.url
        self.engine.page.is_closed.return_value = False

    def navigate(self, status=200, delivered=True):
        def goto(*args, **kwargs):
            self.engine.delivered = delivered
            return Mock(status=status)

        self.engine.page.goto.side_effect = goto
        return self.engine.navigate(self.url, approved=True)

    def test_delivery_alone_insufficient(self):
        self.engine.delivered = True

        with self.assertRaises(PermissionError):
            self.engine.handover(approved=True)

    def test_verified_navigation_allows_handover(self):
        self.assertTrue(self.navigate()["navigation_verified"])
        self.engine.handover(approved=True)
        self.assertEqual(self.engine.scope.state, "authorized")

    def test_http_error_blocks_handover(self):
        self.assertFalse(self.navigate(401)["navigation_verified"])

        with self.assertRaises(PermissionError):
            self.engine.handover(approved=True)

    def test_changed_page_blocks_handover(self):
        self.navigate()
        self.engine.page.url = self.url + "other/"

        with self.assertRaises(PermissionError):
            self.engine.handover(approved=True)

    def test_failed_navigation_invalidates_previous_verification(self):
        self.navigate()
        self.navigate(500)

        with self.assertRaises(PermissionError):
            self.engine.handover(approved=True)

    def test_close_invalidates_verification(self):
        self.navigate()
        self.engine.close()
        self.assertIsNone(self.engine.verified_url)
