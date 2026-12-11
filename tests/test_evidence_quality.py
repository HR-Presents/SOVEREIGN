import unittest
from unittest.mock import Mock

from sovereign.agent.evidence import (
    informative_passage,
    EvidenceReasoner,
)


class EvidenceQualityTests(unittest.TestCase):

    def test_single_word_rejected(self):
        self.assertFalse(informative_passage("Python"))

    def test_navigation_label_rejected(self):
        self.assertFalse(informative_passage("Learn more"))

    def test_empty_passage_rejected(self):
        self.assertFalse(informative_passage(" "))

    def test_invalid_type_rejected(self):
        self.assertFalse(informative_passage(None))

    def test_short_heading_rejected(self):
        self.assertFalse(
            informative_passage("About Python Software")
        )

    def test_definition_retained(self):
        self.assertTrue(informative_passage(
            "Python is a high-level programming language."
        ))

    def test_negative_statement_retained(self):
        self.assertTrue(informative_passage(
            "This domain should not be used for monitoring."
        ))

    def test_unicode_statement_retained(self):
        self.assertTrue(informative_passage(
            "\u00c9ste es un ejemplo de texto informativo."
        ))

    def test_no_model_call_for_labels_only(self):
        reasoner = EvidenceReasoner()
        reasoner.opener = Mock()

        result = reasoner.analyze(
            "What is Python?",
            {
                "tool": "browser_observe",
                "status": "completed",
                "evidence": {
                    "url": "https://www.python.org/",
                    "text": "Python\nDownloads\nLearn more",
                    "content_available": True,
                },
            }
        )

        self.assertEqual(
            result["status"], "insufficient_evidence"
        )

        reasoner.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
