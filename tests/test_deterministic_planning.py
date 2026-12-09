
import unittest

from sovereign.agent.deterministic import deterministic_plan
from sovereign.agent.tools import create_registry
from sovereign.agent.planner import TaskPlanner


class DeterministicPlanningTests(unittest.TestCase):

    def test_single_operation(self):
        plan = deterministic_plan("Open Notepad.")
        self.assertEqual(plan["steps"], [
            {
                "tool": "open_app",
                "arguments": {"app": "notepad"}
            }
        ])

    def test_polite_instruction(self):
        self.assertIsNotNone(
            deterministic_plan("Please launch Calculator.")
        )

    def test_window_control(self):
        plan = deterministic_plan("Maximize Paint.")
        self.assertEqual(plan["steps"][0], {
            "tool": "control_window",
            "arguments": {
                "app": "paint",
                "operation": "maximize"
            }
        })

    def test_sequence(self):
        plan = deterministic_plan(
            "Open Notepad then maximize Notepad"
        )
        self.assertEqual(len(plan["steps"]), 2)

    def test_multiple_applications(self):
        plan = deterministic_plan(
            "Launch Calculator and then open Paint"
        )
        self.assertEqual(len(plan["steps"]), 2)

    def test_three_operations(self):
        plan = deterministic_plan(
            "Open Paint; maximize Paint; minimize Paint"
        )
        self.assertEqual(len(plan["steps"]), 3)

    def test_negation_not_recognized(self):
        self.assertIsNone(
            deterministic_plan("Do not open Notepad.")
        )

    def test_destructive_not_recognized(self):
        self.assertIsNone(
            deterministic_plan("Delete all my files.")
        )

    def test_unsupported_application(self):
        self.assertIsNone(
            deterministic_plan("Open PowerShell.")
        )

    def test_partial_sequence_rejected(self):
        self.assertIsNone(
            deterministic_plan(
                "Open Notepad then delete my files"
            )
        )

    def test_conditional_not_recognized(self):
        self.assertIsNone(
            deterministic_plan(
                "Open Notepad if Calculator is running."
            )
        )

    def test_quoted_instruction(self):
        self.assertIsNone(
            deterministic_plan('Explain "open Notepad".')
        )

    def test_conversation_not_recognized(self):
        self.assertIsNone(
            deterministic_plan("What is Linux?")
        )

    def test_empty_instruction(self):
        with self.assertRaises(ValueError):
            deterministic_plan("")

    def test_invalid_type(self):
        with self.assertRaises(ValueError):
            deterministic_plan(None)

    def test_step_limit(self):
        self.assertIsNone(
            deterministic_plan(
                "; ".join(["Open Paint"] * 6)
            )
        )

    def test_registry_compatibility(self):
        planner = TaskPlanner(create_registry())
        plan = deterministic_plan(
            "Open Notepad then maximize Notepad"
        )
        planner.validate(plan)


if __name__ == "__main__":
    unittest.main()
