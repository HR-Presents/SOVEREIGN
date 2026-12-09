import unittest
from unittest.mock import Mock

from sovereign.agent.orchestrator import TaskOrchestrator


class OrchestratorTests(unittest.TestCase):

    def setUp(self):
        self.desktop = Mock()
        self.desktop.execute.return_value = {
            "window_verified": True
        }
        self.audit = Mock()
        self.engine = TaskOrchestrator(
            desktop=self.desktop,
            audit=self.audit,
        )

    def test_sequence(self):
        result = self.engine.run(
            "Open Notepad then maximize Notepad"
        )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["completed_steps"], 2)
        self.assertEqual(self.desktop.execute.call_count, 2)

    def test_unsupported_step(self):
        result = self.engine.run(
            "Open Notepad then delete all files"
        )
        self.assertEqual(result["status"], "unsupported")
        self.desktop.execute.assert_not_called()

    def test_negated_instruction(self):
        result = self.engine.run(
            "Do not open Notepad then open Paint"
        )
        self.assertEqual(result["status"], "unsupported")
        self.desktop.execute.assert_not_called()

    def test_unverified_stops(self):
        self.desktop.execute.return_value = {
            "window_verified": False
        }
        result = self.engine.run(
            "Open Notepad then open Paint"
        )
        self.assertEqual(result["status"], "unverified")
        self.assertEqual(self.desktop.execute.call_count, 1)

    def test_missing_evidence_stops(self):
        self.desktop.execute.return_value = {}
        result = self.engine.run(
            "Open Notepad then open Paint"
        )
        self.assertEqual(result["status"], "unverified")
        self.assertEqual(self.desktop.execute.call_count, 1)

    def test_exception_stops(self):
        self.desktop.execute.side_effect = RuntimeError()
        result = self.engine.run(
            "Open Notepad then open Paint"
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.desktop.execute.call_count, 1)

    def test_interrupt_stops(self):
        self.desktop.execute.side_effect = KeyboardInterrupt()
        result = self.engine.run(
            "Open Notepad then open Paint"
        )
        self.assertEqual(result["status"], "interrupted")
        self.assertEqual(self.desktop.execute.call_count, 1)

    def test_step_limit(self):
        result = self.engine.run(
            " then ".join(["Open Notepad"] * 6)
        )
        self.assertEqual(result["status"], "unsupported")
        self.desktop.execute.assert_not_called()

    def test_single_command_unchanged(self):
        self.assertIsNone(
            self.engine.plan("Open Notepad")
        )

    def test_audit(self):
        self.engine.run(
            "Open Notepad then open Paint"
        )
        events = [
            call.args[0]["event"]
            for call in self.audit.call_args_list
        ]
        self.assertEqual(events[0], "workflow_started")
        self.assertEqual(events[-1], "workflow_finished")

    def test_conditional_rejected(self):
        result = self.engine.run(
            "Open Notepad then open Paint if needed"
        )
        self.assertEqual(result["status"], "unsupported")
        self.desktop.execute.assert_not_called()

    def test_quoted_instruction_rejected(self):
        self.assertIsNone(
            self.engine.plan(
                'Write "open Notepad then open Paint"'
            )
        )
