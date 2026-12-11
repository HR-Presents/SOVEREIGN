import hashlib
import unittest
from unittest.mock import Mock

from sovereign.agent.evidence_transfer import (
    EvidenceTransfer,
    parse_transfer,
    build_document,
)


OBJECTIVE = (
    "Analyze https://www.python.org/ "
    "and answer: What is Python?. "
    "Save the evidence as python_report.txt"
)


class TransferTests(unittest.TestCase):

    def setUp(self):
        self.workflow = Mock()
        self.registry = Mock()

        self.parsed = parse_transfer(OBJECTIVE)

        self.result = {
            "status": "evidence_selected",
            "source_url": self.parsed["url"],
            "question": self.parsed["question"],
            "task_id": "test-task",
            "quotation": (
                "Python is a high-level programming language."
            ),
            "quotation_verified": True,
            "analysis_performed": True,
        }

        self.workflow.run.return_value = self.result

        def save(name, arguments, approve):
            assert approve(name, arguments) is True

            return {
                "file_verified": True,
                "sha256": hashlib.sha256(
                    arguments["text"].encode("utf-8")
                ).hexdigest(),
            }

        self.registry.execute.side_effect = save

        self.transfer = EvidenceTransfer(
            self.workflow, self.registry
        )

    def run_transfer(self, **kwargs):
        options = {
            "approve_plan": lambda plan: True,
            "approve": lambda *args: True,
            "approve_destination": lambda name: True,
        }
        options.update(kwargs)
        return self.transfer.run(OBJECTIVE, **options)

    def test_valid_objective(self):
        self.assertEqual(
            self.parsed["filename"], "python_report.txt"
        )

    def test_unsafe_filename(self):
        for name in (
            "../report.txt",
            "CON.txt",
            "report.exe",
            "folder/report.txt",
        ):
            self.assertIsNone(parse_transfer(
                OBJECTIVE.replace("python_report.txt", name)
            ))

    def test_transfer_completed(self):
        result = self.run_transfer()
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["file_verified"])
        self.assertFalse(result["semantic_verified"])

    def test_dynamic_content(self):
        self.run_transfer()
        args = self.registry.execute.call_args.args
        self.assertIn(self.result["quotation"], args[1]["text"])
        self.assertIn(self.result["source_url"], args[1]["text"])

    def test_destination_denied(self):
        result = self.run_transfer(
            approve_destination=lambda name: False
        )
        self.assertEqual(result["status"], "denied")
        self.workflow.run.assert_not_called()
        self.registry.execute.assert_not_called()

    def test_abstention_prevents_write(self):
        self.result["status"] = "insufficient_evidence"
        self.run_transfer()
        self.registry.execute.assert_not_called()

    def test_wrong_source_prevents_write(self):
        self.result["source_url"] = "https://example.com/"
        result = self.run_transfer()
        self.assertEqual(result["status"], "invalid_evidence")
        self.registry.execute.assert_not_called()

    def test_unverified_quote_prevents_write(self):
        self.result["quotation_verified"] = False
        self.run_transfer()
        self.registry.execute.assert_not_called()

    def test_low_quality_prevents_write(self):
        self.result["quotation"] = "Python"
        self.run_transfer()
        self.registry.execute.assert_not_called()

    def test_cancelled(self):
        result = self.run_transfer(
            should_stop=lambda: True
        )
        self.assertEqual(result["status"], "cancelled")
        self.workflow.run.assert_not_called()

    def test_destination_substitution_denied(self):
        self.run_transfer()
        call = self.registry.execute.call_args
        approve = call.kwargs["approve"]

        self.assertFalse(approve(
            "save_document",
            {"filename": "other.txt", "text": "changed"}
        ))

    def test_extra_action_denied(self):
        self.run_transfer()
        approve = self.registry.execute.call_args.kwargs[
            "approve"
        ]
        self.assertFalse(approve("open_app", {}))

    def test_wrong_hash_rejected(self):
        self.registry.execute.side_effect = None
        self.registry.execute.return_value = {
            "file_verified": True,
            "sha256": "0" * 64,
        }
        result = self.run_transfer()
        self.assertEqual(
            result["status"], "unverified_document"
        )

    def test_existing_file_failure(self):
        self.registry.execute.side_effect = FileExistsError
        result = self.run_transfer()
        self.assertEqual(result["status"], "save_failed")

    def test_provenance_document(self):
        content = build_document(self.parsed, self.result)
        self.assertIn("test-task", content)
        self.assertIn(
            "Semantic correctness not independently verified.",
            content
        )


if __name__ == "__main__":
    unittest.main()
