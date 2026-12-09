
import unittest
from unittest.mock import Mock

from sovereign.agent.planner import (
    TaskPlanner, build_plan_schema
)
from sovereign.agent.tools import create_registry


class HybridPlanningTests(unittest.TestCase):

    def setUp(self):
        self.registry = create_registry()
        self.planner = TaskPlanner(self.registry)

    def test_single_command_bypasses_model(self):
        self.planner.opener = Mock()
        plan = self.planner.plan("Open Notepad.")
        self.assertEqual(
            plan["steps"][0]["tool"], "open_app"
        )
        self.planner.opener.open.assert_not_called()

    def test_sequence_bypasses_model(self):
        self.planner.opener = Mock()
        plan = self.planner.plan(
            "Open Paint then maximize Paint"
        )
        self.assertEqual(len(plan["steps"]), 2)
        self.planner.opener.open.assert_not_called()

    def test_unknown_instruction_uses_model_path(self):
        self.planner.opener = Mock()
        self.planner.opener.open.side_effect = RuntimeError(
            "Model path reached"
        )

        with self.assertRaisesRegex(
            RuntimeError, "Model path reached"
        ):
            self.planner.plan("Describe my computer hardware.")

        self.planner.opener.open.assert_called_once()

    def test_schema_covers_registry(self):
        schema = build_plan_schema(self.registry)
        variants = schema["properties"]["steps"]["items"]["anyOf"]

        names = {
            item["properties"]["tool"]["enum"][0]
            for item in variants
        }

        self.assertEqual(
            names,
            {tool["name"] for tool in self.registry.describe()}
        )

    def test_schema_argument_constraints(self):
        schema = build_plan_schema(self.registry)
        variants = schema["properties"]["steps"]["items"]["anyOf"]

        for variant in variants:
            arguments = variant["properties"]["arguments"]

            self.assertFalse(
                arguments["additionalProperties"]
            )

            self.assertEqual(
                set(arguments["required"]),
                set(arguments["properties"])
            )

    def test_system_info_requires_empty_arguments(self):
        schema = build_plan_schema(self.registry)

        variants = schema["properties"]["steps"]["items"]["anyOf"]

        system = next(
            item for item in variants
            if item["properties"]["tool"]["enum"] == ["system_info"]
        )

        self.assertEqual(
            system["properties"]["arguments"]["properties"],
            {}
        )

    def test_window_operation_constraints(self):
        schema = build_plan_schema(self.registry)
        variants = schema["properties"]["steps"]["items"]["anyOf"]

        window = next(
            item for item in variants
            if item["properties"]["tool"]["enum"] == ["control_window"]
        )

        arguments = window["properties"]["arguments"]["properties"]

        self.assertEqual(
            set(arguments["operation"]["enum"]),
            {"focus", "minimize", "maximize", "restore"}
        )

        self.assertNotIn(
            "powershell", arguments["app"]["enum"]
        )


if __name__ == "__main__":
    unittest.main()
