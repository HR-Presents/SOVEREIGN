import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from sovereign.agent.research_workflow import (
    ResearchWorkflow,
    parse_research_workflow,
)


class ResearchWorkflowTests(unittest.TestCase):

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.research = Mock()
        self.workspace = Mock()
        self.writer = Mock()
        self.audit = Mock()

        self.workspace.root.return_value = Path(self.temp.name)
        self.workspace.validate_name.side_effect = lambda name: name

        def save(name, text):
            return {
                "file_verified": True,
                "path": str(Path(self.temp.name) / name),
                "sha256": hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest(),
            }

        self.workspace.save.side_effect = save

        self.writer.write.return_value = {
            "content_verified": True
        }

        self.research.run.return_value = {
            "status": "evidence_available",
            "findings": [{
                "claim": "Example monitoring capability.",
                "evidence": "Example source evidence for monitoring.",
                "source_url": "https://example.com",
                "quotation_verified": True,
            }],
            "sources": [{
                "id": 1,
                "title": "Example source",
                "url": "https://example.com",
                "observed_at": "test",
            }],
            "limitations": "Test evidence only.",
        }

        self.engine = ResearchWorkflow(
            self.research,
            self.workspace,
            self.writer,
            self.audit,
        )

        self.task = {
            "question": "Linux monitoring tools",
            "filename": "monitoring.txt",
        }

    def test_parser(self):
        result = parse_research_workflow(
            "Research Linux monitoring tools, create a report, "
            "save it as monitoring.txt and display it in Notepad."
        )
        self.assertEqual(result, self.task)

    def test_negation(self):
        self.assertIsNone(parse_research_workflow(
            "Do not research Linux, create a report, "
            "save it as monitoring.txt and display it in Notepad"
        ))

    def test_single_research_unchanged(self):
        self.assertIsNone(
            parse_research_workflow("Research Linux monitoring tools")
        )

    def test_path_traversal_rejected(self):
        self.assertIsNone(parse_research_workflow(
            "Research Linux, create a report, "
            "save it as ../report.txt and display it in Notepad"
        ))

    def test_complete_workflow(self):
        result = self.engine.run(self.task)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["completed_steps"], 4)

    def test_same_content_saved_and_displayed(self):
        self.engine.run(self.task)
        saved = self.workspace.save.call_args.args[1]
        displayed = self.writer.write.call_args.args[0]
        self.assertEqual(saved, displayed)

    def test_insufficient_evidence(self):
        self.research.run.return_value = {
            "status": "insufficient_evidence"
        }
        result = self.engine.run(self.task)
        self.assertEqual(result["failed_stage"], "research")
        self.workspace.save.assert_not_called()
        self.writer.write.assert_not_called()

    def test_unverified_quotation(self):
        self.research.run.return_value["findings"][0][
            "quotation_verified"
        ] = False

        result = self.engine.run(self.task)
        self.assertEqual(result["status"], "failed")
        self.workspace.save.assert_not_called()

    def test_existing_file(self):
        target = Path(self.temp.name) / "monitoring.txt"
        target.write_text("Existing document")

        result = self.engine.run(self.task)
        self.assertEqual(result["failed_stage"], "preflight")
        self.research.run.assert_not_called()
        self.assertEqual(target.read_text(), "Existing document")

    def test_save_failure(self):
        self.workspace.save.side_effect = None
        self.workspace.save.return_value = {
            "file_verified": False
        }

        result = self.engine.run(self.task)
        self.assertEqual(result["failed_stage"], "save")
        self.writer.write.assert_not_called()

    def test_hash_mismatch(self):
        self.workspace.save.side_effect = None
        self.workspace.save.return_value = {
            "file_verified": True,
            "sha256": "incorrect",
        }

        result = self.engine.run(self.task)
        self.assertEqual(result["failed_stage"], "save")
        self.writer.write.assert_not_called()

    def test_display_failure_preserves_saved_path(self):
        self.writer.write.return_value = {
            "content_verified": False
        }

        result = self.engine.run(self.task)
        self.assertEqual(result["failed_stage"], "display")
        self.assertEqual(result["completed_steps"], 3)
        self.assertIn("saved_path", result)

    def test_interrupt(self):
        self.research.run.side_effect = KeyboardInterrupt()
        result = self.engine.run(self.task)
        self.assertEqual(result["status"], "interrupted")
        self.workspace.save.assert_not_called()

    def test_report_limitations(self):
        self.engine.run(self.task)
        text = self.writer.write.call_args.args[0]
        self.assertIn("not independently verified", text)
        self.assertIn("https://example.com", text)
