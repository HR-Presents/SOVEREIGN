import unittest

from unittest.mock import Mock

from sovereign.agent.tools import Tool, ToolRegistry
from sovereign.agent.tools import create_registry
from sovereign.agent.planner import TaskPlanner


class AgentTests(unittest.TestCase):

    def setUp(self):

        self.registry = create_registry()
        self.planner = TaskPlanner(self.registry)

    def test_system_information(self):

        result = self.registry.execute("system_info", {})

        self.assertIn("system", result)
        self.assertIn("logical_processors", result)

    def test_current_time(self):

        result = self.registry.execute("current_time", {})

        self.assertIn("local_time", result)

    def test_unknown_tool(self):

        with self.assertRaises(ValueError):
            self.registry.execute("execute_shell", {})

    def test_unexpected_arguments(self):

        with self.assertRaises(ValueError):
            self.registry.execute(
                "system_info", {"command": "anything"}
            )

    def test_missing_approval(self):

        with self.assertRaises(PermissionError):
            self.registry.execute(
                "open_app", {"app": "notepad"}
            )

    def test_denied_approval(self):

        with self.assertRaises(PermissionError):
            self.registry.execute(
                "open_app",
                {"app": "notepad"},
                approve=lambda *_: False,
            )

    def test_non_boolean_approval(self):

        with self.assertRaises(PermissionError):
            self.registry.execute(
                "open_app",
                {"app": "notepad"},
                approve=lambda *_: "yes",
            )

    def test_unapproved_application(self):

        with self.assertRaises(PermissionError):
            self.registry.execute(
                "open_app",
                {"app": "powershell"},
                approve=lambda *_: True,
            )

    def test_approved_handler(self):

        registry = ToolRegistry()

        handler = Mock(return_value={"verified": True})

        registry.register(Tool(
            "example", "Test tool", (), True, handler
        ))

        registry.execute(
            "example", {}, approve=lambda *_: True
        )

        handler.assert_called_once_with()

    def test_valid_plan(self):

        self.planner.validate({
            "steps": [
                {"tool": "system_info", "arguments": {}},
                {"tool": "current_time", "arguments": {}},
            ],
            "reason": "Read system and time.",
        })

    def test_invalid_plan_tool(self):

        with self.assertRaises(ValueError):
            self.planner.validate({
                "steps": [
                    {"tool": "delete_files", "arguments": {}}
                ],
                "reason": "Invalid operation.",
            })

    def test_plan_step_limit(self):

        with self.assertRaises(ValueError):
            self.planner.validate({
                "steps": [
                    {"tool": "system_info", "arguments": {}}
                ] * 6,
                "reason": "Too many steps.",
            })

    def test_invalid_argument_type(self):

        with self.assertRaises(ValueError):
            self.registry.validate(
                "open_app", {"app": 123}
            )


if __name__ == "__main__":
    unittest.main()
