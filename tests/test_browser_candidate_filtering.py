import unittest

from sovereign.browser.planner import BrowserActionPlanner
from sovereign.browser.navigation import NavigationScope


class CandidateFilteringTests(unittest.TestCase):

    def snapshot(self, *urls):

        return {
            "snapshot_id": "filter-test",
            "observation_only": True,
            "url": "https://example.com/",
            "title": "Example",
            "elements": [
                {
                    "id": f"E{i:03d}",
                    "tag": "a",
                    "label": "Example link",
                    "href": url,
                    "navigation_candidate": True,
                    "disabled": False,
                    "sensitive": False,
                }
                for i, url in enumerate(urls, 1)
            ],
        }

    def test_empty_fragment(self):

        snapshot = self.snapshot(
            "https://example.com/#"
        )

        self.assertEqual(
            BrowserActionPlanner.candidates(snapshot), {}
        )

    def test_empty_query(self):

        snapshot = self.snapshot(
            "https://example.com/about?"
        )

        self.assertEqual(
            BrowserActionPlanner.candidates(snapshot), {}
        )

    def test_duplicate_destinations(self):

        snapshot = self.snapshot(
            "https://example.com/about/",
            "https://example.com/about/",
        )

        candidates = BrowserActionPlanner.candidates(
            snapshot
        )

        self.assertEqual(list(candidates), ["E001"])

    def test_distinct_destinations_preserved(self):

        snapshot = self.snapshot(
            "https://example.com/about/",
            "https://example.com/downloads/",
        )

        self.assertEqual(
            len(BrowserActionPlanner.candidates(snapshot)),
            2
        )

    def test_scope_empty_fragment_denied(self):

        with self.assertRaises(
            (ValueError, PermissionError)
        ):
            NavigationScope.issue(
                "https://example.com/",
                "https://example.com/about/#",
            )

    def test_scope_empty_query_denied(self):

        with self.assertRaises(
            (ValueError, PermissionError)
        ):
            NavigationScope.issue(
                "https://example.com/",
                "https://example.com/about/?",
            )


if __name__ == "__main__":
    unittest.main()
