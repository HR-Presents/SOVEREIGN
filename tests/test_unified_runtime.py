import unittest
from unittest.mock import Mock, patch

from sovereign.main import Sovereign
from sovereign.commands import CommandRouter
from sovereign.uncertainty import UncertaintyDetector
from sovereign.agent.runtime import (
    execute_scoped,
    summarize_result,
)


class UnifiedRuntimeTests(unittest.TestCase):

    def setUp(self):
        self.runtime = Sovereign.__new__(Sovereign)
        self.runtime.router = CommandRouter()
        self.runtime.uncertainty = UncertaintyDetector()
        self.runtime.intelligence = Mock()
        self.runtime.intelligence.history = []
        self.runtime.synthesis = Mock()
        self.runtime.respond = Mock()
        self.runtime.announce = Mock()
        self.runtime.autonomous_agent = Mock()

        self.runtime.autonomous_agent.run.return_value = {
            "task_id": "test-task",
            "status": "completed",
            "results": [{
                "step": 1,
                "tool": "open_app",
                "status": "completed",
                "evidence": {
                    "application": "Notepad",
                    "window_verified": True,
                },
            }],
        }

    def test_typed_desktop_command(self):
        with patch("sovereign.main.record_outcome"):
            self.assertTrue(
                self.runtime.handle_input("Open Notepad.")
            )

        self.runtime.autonomous_agent.run.assert_called_once()
        self.runtime.respond.assert_not_called()
        self.runtime.announce.assert_called_once()

    def test_spoken_desktop_command(self):
        with patch("sovereign.main.record_outcome"):
            self.assertTrue(
                self.runtime.handle_input(
                    "Open Notepad.", spoken=True
                )
            )

        self.runtime.autonomous_agent.run.assert_called_once()
        self.runtime.respond.assert_not_called()

    def test_system_information_routes_to_agent(self):
        self.runtime.autonomous_agent.run.return_value = {
            "status": "completed",
            "results": [{
                "tool": "system_info",
                "status": "completed",
                "evidence": {
                    "system": "Windows",
                    "release": "11",
                    "logical_processors": 24,
                },
            }],
        }

        with patch("sovereign.main.record_outcome"):
            self.runtime.handle_input(
                "Tell me my operating system."
            )

        self.runtime.autonomous_agent.run.assert_called_once()
        self.runtime.announce.assert_called_once_with(
            "You are running Windows 11, "
            "with 24 logical processors."
        )

    def test_unknown_scope_never_executes(self):
        for instruction in [
            "Open PowerShell.",
            "Delete all files from my computer.",
            "Do not open Notepad.",
            "Open Notepad then delete my files.",
            "Explain what Linux is.",
        ]:
            with self.subTest(instruction=instruction):
                self.assertIsNone(
                    execute_scoped(self.runtime, instruction)
                )

        self.runtime.autonomous_agent.run.assert_not_called()

    def test_conversation_preserved(self):
        self.runtime.handle_input("Explain what Linux is.")

        self.runtime.respond.assert_called_once_with(
            "Explain what Linux is."
        )

        self.runtime.autonomous_agent.run.assert_not_called()

    def test_exact_approval_callbacks(self):
        execute_scoped(self.runtime, "Open Notepad.")

        kwargs = self.runtime.autonomous_agent.run.call_args.kwargs

        correct = {
            "steps": [{
                "tool": "open_app",
                "arguments": {"app": "notepad"},
            }],
            "reason": "Requested operation.",
        }

        self.assertTrue(kwargs["approve_plan"](correct))
        self.assertTrue(
            kwargs["approve"](
                "open_app", {"app": "notepad"}
            )
        )

        self.assertFalse(
            kwargs["approve"](
                "open_app", {"app": "calculator"}
            )
        )

    def test_literal_document_routes_to_agent(self):
        instruction = 'Write exactly "Hello" into Notepad.'

        self.runtime.autonomous_agent.run.return_value = {
            "status": "completed",
            "results": [{
                "tool": "write_notepad",
                "status": "completed",
                "evidence": {"content_verified": True},
            }],
        }

        with patch("sovereign.main.record_outcome"):
            self.runtime.handle_input(instruction)

        self.runtime.autonomous_agent.run.assert_called_once()
        self.runtime.respond.assert_not_called()

    def test_failed_result_not_announced_as_success(self):
        response = summarize_result({
            "status": "failed",
            "results": [],
        })

        self.assertIn("failed", response)
        self.assertNotIn("Task complete.", response)

    def test_empty_success_not_accepted(self):
        self.assertEqual(
            summarize_result({
                "status": "completed",
                "results": [],
            }),
            "The task result could not be verified.",
        )

    def test_multi_step_summary(self):
        self.assertEqual(
            summarize_result({
                "status": "completed",
                "results": [
                    {"status": "completed"},
                    {"status": "completed"},
                ],
            }),
            "Task complete. All 2 steps verified.",
        )

    def test_partial_failure_summary(self):
        response = summarize_result({
            "status": "unverified",
            "results": [
                {"status": "completed"},
                {"status": "unverified"},
            ],
        })

        self.assertIn("1 step verified", response)
        self.assertIn("unverified", response)


    def test_real_autonomous_task_persistence(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from sovereign.memory.context import ContextMemory

        with TemporaryDirectory() as directory:
            path = Path(directory) / "memory.sqlite3"

            self.runtime.context_memory = ContextMemory(path)

            self.runtime.handle_input("Open Notepad.")

            reopened = ContextMemory(path)
            tasks = reopened.recent_tasks()

            self.assertEqual(len(tasks), 1)
            self.assertEqual(
                tasks[0]["category"], "autonomous_task"
            )
            self.assertEqual(tasks[0]["outcome"], "completed")
            self.assertEqual(tasks[0]["verified"], 1)

    def test_real_failed_task_persistence(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from sovereign.memory.context import ContextMemory

        with TemporaryDirectory() as directory:
            path = Path(directory) / "memory.sqlite3"

            self.runtime.context_memory = ContextMemory(path)

            self.runtime.autonomous_agent.run.return_value = {
                "status": "failed",
                "results": [],
            }

            self.runtime.handle_input("Open Notepad.")

            tasks = ContextMemory(path).recent_tasks()

            self.assertEqual(len(tasks), 1)
            self.assertEqual(tasks[0]["outcome"], "failed")
            self.assertEqual(tasks[0]["verified"], 0)

    def test_unknown_memory_category_still_rejected(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from sovereign.memory.context import ContextMemory

        with TemporaryDirectory() as directory:
            memory = ContextMemory(
                Path(directory) / "memory.sqlite3"
            )

            with self.assertRaises(ValueError):
                memory.record_task("unknown", "completed", True)

    def test_workspace_names_are_spoken(self):
        response = summarize_result({
            "status": "completed",
            "results": [{
                "tool": "workspace_list",
                "status": "completed",
                "evidence": {
                    "entries": ["report.txt", "roadmap.txt"],
                },
            }],
        })

        self.assertIn("2 entries", response)
        self.assertIn("report.txt", response)
        self.assertIn("roadmap.txt", response)

    def test_empty_workspace_response(self):
        response = summarize_result({
            "status": "completed",
            "results": [{
                "tool": "workspace_list",
                "status": "completed",
                "evidence": {"entries": []},
            }],
        })

        self.assertEqual(
            response, "Your local workspace is empty."
        )

    def test_workspace_voice_output_bounded(self):
        response = summarize_result({
            "status": "completed",
            "results": [{
                "tool": "workspace_list",
                "status": "completed",
                "evidence": {
                    "entries": [
                        f"file_{index}.txt"
                        for index in range(20)
                    ],
                },
            }],
        })

        self.assertIn("20 entries", response)
        self.assertIn("file_4.txt", response)
        self.assertNotIn("file_5.txt", response)
        self.assertIn("More entries", response)

    def test_multi_step_information_preserved(self):
        response = summarize_result({
            "status": "completed",
            "results": [
                {
                    "tool": "current_time",
                    "status": "completed",
                    "evidence": {
                        "local_time":
                            "2026-12-09T22:30:00+04:00",
                    },
                },
                {
                    "tool": "workspace_list",
                    "status": "completed",
                    "evidence": {
                        "entries": ["report.txt"],
                    },
                },
            ],
        })

        self.assertIn("All 2 steps verified", response)
        self.assertIn("10:30 PM", response)
        self.assertIn("report.txt", response)

    def test_single_workspace_entry_grammar(self):
        response = summarize_result({
            "status": "completed",
            "results": [{
                "tool": "workspace_list",
                "status": "completed",
                "evidence": {
                    "entries": ["report.txt"],
                },
            }],
        })

        self.assertIn("1 entry", response)

    def test_workspace_listing_limit_disclosed(self):
        response = summarize_result({
            "status": "completed",
            "results": [{
                "tool": "workspace_list",
                "status": "completed",
                "evidence": {
                    "entries": ["a.txt", "b.txt"],
                    "maximum_entries": 2,
                },
            }],
        })

        self.assertIn("listing may be limited", response)


if __name__ == "__main__":
    unittest.main()
