import unittest

from copy import deepcopy

from sovereign.browser.ranking import BrowserRelevanceRanker


class BrowserRankingTests(unittest.TestCase):

    def candidate(self, reference, label, path):

        return {
            "id": reference,
            "label": label,
            "path": path,
            "destination": "https://example.com" + path,
        }

    def setUp(self):

        self.ranker = BrowserRelevanceRanker()

        self.candidates = {
            "E001": self.candidate(
                "E001", "Company news", "/news/"
            ),
            "E002": self.candidate(
                "E002", "Downloads", "/downloads/"
            ),
            "E003": self.candidate(
                "E003", "About", "/about/"
            ),
            "E004": self.candidate(
                "E004", "Getting Started",
                "/about/gettingstarted/"
            ),
        }

    def test_download_relevance(self):

        result = self.ranker.rank(
            "Find the downloads page",
            self.candidates,
        )

        self.assertEqual(next(iter(result)), "E002")

    def test_about_relevance(self):

        result = self.ranker.rank(
            "Find the main About page",
            self.candidates,
        )

        self.assertEqual(next(iter(result)), "E003")

    def test_plural_normalization(self):

        self.assertEqual(
            self.ranker.tokens("Downloads"),
            self.ranker.tokens("download"),
        )

    def test_path_evidence(self):

        candidates = {
            "E001": self.candidate(
                "E001", "Click here", "/documentation/"
            ),
            "E002": self.candidate(
                "E002", "News", "/news/"
            ),
        }

        result = self.ranker.rank(
            "Find documentation", candidates
        )

        self.assertEqual(next(iter(result)), "E001")

    def test_bounded_shortlist(self):

        candidates = {
            f"E{i:03d}": self.candidate(
                f"E{i:03d}", f"Article {i}",
                f"/articles/{i}/"
            )
            for i in range(100)
        }

        result = self.ranker.rank(
            "Find articles", candidates
        )

        self.assertEqual(len(result), 8)

    def test_original_references_preserved(self):

        result = self.ranker.rank(
            "Find downloads", self.candidates
        )

        self.assertTrue(
            set(result).issubset(self.candidates)
        )

    def test_no_mutation(self):

        original = deepcopy(self.candidates)

        self.ranker.rank(
            "Find downloads", self.candidates
        )

        self.assertEqual(self.candidates, original)

    def test_empty_candidates(self):

        self.assertEqual(
            self.ranker.rank("Find downloads", {}),
            {},
        )

    def test_deterministic_order(self):

        first = self.ranker.rank(
            "Find information", self.candidates
        )

        second = self.ranker.rank(
            "Find information", self.candidates
        )

        self.assertEqual(
            list(first), list(second)
        )

    def test_shallow_destination_preferred_on_tie(self):

        candidates = {
            "E001": self.candidate(
                "E001", "Downloads", "/downloads/archive/"
            ),
            "E002": self.candidate(
                "E002", "Downloads", "/downloads/"
            ),
        }

        result = self.ranker.rank(
            "Find downloads", candidates
        )

        self.assertEqual(next(iter(result)), "E002")


if __name__ == "__main__":
    unittest.main()
