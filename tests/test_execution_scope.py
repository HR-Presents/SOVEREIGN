
import unittest
from unittest.mock import Mock

from sovereign.agent.executor import AutonomousAgent
from sovereign.agent.planner import TaskPlanner
from sovereign.agent.tools import create_registry
from sovereign.agent.cli import scoped_callbacks


def step(tool, **arguments):
    return {"tool": tool, "arguments": arguments}


def plan(*steps):
    return {"steps": list(steps), "reason": "Test plan"}


class ExecutionScopeTests(unittest.TestCase):

    def setUp(self):
        self.agent = AutonomousAgent.__new__(AutonomousAgent)
        self.agent.registry = create_registry()
        self.agent.planner = TaskPlanner(self.agent.registry)
        self.agent.audit = Mock()

        self.agent.registry.execute = Mock(
            return_value={"window_verified": True}
        )

    def run_plan(self, instruction, proposed):
        self.agent.planner.plan = Mock(return_value=proposed)

        return self.agent.run(
            instruction,
            approve_plan=lambda value: True,
            approve=lambda name, args: True,
        )

    def test_valid_scope_executes(self):
        result = self.run_plan(
            "Open Notepad.",
            plan(step("open_app", app="notepad")),
        )

        self.assertEqual(result["status"], "completed")
        self.agent.registry.execute.assert_called_once()

    def test_substitution_denied(self):
        result = self.run_plan(
            "Open PowerShell.",
            plan(step("open_app", app="notepad")),
        )

        self.assertEqual(result["status"], "denied")
        self.agent.registry.execute.assert_not_called()

    def test_wrong_application_denied(self):
        result = self.run_plan(
            "Open Paint.",
            plan(step("open_app", app="notepad")),
        )

        self.assertEqual(result["status"], "denied")
        self.agent.registry.execute.assert_not_called()

    def test_extra_operation_denied(self):
        result = self.run_plan(
            "Open Notepad.",
            plan(
                step("open_app", app="notepad"),
                step("current_time"),
            ),
        )

        self.assertEqual(result["status"], "denied")
        self.agent.registry.execute.assert_not_called()

    def test_missing_operation_denied(self):
        result = self.run_plan(
            "Open Notepad then maximize Notepad.",
            plan(step("open_app", app="notepad")),
        )

        self.assertEqual(result["status"], "denied")
        self.agent.registry.execute.assert_not_called()

    def test_negated_instruction_denied(self):
        result = self.run_plan(
            "Do not open Notepad.",
            plan(step("open_app", app="notepad")),
        )

        self.assertEqual(result["status"], "denied")
        self.agent.registry.execute.assert_not_called()

    def test_conversation_cannot_execute_tools(self):
        result = self.run_plan(
            "Explain Linux.",
            plan(step("system_info")),
        )

        self.assertEqual(result["status"], "denied")
        self.agent.registry.execute.assert_not_called()

    def test_approval_cannot_mutate_execution(self):
        self.agent.planner.plan = Mock(
            return_value=plan(
                step("open_app", app="notepad")
            )
        )

        def mutate(proposed):
            proposed["steps"][0]["arguments"]["app"] = "paint"
            return True

        result = self.agent.run(
            "Open Notepad.",
            approve_plan=mutate,
            approve=lambda name, args: True,
        )

        self.assertEqual(result["status"], "completed")

        args = self.agent.registry.execute.call_args.args

        self.assertEqual(
            args,
            ("open_app", {"app": "notepad"})
        )

    def test_cli_document_scope(self):
        approve_plan, approve_action = scoped_callbacks(
            'Write exactly "Hello" into Notepad.'
        )

        self.assertTrue(approve_plan(
            plan(step("write_notepad", text="Hello"))
        ))

        self.assertTrue(approve_action(
            "write_notepad", {"text": "Hello"}
        ))

        self.assertFalse(approve_action(
            "write_notepad", {"text": "Different"}
        ))

    def test_cli_unknown_scope(self):
        approve_plan, approve_action = scoped_callbacks(
            "Open PowerShell."
        )

        self.assertFalse(approve_plan(
            plan(step("open_app", app="notepad"))
        ))

        self.assertFalse(approve_action(
            "open_app", {"app": "notepad"}
        ))

    def test_literal_planning_bypasses_model(self):
        self.agent.planner.opener = Mock()

        result = self.agent.planner.plan(
            'Write exactly "Hello" into Notepad.'
        )

        self.assertEqual(
            result["steps"],
            [step("write_notepad", text="Hello")]
        )

        self.agent.planner.opener.open.assert_not_called()

    def test_information_planning_bypasses_model(self):
        self.agent.planner.opener = Mock()

        result = self.agent.planner.plan(
            "Find the local time and list my workspace files."
        )

        self.assertEqual(
            result["steps"],
            [step("current_time"), step("workspace_list")]
        )

        self.agent.planner.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
