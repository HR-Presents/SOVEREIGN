import unittest

from unittest.mock import patch, Mock

from sovereign.desktop.applications import (
    ApplicationResolver,
    ApplicationLauncher,
    APPLICATIONS
)


class ApplicationTests(unittest.TestCase):

    def test_registered_paint(self):

        resolver = ApplicationResolver()

        with patch.object(
            resolver,
            "registered",
            return_value=[{
                "Name": "Paint",
                "AppID": APPLICATIONS["paint"].app_id
            }]
        ):
            result = resolver.resolve("Paint")

        self.assertEqual(result.name, "Paint")

    def test_unknown_application(self):

        with self.assertRaises(PermissionError):
            ApplicationResolver().resolve("powershell")

    def test_unregistered_application(self):

        resolver = ApplicationResolver()

        with patch.object(
            resolver,
            "registered",
            return_value=[]
        ):
            with self.assertRaises(RuntimeError):
                resolver.resolve("paint")

    def test_identity_matching(self):

        window = Mock(process="mspaint.exe")

        self.assertTrue(
            ApplicationLauncher.matches(
                APPLICATIONS["paint"], window
            )
        )

    def test_unrelated_window_rejected(self):

        window = Mock(process="msedge.exe")

        self.assertFalse(
            ApplicationLauncher.matches(
                APPLICATIONS["paint"], window
            )
        )

    def test_generic_host_not_trusted(self):

        window = Mock(
            process="ApplicationFrameHost.exe"
        )

        self.assertFalse(
            ApplicationLauncher.matches(
                APPLICATIONS["calculator"], window
            )
        )

    def test_resolution_failure_prevents_launch(self):

        launcher = ApplicationLauncher()

        with (
            patch.object(
                launcher.resolver,
                "resolve",
                side_effect=PermissionError("Denied")
            ),
            patch(
                "sovereign.desktop.applications.subprocess.Popen"
            ) as launch
        ):
            with self.assertRaises(PermissionError):
                launcher.launch("unknown")

            launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
