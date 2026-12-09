import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from sovereign.browser.observation import BrowserObservation
from sovereign.browser.navigation import (
    NavigationScope,
    ScopedNavigation,
)


SOURCE = "https://example.com/"
TARGET = "https://example.com/docs/"


class ScopedNavigationTests(unittest.TestCase):

    def setUp(self):
        self.engine = Mock()
        self.engine.allowed_hosts = {"example.com"}
        self.engine.page.url = SOURCE
        self.engine.page.is_closed.return_value = False
        self.engine.page.title.return_value = "Example"

        self.element = {
            "tag": "a",
            "type": "",
            "label": "Documentation",
            "href": TARGET,
            "disabled": False,
            "sensitive": False,
        }

        self.engine.page.evaluate.return_value = [self.element]

        self.observer = BrowserObservation(self.engine)
        self.snapshot = self.observer.capture()
        self.scope = NavigationScope.issue(SOURCE, TARGET)

        self.controller = ScopedNavigation(
            self.engine, self.observer, self.scope
        )

        def navigate(url):
            self.engine.page.url = url
            return {
                "url": url,
                "navigation_verified": True,
                "content_available": True,
                "title": "Documentation",
                "http_status": 200,
            }

        self.engine.navigate.side_effect = navigate

        resolver = patch(
            "sovereign.browser.navigation."
            "BrowserPolicy.resolve_public"
        )

        resolver.start()
        self.addCleanup(resolver.stop)

    def follow(self):
        return self.controller.follow(
            self.snapshot["snapshot_id"], "E001"
        )

    def test_verified_navigation(self):
        result = self.follow()
        self.assertTrue(result["navigation_verified"])
        self.engine.navigate.assert_called_once_with(TARGET)

    def test_single_use(self):
        self.follow()

        with self.assertRaises(PermissionError):
            self.follow()

        self.assertEqual(self.engine.navigate.call_count, 1)

    def test_cross_host_scope_denied(self):
        with self.assertRaises(PermissionError):
            NavigationScope.issue(
                SOURCE, "https://other.example/docs/"
            )

    def test_query_scope_denied(self):
        with self.assertRaises(PermissionError):
            NavigationScope.issue(SOURCE, TARGET + "?action=1")

    def test_fragment_scope_denied(self):
        with self.assertRaises(PermissionError):
            NavigationScope.issue(SOURCE, TARGET + "#section")

    def test_same_page_denied(self):
        with self.assertRaises(PermissionError):
            NavigationScope.issue(SOURCE, SOURCE)

    def test_wrong_destination_denied(self):
        self.controller.scope = NavigationScope.issue(
            SOURCE, "https://example.com/other/"
        )

        with self.assertRaises(PermissionError):
            self.follow()

        self.engine.navigate.assert_not_called()

    def test_expired_scope_denied(self):
        self.controller.scope = replace(
            self.scope, expires_at=0
        )

        with self.assertRaises(PermissionError):
            self.follow()

        self.engine.navigate.assert_not_called()

    def test_dom_destination_change_denied(self):
        self.engine.page.evaluate.return_value = [
            dict(self.element, href="https://example.com/other/")
        ]

        with self.assertRaises(PermissionError):
            self.follow()

        self.engine.navigate.assert_not_called()

    def test_dom_label_change_denied(self):
        self.engine.page.evaluate.return_value = [
            dict(self.element, label="Different link")
        ]

        with self.assertRaises(PermissionError):
            self.follow()

        self.engine.navigate.assert_not_called()

    def test_stale_snapshot_denied(self):
        self.observer.capture()

        with self.assertRaises(PermissionError):
            self.follow()

        self.engine.navigate.assert_not_called()

    def test_unverified_result_rejected(self):
        self.engine.navigate.side_effect = None
        self.engine.navigate.return_value = {
            "navigation_verified": False
        }

        with self.assertRaises(RuntimeError):
            self.follow()

        self.assertTrue(self.controller.consumed)

    def test_redirect_result_rejected(self):
        self.engine.navigate.side_effect = None
        self.engine.navigate.return_value = {
            "url": "https://example.com/other/",
            "navigation_verified": True,
            "content_available": True,
        }

        with self.assertRaises(RuntimeError):
            self.follow()

    def test_failed_navigation_cannot_replay(self):
        self.engine.navigate.side_effect = RuntimeError(
            "Network failure"
        )

        with self.assertRaises(RuntimeError):
            self.follow()

        with self.assertRaises(PermissionError):
            self.follow()

        self.assertEqual(self.engine.navigate.call_count, 1)

    def test_snapshot_invalidated_after_execution(self):
        self.follow()
        self.assertIsNone(self.observer.snapshot)

    def test_mismatched_observer_rejected(self):
        with self.assertRaises(ValueError):
            ScopedNavigation(
                Mock(), self.observer, self.scope
            )


if __name__ == "__main__":
    unittest.main()
