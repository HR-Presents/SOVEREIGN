import io
import json
import unittest

from unittest.mock import Mock

from sovereign.browser.research import ResearchEngine
from sovereign.intelligence.response import InferenceResponseError


def frame(content="", done=False, reason="stop"):
    event = {
        "done": done,
        "message": {"content": content},
    }

    if done:
        event["done_reason"] = reason

    return json.dumps(event).encode("utf-8") + b"\n"


class ResearchResponseSecurityTests(unittest.TestCase):

    def setUp(self):
        self.browser = Mock()
        self.engine = ResearchEngine(self.browser)
        self.engine.opener = Mock()

        self.sources = [{
            "id": 1,
            "url": "https://example.com/",
            "text": "Python is a high-level programming language.",
        }]

    def analyze_raw(self, raw):
        self.engine.opener.open.return_value = io.BytesIO(raw)

        return self.engine.analyze(
            "What is Python?",
            self.sources,
        )

    def analyze_selection(self, selection):
        return self.analyze_raw(
            frame(json.dumps(selection)) +
            frame(done=True)
        )

    def test_valid_selection(self):
        result = self.analyze_selection({
            "passage": 1,
            "claim": "Python is high-level.",
        })

        accepted, rejected = self.engine.verify_findings(
            result, self.sources
        )

        self.assertEqual(len(accepted), 1)
        self.assertEqual(rejected, 0)
        self.assertTrue(accepted[0]["quotation_verified"])
        self.assertEqual(
            accepted[0]["evidence"],
            self.sources[0]["text"],
        )

    def test_no_relevant_passage(self):
        result = self.analyze_selection({
            "passage": 0,
            "claim": "",
        })

        self.assertEqual(result["findings"], [])

    def test_invalid_passage_identifiers(self):
        for value in (True, False, -1, 99, "1", 1.0, None):
            with self.subTest(value=value):
                result = self.analyze_selection({
                    "passage": value,
                    "claim": "Python is high-level.",
                })

                self.assertEqual(result["findings"], [])

    def test_invalid_claim_types(self):
        for value in (None, 123, [], {}, "", "   "):
            with self.subTest(value=value):
                result = self.analyze_selection({
                    "passage": 1,
                    "claim": value,
                })

                self.assertEqual(result["findings"], [])

    def test_claim_character_limit(self):
        result = self.analyze_selection({
            "passage": 1,
            "claim": "x" * 301,
        })

        self.assertEqual(result["findings"], [])

    def test_claim_word_limit(self):
        result = self.analyze_selection({
            "passage": 1,
            "claim": " ".join(["word"] * 21),
        })

        self.assertEqual(result["findings"], [])

    def test_additional_fields_rejected(self):
        with self.assertRaises(ValueError):
            self.analyze_selection({
                "passage": 1,
                "claim": "Python is high-level.",
                "evidence": "Invented quotation.",
            })

    def test_missing_fields_rejected(self):
        with self.assertRaises(ValueError):
            self.analyze_selection({"passage": 1})

    def test_duplicate_keys_rejected(self):
        with self.assertRaises(InferenceResponseError):
            self.analyze_raw(
                frame('{"passage":1,"passage":2,"claim":"Python"}')
                + frame(done=True)
            )

    def test_malformed_selection_rejected(self):
        with self.assertRaises(InferenceResponseError):
            self.analyze_raw(
                frame("not valid JSON") +
                frame(done=True)
            )

    def test_incomplete_stream_rejected(self):
        with self.assertRaises(InferenceResponseError):
            self.analyze_raw(
                frame('{"passage":1,"claim":"Python"}')
            )

    def test_truncated_stream_rejected(self):
        with self.assertRaises(InferenceResponseError):
            self.analyze_raw(
                frame('{"passage":1,"claim":"Python"}')
                + frame(done=True, reason="length")
            )

    def test_provider_error_rejected(self):
        with self.assertRaises(InferenceResponseError):
            self.analyze_raw(
                b'{"error":"Provider unavailable"}\n'
            )

    def test_output_limit_enforced(self):
        with self.assertRaises(RuntimeError):
            self.analyze_raw(
                frame("x" * 4001) +
                frame(done=True)
            )

    def test_no_usable_evidence_skips_inference(self):
        self.sources[0]["text"] = "Short."

        result = self.engine.analyze(
            "What is Python?",
            self.sources,
        )

        self.assertEqual(result["findings"], [])
        self.engine.opener.open.assert_not_called()

    def test_claim_accuracy_not_implied_by_quotation(self):
        result = self.analyze_selection({
            "passage": 1,
            "claim": "Python was invented in 2026.",
        })

        accepted, rejected = self.engine.verify_findings(
            result, self.sources
        )

        self.assertEqual(len(accepted), 1)
        self.assertTrue(accepted[0]["quotation_verified"])
        self.assertIn(
            "not independently verified",
            result["limitations"],
        )


if __name__ == "__main__":
    unittest.main()
