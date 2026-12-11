
import unittest

from sovereign.browser.intelligent_navigation import (
    shortlist_links,
    choose_link
)


class NavigationRankingTests(unittest.TestCase):

    def setUp(self):
        self.url = "https://www.python.org/"

        self.candidates = {
            "E001": {
                "label": "About",
                "href": self.url + "about/"
            },
            "E002": {
                "label": "Beginner's Guide",
                "href": self.url + "about/gettingstarted/"
            },
            "E003": {
                "label": "Downloads",
                "href": self.url + "downloads/"
            },
            "E004": {
                "label": "Docs",
                "href": self.url + "docs/"
            }
        }

    def rank(self, objective):
        return shortlist_links(
            self.candidates, objective, self.url
        )

    def snapshot(self):
        return {
            "url": self.url,
            "title": "Python",
            "elements": [
                dict(
                    element,
                    id=key,
                    tag="a",
                    navigation_candidate=True,
                    sensitive=False,
                    disabled=False
                )
                for key, element in self.candidates.items()
            ]
        }

    def test_general_definition(self):
        result = self.rank(
            "the main page explaining what Python is"
        )
        self.assertEqual(list(result), ["E001"])

    def test_irrelevant_objective(self):
        self.assertFalse(self.rank(
            "a page about nonexistent interplanetary submarine insurance"
        ))

    def test_download_synonym(self):
        self.assertEqual(
            list(self.rank("download Python")), ["E003"]
        )

    def test_documentation_synonym(self):
        self.assertEqual(
            list(self.rank("find Python documentation")), ["E004"]
        )

    def test_candidate_limit(self):
        candidates = {
            f"E{i:03d}": {
                "label": f"Tutorial {i}",
                "href": self.url + f"tutorial/{i}/"
            }
            for i in range(30)
        }

        self.assertEqual(
            len(shortlist_links(
                candidates, "find tutorials", self.url
            )),
            8
        )

    def test_valid_model_selection(self):
        result = choose_link(
            self.snapshot(),
            "the main page explaining what Python is",
            should_stop=lambda: False,
            model=lambda *a, **k: {"element_id": "E001"}
        )

        self.assertEqual(
            result["href"], self.url + "about/"
        )

    def test_outside_shortlist_rejected(self):
        with self.assertRaises(PermissionError):
            choose_link(
                self.snapshot(),
                "the main page explaining what Python is",
                should_stop=lambda: False,
                model=lambda *a, **k: {"element_id": "E003"}
            )

    def test_irrelevant_skips_model(self):
        def forbidden(*args, **kwargs):
            self.fail("Model must not be called.")

        with self.assertRaises(PermissionError):
            choose_link(
                self.snapshot(),
                "interplanetary submarine insurance",
                should_stop=lambda: False,
                model=forbidden
            )

    def test_cancelled_selection(self):
        with self.assertRaises(InterruptedError):
            choose_link(
                self.snapshot(),
                "find Python documentation",
                should_stop=lambda: True
            )

    def test_model_abstention(self):
        with self.assertRaises(PermissionError):
            choose_link(
                self.snapshot(),
                "find Python documentation",
                should_stop=lambda: False,
                model=lambda *a, **k: {"element_id": ""}
            )


if __name__ == "__main__":
    unittest.main()
