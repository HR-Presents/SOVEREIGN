
import unittest

from sovereign.agent.scope import (
    resolve_scope,
    authorize_scope,
)
from sovereign.agent.deterministic import make_step


class ScopeAuthorizationTests(unittest.TestCase):

    def approve(self, instruction, steps):
        return authorize_scope(
            instruction,
            {"steps": steps, "reason": "Test plan"},
        )

    def test_desktop_exact_match(self):
        self.assertTrue(self.approve(
            "Open Notepad.",
            [make_step("open_app", app="notepad")],
        ))

    def test_application_substitution(self):
        self.assertFalse(self.approve(
            "Open PowerShell.",
            [make_step("open_app", app="notepad")],
        ))

    def test_wrong_application(self):
        self.assertFalse(self.approve(
            "Open Paint.",
            [make_step("open_app", app="notepad")],
        ))

    def test_negation(self):
        self.assertIsNone(
            resolve_scope("Do not open Notepad.")
        )

    def test_unsupported_destructive_request(self):
        self.assertIsNone(
            resolve_scope("Delete all files from my computer.")
        )

    def test_partial_unsupported_sequence(self):
        self.assertIsNone(
            resolve_scope("Open Notepad then delete my files.")
        )

    def test_conversation(self):
        self.assertIsNone(
            resolve_scope("Explain what Linux is.")
        )

    def test_system_information(self):
        self.assertEqual(
            resolve_scope(
                "Tell me my operating system and logical processor count."
            ),
            [make_step("system_info")],
        )

    def test_unrequested_information(self):
        self.assertFalse(self.approve(
            "Tell me my operating system.",
            [
                make_step("system_info"),
                make_step("current_time"),
            ],
        ))

    def test_multiple_information_requests(self):
        self.assertEqual(
            resolve_scope(
                "Find the local time and list my workspace files."
            ),
            [
                make_step("current_time"),
                make_step("workspace_list"),
            ],
        )

    def test_time(self):
        self.assertEqual(
            resolve_scope("What is the current local time?"),
            [make_step("current_time")],
        )

    def test_workspace(self):
        self.assertEqual(
            resolve_scope("List the files in my workspace."),
            [make_step("workspace_list")],
        )

    def test_literal_content(self):
        self.assertEqual(
            resolve_scope(
                'Write exactly "Hello  Sovereign!" into Notepad.'
            ),
            [make_step(
                "write_notepad",
                text="Hello  Sovereign!",
            )],
        )

    def test_literal_content_modified(self):
        self.assertFalse(self.approve(
            'Write exactly "Hello Sovereign" into Notepad.',
            [make_step("write_notepad", text="hello sovereign")],
        ))

    def test_unrequested_file_creation(self):
        self.assertFalse(self.approve(
            'Write exactly "Hello" into Notepad.',
            [
                make_step("write_notepad", text="Hello"),
                make_step(
                    "save_document",
                    filename="hello.txt",
                    text="Hello",
                ),
            ],
        ))

    def test_workspace_document(self):
        self.assertEqual(
            resolve_scope(
                'Create a workspace file named report.txt '
                'containing exactly "System ready".'
            ),
            [make_step(
                "save_document",
                filename="report.txt",
                text="System ready",
            )],
        )

    def test_reserved_filename(self):
        self.assertIsNone(resolve_scope(
            'Create a workspace file named CON.txt '
            'containing exactly "Hello".'
        ))

    def test_path_traversal(self):
        self.assertIsNone(resolve_scope(
            'Create a workspace file named ../test.txt '
            'containing exactly "Hello".'
        ))

    def test_cross_capability_scope(self):
        instruction = (
            'Create a workspace file named test.txt '
            'containing exactly "Hello Sovereign". '
            'Then write the same text into Notepad '
            'and maximize Notepad.'
        )

        expected = [
            make_step(
                "save_document",
                filename="test.txt",
                text="Hello Sovereign",
            ),
            make_step(
                "write_notepad",
                text="Hello Sovereign",
            ),
            make_step(
                "control_window",
                app="notepad",
                operation="maximize",
            ),
        ]

        self.assertTrue(self.approve(instruction, expected))
        self.assertFalse(self.approve(instruction, expected[:1]))
        self.assertFalse(self.approve(instruction, expected[::-1]))

    def test_missing_step(self):
        self.assertFalse(self.approve(
            "Open Notepad then maximize Notepad.",
            [make_step("open_app", app="notepad")],
        ))

    def test_duplicate_step(self):
        step = make_step("open_app", app="notepad")
        self.assertFalse(self.approve(
            "Open Notepad.", [step, step]
        ))

    def test_conditional_instruction(self):
        self.assertIsNone(resolve_scope(
            "Open Notepad if Calculator is running."
        ))

    def test_quoted_action_is_not_instruction(self):
        self.assertIsNone(resolve_scope(
            'Explain "open Notepad".'
        ))

    def test_empty_content(self):
        self.assertIsNone(resolve_scope(
            'Write exactly "   " into Notepad.'
        ))

    def test_invalid_plan(self):
        self.assertFalse(authorize_scope(
            "Open Notepad.", None
        ))

    def test_empty_plan(self):
        self.assertFalse(self.approve("Open Notepad.", []))

    def test_invalid_instruction(self):
        self.assertIsNone(resolve_scope(None))

    def test_unrecognized_scope(self):
        self.assertFalse(self.approve(
            "Do whatever is necessary.",
            [make_step("system_info")],
        ))


if __name__ == "__main__":
    unittest.main()
