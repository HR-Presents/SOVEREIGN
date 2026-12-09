import unittest

from types import SimpleNamespace
from sovereign.desktop.controller import WindowController


class WindowRestorationTests(unittest.TestCase):

    def test_restore_minimized_to_maximized(self):

        before = SimpleNamespace(
            minimized=True,
            maximized=False
        )

        after = SimpleNamespace(
            minimized=False,
            maximized=True
        )

        self.assertTrue(
            WindowController.satisfied(
                after, "restore", before
            )
        )

    def test_restore_maximized_to_normal(self):

        before = SimpleNamespace(
            minimized=False,
            maximized=True
        )

        after = SimpleNamespace(
            minimized=False,
            maximized=False
        )

        self.assertTrue(
            WindowController.satisfied(
                after, "restore", before
            )
        )

    def test_failed_restore(self):

        before = SimpleNamespace(
            minimized=True,
            maximized=False
        )

        self.assertFalse(
            WindowController.satisfied(
                before, "restore", before
            )
        )


if __name__ == "__main__":
    unittest.main()
