import unittest
from unittest.mock import patch

from pywintypes import error
from winerror import ERROR_ACCESS_DENIED, ERROR_NO_MORE_FILES

from sovereign.desktop.discovery import (
    DesktopDiscovery,
    Window
)


def make_window(handle=100, pid=200, title="Test"):
    return Window(
        handle=handle,
        title=title,
        process="test.exe",
        pid=pid,
        process_created=1000.0,
        active=False,
        minimized=False,
        maximized=False,
        bounds=(0, 0, 800, 600)
    )


class DesktopDiscoveryTests(unittest.TestCase):

    def test_window_serialization(self):
        window = make_window()
        self.assertEqual(
            window.to_dict()["handle"], 100
        )

    def test_opened_window(self):
        result = DesktopDiscovery.compare(
            {}, {100: make_window()}
        )
        self.assertEqual(len(result["opened"]), 1)

    def test_closed_window(self):
        result = DesktopDiscovery.compare(
            {100: make_window()}, {}
        )
        self.assertEqual(len(result["closed"]), 1)

    def test_changed_window(self):
        result = DesktopDiscovery.compare(
            {100: make_window(title="Before")},
            {100: make_window(title="After")}
        )
        self.assertEqual(len(result["changed"]), 1)

    def test_unchanged_window(self):
        window = make_window()

        result = DesktopDiscovery.compare(
            {100: window}, {100: window}
        )

        self.assertEqual(result, {
            "opened": [],
            "closed": [],
            "changed": []
        })

    def test_reused_handle(self):
        result = DesktopDiscovery.compare(
            {100: make_window(pid=200)},
            {100: make_window(pid=300)}
        )

        self.assertEqual(len(result["opened"]), 1)
        self.assertEqual(len(result["closed"]), 1)

    def test_live_discovery(self):
        desktop = DesktopDiscovery()
        windows = desktop.windows()
        self.assertIsInstance(windows, list)

        active = desktop.active_window()

        if active is not None:
            self.assertGreater(len(windows), 0)

    def test_empty_enumeration_is_harmless(self):
        with patch("sovereign.desktop.discovery.win32gui.EnumWindows") as enumerate_windows:
            enumerate_windows.side_effect = error(ERROR_NO_MORE_FILES, "EnumWindows", "No windows")
            self.assertEqual(DesktopDiscovery().windows(), [])

    def test_other_enumeration_failures_are_preserved(self):
        with patch("sovereign.desktop.discovery.win32gui.EnumWindows") as enumerate_windows:
            enumerate_windows.side_effect = error(ERROR_ACCESS_DENIED, "EnumWindows", "Access denied")
            with self.assertRaises(error):
                DesktopDiscovery().windows()

    def test_maximized_window_detection(self):
        from unittest.mock import patch, Mock
        import win32con

        module = "sovereign.desktop.discovery"

        with (
            patch(f"{module}.win32gui.IsWindow", return_value=True),
            patch(f"{module}.win32gui.IsWindowVisible", return_value=True),
            patch(f"{module}.win32gui.GetWindowText", return_value="Test"),
            patch(f"{module}.win32process.GetWindowThreadProcessId", return_value=(1, 200)),
            patch(f"{module}.psutil.Process") as process,
            patch(f"{module}.win32gui.GetForegroundWindow", return_value=100),
            patch(f"{module}.win32gui.IsIconic", return_value=False),
            patch(f"{module}.win32gui.GetWindowRect", return_value=(0, 0, 800, 600)),
            patch(f"{module}.win32gui.GetWindowPlacement") as placement
        ):
            process.return_value.name.return_value = "test.exe"
            process.return_value.create_time.return_value = 1000.0

            placement.return_value = (
                0, win32con.SW_SHOWMAXIMIZED,
                (0, 0), (0, 0), (0, 0, 800, 600)
            )

            window = DesktopDiscovery.inspect(100)
            self.assertTrue(window.maximized)

            placement.return_value = (
                0, win32con.SW_SHOWNORMAL,
                (0, 0), (0, 0), (0, 0, 800, 600)
            )

            window = DesktopDiscovery.inspect(100)
            self.assertFalse(window.maximized)



if __name__ == "__main__":
    unittest.main()
