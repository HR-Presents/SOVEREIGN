import unittest

from unittest.mock import Mock

from playwright.sync_api import Error

from sovereign.browser.engine import BrowserEngine


class BrowserLifecycleTests(unittest.TestCase):

    def test_empty_session(self):

        engine = BrowserEngine()

        self.assertFalse(engine.session_alive())

    def test_closed_page(self):

        engine = BrowserEngine()

        engine.context = Mock()
        engine.page = Mock()
        engine.page.is_closed.return_value = True

        self.assertFalse(engine.session_alive())

    def test_disconnected_browser(self):

        engine = BrowserEngine()

        engine.context = Mock()
        engine.page = Mock()

        engine.context.browser.is_connected.return_value = False

        self.assertFalse(engine.session_alive())

    def test_recovery_after_closed_target(self):

        engine = BrowserEngine()

        engine.close = Mock()

        engine._navigate_once = Mock(
            side_effect=[
                Error(
                    "Target page, context or browser has been closed"
                ),
                {"navigation_verified": True}
            ]
        )

        result = engine.navigate("https://example.com/")

        self.assertTrue(result["navigation_verified"])
        self.assertEqual(engine._navigate_once.call_count, 2)
        engine.close.assert_called_once()

    def test_retry_is_bounded(self):

        engine = BrowserEngine()

        engine.close = Mock()

        engine._navigate_once = Mock(
            side_effect=Error(
                "Target page, context or browser has been closed"
            )
        )

        with self.assertRaises(Error):
            engine.navigate("https://example.com/")

        self.assertEqual(engine._navigate_once.call_count, 2)

    def test_unrelated_error_not_retried(self):

        engine = BrowserEngine()

        engine.close = Mock()

        engine._navigate_once = Mock(
            side_effect=Error("Navigation timeout")
        )

        with self.assertRaises(Error):
            engine.navigate("https://example.com/")

        engine.close.assert_not_called()

    def test_already_closed_context(self):

        engine = BrowserEngine()

        context = Mock()
        driver = Mock()

        context.close.side_effect = Error(
            "Target page, context or browser has been closed"
        )

        engine.context = context
        engine.playwright = driver

        engine.close()

        driver.stop.assert_called_once()

        self.assertIsNone(engine.context)
        self.assertIsNone(engine.playwright)

    def test_repeated_shutdown(self):

        engine = BrowserEngine()

        engine.close()
        engine.close()

        self.assertIsNone(engine.context)


if __name__ == "__main__":
    unittest.main()
