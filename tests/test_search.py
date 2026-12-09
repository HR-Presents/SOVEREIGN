import unittest

from urllib.parse import urlencode

from sovereign.browser.search import SearchEngine
from sovereign.browser.research import (
    ResearchEngine,
    parse_research_command
)


class SearchTests(unittest.TestCase):

    def test_automatic_research_command(self):

        self.assertEqual(
            parse_research_command(
                "Research Python applications"
            ),
            ("Python applications", [])
        )

    def test_search_redirect_extraction(self):

        destination = "https://www.python.org/about/"

        url = (
            "https://duckduckgo.com/l/?"
            + urlencode({"uddg": destination})
        )

        self.assertEqual(
            SearchEngine.extract_destination(url),
            destination
        )

    def test_unsafe_destination(self):

        self.assertIsNone(
            SearchEngine.extract_destination(
                "https://127.0.0.1/"
            )
        )

    def test_source_diversity(self):

        results = [
            {"url": "https://example.com/a"},
            {"url": "https://example.com/b"},
            {"url": "https://www.python.org/"}
        ]

        selected = SearchEngine.select_sources(results)

        self.assertEqual(len(selected), 2)

    def test_duplicate_findings_removed(self):

        sources = [{
            "id": 1,
            "url": "https://example.com/",
            "text": "Python is a high-level programming language."
        }]

        finding = {
            "claim": "Python is high-level.",
            "source_id": 1,
            "evidence": sources[0]["text"]
        }

        verified, rejected = ResearchEngine.verify_findings({
            "findings": [finding, finding]
        }, sources)

        self.assertEqual(len(verified), 1)
        self.assertEqual(rejected, 1)

    def test_negated_search(self):

        self.assertIsNone(
            parse_research_command(
                "Do not research Python"
            )
        )


if __name__ == "__main__":
    unittest.main()
