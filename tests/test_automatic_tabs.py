import unittest

from unittest.mock import Mock

from sovereign.desktop.documents import DocumentController


class AutomaticTabTests(unittest.TestCase):

    def test_tab_creation_failure_prevents_writing(self):

        controller = DocumentController()

        controller.windows = Mock()

        target = Mock(
            handle=100,
            minimized=False
        )

        controller.windows.resolve.return_value = target
        controller.windows.same_identity.return_value = True

        editor = Mock()

        editor.iface_value.CurrentValue = "Original content"

        editor.iface_text.DocumentRange.GetText.return_value = (
            "Original content"
        )

        controller.resolve_editor = Mock(return_value=editor)
        controller.wait_for_editor = controller.resolve_editor

        controller.create_blank_tab = Mock(
            side_effect=RuntimeError("Tab creation failed.")
        )

        with self.assertRaises(RuntimeError):
            controller.write("New document")

        editor.iface_value.SetValue.assert_not_called()

    def test_new_tab_receives_text(self):

        controller = DocumentController()
        controller.windows = Mock()

        target = Mock(handle=100, minimized=False)

        controller.windows.resolve.return_value = target
        controller.windows.same_identity.return_value = True

        original = Mock()
        original.iface_value.CurrentValue = "Original"
        original.iface_text.DocumentRange.GetText.return_value = "Original"

        new = Mock()
        new.iface_value.CurrentValue = ""
        new.iface_text.DocumentRange.GetText.return_value = ""

        def write(text):
            new.iface_value.CurrentValue = text

        new.iface_value.SetValue.side_effect = write

        controller.resolve_editor = Mock(return_value=original)
        controller.wait_for_editor = controller.resolve_editor
        controller.create_blank_tab = Mock(return_value=(new, (2,)))
        controller.tab_state = Mock(return_value=(None, {(1,), (2,)}, (2,)))

        result = controller.write("New document")

        self.assertTrue(result["content_verified"])

        original.iface_value.SetValue.assert_not_called()

        new.iface_value.SetValue.assert_called_once_with(
            "New document"
        )


if __name__ == "__main__":
    unittest.main()
