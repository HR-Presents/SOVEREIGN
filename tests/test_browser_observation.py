import unittest

from unittest.mock import Mock, patch

from sovereign.browser.observation import BrowserObservation


def link(href="https://example.com/docs"):
    return {
        "tag": "a",
        "type": "",
        "label": "Documentation",
        "href": href,
        "disabled": False,
        "sensitive": False,
    }


class BrowserObservationTests(unittest.TestCase):

    def setUp(self):
        self.engine = Mock()
        self.engine.allowed_hosts = {"example.com"}
        self.engine.page = Mock()
        self.engine.page.is_closed.return_value = False
        self.engine.page.url = "https://example.com/"
        self.engine.page.title.return_value = "Example"
        self.engine.page.evaluate.return_value = [link()]
        self.observation = BrowserObservation(self.engine)

    def test_capture(self):
        result = self.observation.capture()
        self.assertTrue(result["observation_only"])
        self.assertEqual(result["elements"][0]["id"], "E001")
        self.assertTrue(
            result["elements"][0]["navigation_candidate"]
        )

    def test_external_link_not_eligible(self):
        self.engine.page.evaluate.return_value = [
            link("https://other.example/docs")
        ]
        result = self.observation.capture()
        self.assertFalse(
            result["elements"][0]["navigation_candidate"]
        )

    def test_unsafe_scheme_removed(self):
        self.engine.page.evaluate.return_value = [
            link("javascript:alert(1)")
        ]
        result = self.observation.capture()
        self.assertIsNone(result["elements"][0]["href"])

    def test_sensitive_input_redacted(self):
        self.engine.page.evaluate.return_value = [{
            "tag": "input",
            "type": "password",
            "label": "secret",
            "href": None,
            "disabled": False,
            "sensitive": True,
        }]
        result = self.observation.capture()
        element = result["elements"][0]
        self.assertTrue(element["sensitive"])
        self.assertEqual(element["label"], "")
        self.assertFalse(element["navigation_candidate"])

    def test_disabled_link_not_eligible(self):
        item = link()
        item["disabled"] = True
        self.engine.page.evaluate.return_value = [item]
        result = self.observation.capture()
        self.assertFalse(
            result["elements"][0]["navigation_candidate"]
        )

    def test_element_limit(self):
        self.engine.page.evaluate.return_value = [
            link() for _ in range(150)
        ]
        result = self.observation.capture()
        self.assertEqual(len(result["elements"]), 100)
        self.assertTrue(result["may_be_truncated"])

    def test_reference_resolution(self):
        result = self.observation.capture()
        element = self.observation.resolve_reference(
            result["snapshot_id"], "E001"
        )
        self.assertEqual(element["label"], "Documentation")

    def test_unknown_reference_denied(self):
        result = self.observation.capture()
        with self.assertRaises(PermissionError):
            self.observation.resolve_reference(
                result["snapshot_id"], "E999"
            )

    def test_old_snapshot_denied(self):
        first = self.observation.capture()
        self.observation.capture()
        with self.assertRaises(PermissionError):
            self.observation.resolve_reference(
                first["snapshot_id"], "E001"
            )

    def test_changed_url_denied(self):
        result = self.observation.capture()
        self.engine.page.url = "https://example.com/changed"
        with self.assertRaises(PermissionError):
            self.observation.resolve_reference(
                result["snapshot_id"], "E001"
            )

    def test_expired_snapshot_denied(self):
        result = self.observation.capture()
        self.observation._created -= 31
        with self.assertRaises(PermissionError):
            self.observation.resolve_reference(
                result["snapshot_id"], "E001"
            )

    def test_unauthorized_page_denied(self):
        self.engine.page.url = "https://other.example/"
        with self.assertRaises(PermissionError):
            self.observation.capture()
        self.engine.page.evaluate.assert_not_called()

    def test_closed_page_denied(self):
        self.engine.page.is_closed.return_value = True
        with self.assertRaises(RuntimeError):
            self.observation.capture()

    def test_snapshot_mutation_isolated(self):
        result = self.observation.capture()
        result["elements"][0]["href"] = "https://other.example/"
        element = self.observation.resolve_reference(
            result["snapshot_id"], "E001"
        )
        self.assertEqual(
            element["href"], "https://example.com/docs"
        )

    def test_page_change_during_capture(self):
        def changed(script):
            self.engine.page.url = "https://example.com/changed"
            return [link()]

        self.engine.page.evaluate.side_effect = changed

        with self.assertRaises(RuntimeError):
            self.observation.capture()

        self.assertIsNone(self.observation.snapshot)

    def test_no_input_values_collected(self):
        from sovereign.browser.observation import ELEMENT_SCRIPT

        self.assertNotIn("node.value", ELEMENT_SCRIPT)
        self.assertNotIn("document.cookie", ELEMENT_SCRIPT)

    def test_invalidation(self):
        result = self.observation.capture()
        self.observation.invalidate()

        with self.assertRaises(RuntimeError):
            self.observation.resolve_reference(
                result["snapshot_id"], "E001"
            )


if __name__ == "__main__":
    unittest.main()
