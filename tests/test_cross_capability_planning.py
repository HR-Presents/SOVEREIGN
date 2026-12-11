import unittest
from unittest.mock import Mock

from sovereign.agent.scope import (
    resolve_scope,
    authorize_scope,
)
from sovereign.agent.planner import TaskPlanner
from sovereign.agent.tools import create_registry


class CrossCapabilityPlanningTests(unittest.TestCase):

    def names(self, instruction):
        steps = resolve_scope(instruction)
        self.assertIsNotNone(steps)
        return [step["tool"] for step in steps]

    def test_browser_and_windows(self):
        self.assertEqual(
            self.names(
                "Open https://example.com/ then open Notepad"
            ),
            ["browser_navigate", "open_app"]
        )

    def test_browser_lifecycle(self):
        self.assertEqual(
            self.names(
                "Open https://example.com/ then read the page "
                "then close the browser"
            ),
            [
                "browser_navigate",
                "browser_observe",
                "browser_close",
            ]
        )

    def test_five_capability_objective(self):
        self.assertEqual(
            self.names(
                "Open https://example.com/ then read the page "
                "then close the browser then open Notepad "
                "then maximize Notepad"
            ),
            [
                "browser_navigate",
                "browser_observe",
                "browser_close",
                "open_app",
                "control_window",
            ]
        )

    def test_system_browser_windows(self):
        self.assertEqual(
            self.names(
                "Tell me my operating system then "
                "open https://example.com/ then open Notepad"
            ),
            ["system_info", "browser_navigate", "open_app"]
        )

    def test_semicolon_sequence(self):
        self.assertEqual(
            self.names(
                "Open https://example.com/; read the page; "
                "close the browser"
            ),
            [
                "browser_navigate",
                "browser_observe",
                "browser_close",
            ]
        )

    def test_and_then_sequence(self):
        self.assertEqual(
            self.names(
                "Open https://example.com/ and then read the page"
            ),
            ["browser_navigate", "browser_observe"]
        )

    def test_unsupported_clause_denies_whole_objective(self):
        self.assertIsNone(resolve_scope(
            "Open https://example.com/ then delete files"
        ))

    def test_private_destination_denies_whole_objective(self):
        self.assertIsNone(resolve_scope(
            "Open Notepad then open https://127.0.0.1/"
        ))

    def test_negated_clause_denied(self):
        self.assertIsNone(resolve_scope(
            "Open https://example.com/ then do not open Notepad"
        ))

    def test_conditional_clause_denied(self):
        self.assertIsNone(resolve_scope(
            "Open https://example.com/ then if possible open Notepad"
        ))

    def test_observation_after_close_denied(self):
        self.assertIsNone(resolve_scope(
            "Close the browser then read the page"
        ))

    def test_navigation_after_close_allowed(self):
        self.assertEqual(
            self.names(
                "Close the browser then open https://example.com/ "
                "then read the page"
            ),
            [
                "browser_close",
                "browser_navigate",
                "browser_observe",
            ]
        )

    def test_six_steps_denied(self):
        self.assertIsNone(resolve_scope(
            "Open https://example.com/ then read the page "
            "then close the browser then open Notepad "
            "then maximize Notepad then minimize Notepad"
        ))

    def test_url_case_preserved(self):
        steps = resolve_scope(
            "Open https://example.com/CaseSensitive then open Notepad"
        )

        self.assertEqual(
            steps[0]["arguments"]["url"],
            "https://example.com/CaseSensitive"
        )

    def test_literal_content_not_split(self):
        steps = resolve_scope(
            'Write exactly "first then second" in Notepad'
        )

        self.assertEqual(len(steps), 1)
        self.assertEqual(
            steps[0]["arguments"]["text"],
            "first then second"
        )

    def test_existing_desktop_sequence_preserved(self):
        self.assertEqual(
            self.names("Open Notepad then maximize Notepad"),
            ["open_app", "control_window"]
        )

    def test_exact_plan_authorized(self):
        instruction = (
            "Open https://example.com/ then open Notepad"
        )

        plan = {
            "steps": resolve_scope(instruction),
            "reason": "Explicit objective",
        }

        self.assertTrue(authorize_scope(instruction, plan))

    def test_reordered_plan_denied(self):
        instruction = (
            "Open https://example.com/ then open Notepad"
        )

        plan = {
            "steps": list(reversed(resolve_scope(instruction))),
            "reason": "Reordered objective",
        }

        self.assertFalse(authorize_scope(instruction, plan))

    def test_added_action_denied(self):
        instruction = (
            "Open https://example.com/ then open Notepad"
        )

        steps = resolve_scope(instruction)

        steps.append({
            "tool": "browser_close",
            "arguments": {},
        })

        self.assertFalse(authorize_scope(
            instruction,
            {"steps": steps, "reason": "Additional action"}
        ))

    def test_modified_destination_denied(self):
        instruction = (
            "Open https://example.com/ then open Notepad"
        )

        steps = resolve_scope(instruction)

        steps[0]["arguments"]["url"] = "https://www.python.org/"

        self.assertFalse(authorize_scope(
            instruction,
            {"steps": steps, "reason": "Modified destination"}
        ))

    def test_planner_uses_independent_scope(self):
        planner = TaskPlanner(create_registry())
        planner.opener = Mock()

        instruction = (
            "Open https://example.com/ then read the page "
            "then open Notepad"
        )

        plan = planner.plan(instruction)

        self.assertEqual(
            plan["steps"],
            resolve_scope(instruction)
        )

        planner.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
