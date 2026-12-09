import unittest

from unittest.mock import patch

from sovereign.agent.policy import (
    parse_desktop_command,
    authorize_action
)

from sovereign.desktop.service import DesktopService


class DesktopPolicyTests(unittest.TestCase):

    def test_open(self):
        self.assertEqual(
            parse_desktop_command("Open Paint."),
            ("open", "paint")
        )

    def test_polite_command(self):
        self.assertEqual(
            parse_desktop_command("Can you maximize Notepad?"),
            ("maximize", "notepad")
        )

    def test_switch(self):
        self.assertEqual(
            parse_desktop_command("Switch to Calculator"),
            ("focus", "calculator")
        )

    def test_negation(self):
        self.assertIsNone(
            parse_desktop_command("Do not open Paint")
        )

    def test_conditional(self):
        self.assertIsNone(
            parse_desktop_command("If needed open Paint")
        )

    def test_explanation(self):
        self.assertIsNone(
            parse_desktop_command("Explain how to open Paint")
        )

    def test_unknown_application(self):
        self.assertFalse(
            authorize_action(
                "open_app", {"app": "powershell"}
            )
        )

    def test_unknown_operation(self):
        self.assertFalse(
            authorize_action(
                "control_window",
                {"app": "paint", "operation": "terminate"}
            )
        )

    def test_unknown_tool(self):
        self.assertFalse(
            authorize_action("execute_shell", {})
        )

    def test_automatic_launch(self):

        with patch(
            "sovereign.desktop.service.ApplicationLauncher"
        ) as launcher:

            DesktopService().execute("Open Paint")

            launcher.return_value.launch.assert_called_once_with(
                "paint"
            )

    def test_negation_does_not_execute(self):

        with patch(
            "sovereign.desktop.service.ApplicationLauncher"
        ) as launcher:

            result = DesktopService().execute(
                "Do not open Paint"
            )

            self.assertIsNone(result)
            launcher.assert_not_called()

    def test_window_control(self):

        with patch(
            "sovereign.desktop.service.WindowController"
        ) as controller:

            DesktopService().execute("Maximize Notepad")

            controller.return_value.execute.assert_called_once_with(
                app="notepad",
                operation="maximize"
            )


if __name__ == "__main__":
    unittest.main()
