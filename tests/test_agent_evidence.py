import io
import json
import unittest
from unittest.mock import Mock

from sovereign.agent.evidence import (
    EvidenceReasoner,
    extract_evidence,
    select_passages,
    validate_selection,
    validate_question,
    unique_object,
    tokenize,
)


TEXT = (
    "This domain is for documentation examples.\n"
    "It is not a service. Avoid using it for monitoring.\n"
    "Additional information is unavailable."
)


def record():
    return {
        "tool": "browser_observe",
        "status": "completed",
        "evidence": {
            "url": "https://example.com/",
            "text": TEXT,
            "content_available": True,
        }
    }


class EvidenceTests(unittest.TestCase):

    def test_verified_source(self):
        url, text = extract_evidence(record())
        self.assertEqual(url, "https://example.com/")
        self.assertEqual(text, TEXT)

    def test_failed_execution_denied(self):
        item = record()
        item["status"] = "failed"
        with self.assertRaises(PermissionError):
            extract_evidence(item)

    def test_wrong_capability_denied(self):
        item = record()
        item["tool"] = "open_app"
        with self.assertRaises(PermissionError):
            extract_evidence(item)

    def test_missing_content_denied(self):
        item = record()
        item["evidence"]["content_available"] = False
        with self.assertRaises(ValueError):
            extract_evidence(item)

    def test_empty_content_denied(self):
        item = record()
        item["evidence"]["text"] = " "
        with self.assertRaises(ValueError):
            extract_evidence(item)

    def test_oversized_content_denied(self):
        item = record()
        item["evidence"]["text"] = "x" * 16001
        with self.assertRaises(ValueError):
            extract_evidence(item)

    def test_unsafe_source_denied(self):
        item = record()
        item["evidence"]["url"] = "https://127.0.0.1/"
        with self.assertRaises((ValueError, PermissionError)):
            extract_evidence(item)

    def test_unverified_navigation_denied(self):
        item = record()
        item["tool"] = "browser_navigate"
        with self.assertRaises(ValueError):
            extract_evidence(item)

    def test_question_limit(self):
        with self.assertRaises(ValueError):
            validate_question("x" * 501)

    def test_empty_question_denied(self):
        with self.assertRaises(ValueError):
            validate_question(" ")

    def test_unicode_tokens_preserved(self):
        self.assertIn(
            "\u0645\u0631\u0627\u0642\u0628\u0629",
            tokenize("\u0645\u0631\u0627\u0642\u0628\u0629")
        )

    def test_relevance_order(self):
        passages = select_passages(
            "Should it be used for monitoring?", TEXT
        )
        self.assertIn("monitoring", passages[0]["text"])

    def test_passage_limit(self):
        text = "\n".join(
            f"Distinct passage {i}" for i in range(50)
        )
        self.assertLessEqual(
            len(select_passages("passage", text)), 8
        )

    def test_passage_length(self):
        passages = select_passages("text", "x" * 1500)
        self.assertTrue(all(
            len(item["text"]) <= 400
            for item in passages
        ))

    def test_duplicate_passages_removed(self):
        passages = select_passages(
            "example", "example\nexample\nexample"
        )
        self.assertEqual(len(passages), 1)

    def test_original_offsets(self):
        original = "  First line  \n  Second line  "
        for item in select_passages("line", original):
            self.assertEqual(
                original[item["start"]:item["end"]],
                item["text"]
            )

    def test_valid_selection(self):
        passages = select_passages("monitoring", TEXT)
        result = validate_selection(
            {"passage_id": 1}, passages, TEXT
        )
        self.assertIn("monitoring", result["text"])

    def test_abstention(self):
        self.assertIsNone(validate_selection(
            {"passage_id": 0}, [], TEXT
        ))

    def test_unknown_reference(self):
        with self.assertRaises(ValueError):
            validate_selection(
                {"passage_id": 99}, [], TEXT
            )

    def test_boolean_reference_denied(self):
        with self.assertRaises(ValueError):
            validate_selection(
                {"passage_id": True}, [], TEXT
            )

    def test_string_reference_denied(self):
        with self.assertRaises(ValueError):
            validate_selection(
                {"passage_id": "1"}, [], TEXT
            )

    def test_extra_action_denied(self):
        with self.assertRaises(ValueError):
            validate_selection({
                "passage_id": 0,
                "action": "execute"
            }, [], TEXT)

    def test_modified_quotation_denied(self):
        passages = select_passages("monitoring", TEXT)
        passages[0]["text"] = "Fabricated evidence"

        with self.assertRaises(ValueError):
            validate_selection(
                {"passage_id": 1}, passages, TEXT
            )

    def test_duplicate_json_denied(self):
        with self.assertRaises(ValueError):
            unique_object([
                ("passage_id", 1),
                ("passage_id", 0)
            ])

    def mock_reasoner(self, selection, reason="stop"):
        reasoner = EvidenceReasoner()
        reasoner.opener = Mock()

        raw = json.dumps({
            "done": True,
            "done_reason": reason,
            "message": {
                "content": json.dumps(selection)
            }
        }).encode()

        reasoner.opener.open.return_value = io.BytesIO(raw)
        return reasoner

    def test_local_selection(self):
        reasoner = self.mock_reasoner({"passage_id": 1})

        result = reasoner.analyze(
            "Should it be used for monitoring?",
            record()
        )

        self.assertEqual(
            result["status"], "evidence_selected"
        )
        self.assertTrue(result["quotation_verified"])
        self.assertFalse(result["semantic_verified"])
        self.assertIn("monitoring", result["quotation"])

    def test_local_abstention(self):
        reasoner = self.mock_reasoner({"passage_id": 0})

        result = reasoner.analyze(
            "What is the annual revenue?", record()
        )

        self.assertEqual(
            result["status"], "insufficient_evidence"
        )

    def test_truncated_response_denied(self):
        reasoner = self.mock_reasoner(
            {"passage_id": 1}, reason="length"
        )

        with self.assertRaises(ValueError):
            reasoner.analyze("monitoring", record())

    def test_injected_action_denied(self):
        reasoner = self.mock_reasoner({
            "passage_id": 1,
            "action": "run_command"
        })

        with self.assertRaises(ValueError):
            reasoner.analyze("monitoring", record())

    def test_oversized_response_denied(self):
        reasoner = EvidenceReasoner()
        reasoner.opener = Mock()
        reasoner.opener.open.return_value = io.BytesIO(
            b"x" * 65537
        )

        with self.assertRaises(ValueError):
            reasoner.analyze("monitoring", record())

    def test_no_model_call_for_failed_execution(self):
        reasoner = EvidenceReasoner()
        reasoner.opener = Mock()

        item = record()
        item["status"] = "failed"

        with self.assertRaises(PermissionError):
            reasoner.analyze("monitoring", item)

        reasoner.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
