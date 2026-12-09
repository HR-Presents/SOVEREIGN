import unittest

from sovereign.browser.research import (
    ResearchEngine,
    parse_research_command
)


class ResearchTests(unittest.TestCase):

    def setUp(self):

        self.sources = [{
            "id": 1,
            "url": "https://example.com/",
            "text": "Python is a high-level programming language."
        }]

    def test_research_routing(self):

        result = parse_research_command(
            "Research Python using https://www.python.org/"
        )

        self.assertEqual(result[0], "Python")
        self.assertEqual(len(result[1]), 1)

    def test_negated_research(self):

        self.assertIsNone(parse_research_command(
            "Do not research Python using https://www.python.org/"
        ))

    def test_valid_quotation(self):

        result, rejected = ResearchEngine.verify_findings({
            "findings": [{
                "claim": "Python is high-level.",
                "source_id": 1,
                "evidence": self.sources[0]["text"]
            }]
        }, self.sources)

        self.assertEqual(len(result), 1)
        self.assertEqual(rejected, 0)

    def test_fabricated_quotation(self):

        result, rejected = ResearchEngine.verify_findings({
            "findings": [{
                "claim": "Fabricated claim.",
                "source_id": 1,
                "evidence": "This quotation does not exist."
            }]
        }, self.sources)

        self.assertEqual(result, [])
        self.assertEqual(rejected, 1)

    def test_unknown_source(self):

        result, rejected = ResearchEngine.verify_findings({
            "findings": [{
                "claim": "Unknown source.",
                "source_id": 99,
                "evidence": self.sources[0]["text"]
            }]
        }, self.sources)

        self.assertEqual(result, [])
        self.assertEqual(rejected, 1)

    def test_empty_evidence(self):

        result, rejected = ResearchEngine.verify_findings({
            "findings": [{
                "claim": "Unsupported claim.",
                "source_id": 1,
                "evidence": ""
            }]
        }, self.sources)

        self.assertEqual(result, [])
        self.assertEqual(rejected, 1)


if __name__ == "__main__":
    unittest.main()
