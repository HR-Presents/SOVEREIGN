import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from sovereign.agent.document_tasks import (
    parse_document_task,
    DocumentTaskService
)

from sovereign.agent.workspace import Workspace


class DocumentTaskTests(unittest.TestCase):

    def test_generate_notepad(self):
        task = parse_document_task(
            "Write a report about AI in Notepad."
        )
        self.assertEqual(task["mode"], "generate")
        self.assertEqual(task["destination"], "notepad")

    def test_literal_preserves_case(self):
        task = parse_document_task(
            'Write exactly "Hello SOVEREIGN" in Notepad'
        )
        self.assertEqual(task["content"], "Hello SOVEREIGN")

    def test_negation(self):
        self.assertIsNone(parse_document_task(
            "Do not write anything in Notepad"
        ))

    def test_conditional(self):
        self.assertIsNone(parse_document_task(
            "If needed write a report in Notepad"
        ))

    def test_explanation(self):
        self.assertIsNone(parse_document_task(
            "Explain how to write a report in Notepad"
        ))

    def test_workspace_routing(self):
        task = parse_document_task(
            "Create a Python roadmap and save it as roadmap.txt"
        )
        self.assertEqual(task["destination"], "workspace")
        self.assertEqual(task["filename"], "roadmap.txt")

    def test_traversal_denied(self):
        with self.assertRaises(ValueError):
            Workspace.validate_name("../outside.txt")

    def test_executable_denied(self):
        with self.assertRaises(ValueError):
            Workspace.validate_name("script.exe")

    def test_reserved_name(self):
        with self.assertRaises(ValueError):
            Workspace.validate_name("CON.txt")

    def test_verified_save(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(
                Workspace, "root",
                return_value=Path(directory)
            ):
                result = Workspace().save("test.txt", "Hello")
                self.assertTrue(result["file_verified"])

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(
                Workspace, "root",
                return_value=Path(directory)
            ):
                Workspace().save("test.txt", "Original")

                with self.assertRaises(FileExistsError):
                    Workspace().save("test.txt", "Replacement")

                self.assertEqual(
                    (Path(directory) / "test.txt").read_text(),
                    "Original"
                )

    def test_local_generation_and_save(self):
        with patch(
            "sovereign.agent.document_tasks.DocumentIntelligence"
        ) as model, patch(
            "sovereign.agent.document_tasks.Workspace.save"
        ) as save:

            model.return_value.generate.return_value = "Generated text"

            task = parse_document_task(
                "Write a report and save it as report.txt"
            )

            DocumentTaskService().execute(task)

            save.assert_called_once_with(
                "report.txt", "Generated text"
            )


if __name__ == "__main__":
    unittest.main()
