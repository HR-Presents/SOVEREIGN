import unittest

from unittest.mock import Mock
from sovereign.desktop.documents import DocumentController


class DocumentTests(unittest.TestCase):

    def setUp(self):

        self.controller = DocumentController()
        self.controller.windows = Mock()

        self.target = Mock(
            handle=100,
            minimized=False
        )

        self.controller.windows.resolve.return_value = (
            self.target
        )

        self.controller.windows.same_identity.return_value = True

        self.editor = Mock()

        self.editor.iface_text.DocumentRange.GetText.return_value = ""


        self.controller.resolve_editor = Mock(
            return_value=self.editor
        )
        self.controller.wait_for_editor = self.controller.resolve_editor

    def test_blank_editor(self):

        self.assertTrue(
            DocumentController.is_blank("", "")
        )

    def test_native_empty_marker(self):

        self.assertTrue(
            DocumentController.is_blank("\r", "\r")
        )

    def test_multiple_newlines_protected(self):

        self.assertFalse(
            DocumentController.is_blank("\n\n", "\n\n")
        )

    def test_spaces_protected(self):

        self.assertFalse(
            DocumentController.is_blank(" ", " ")
        )

    def test_interface_mismatch(self):

        self.assertFalse(
            DocumentController.is_blank("", "Existing text")
        )

    def test_empty_text(self):

        with self.assertRaises(ValueError):
            self.controller.write("")

    def test_oversized_text(self):

        with self.assertRaises(ValueError):
            self.controller.write("x" * 20001)

    def test_existing_document_protected(self):

        self.editor.iface_value.CurrentValue = "Original content"

        self.editor.iface_text.DocumentRange.GetText.return_value = (
            "Original content"
        )

        self.controller.create_blank_tab = Mock(
            side_effect=PermissionError(
                "New document could not be safely created."
            )
        )

        with self.assertRaises(PermissionError):
            self.controller.write("Replacement")

        self.controller.create_blank_tab.assert_called_once()

        self.editor.iface_value.SetValue.assert_not_called()


    def test_changed_window_rejected(self):

        self.controller.windows.same_identity.return_value = False

        with self.assertRaises(RuntimeError):
            self.controller.write("Hello")

        self.editor.iface_value.SetValue.assert_not_called()

    def test_verified_write(self):

        value = self.editor.iface_value
        value.CurrentValue = ""

        def update(text):
            value.CurrentValue = text

        value.SetValue.side_effect = update

        result = self.controller.write(
            "Hello from Sovereign."
        )

        self.assertTrue(result["content_verified"])

    def test_line_ending_normalization(self):

        self.assertEqual(
            DocumentController.normalize("a\r\nb"),
            "a\nb"
        )

    def test_restore_failure_blocks_write(self):

        self.target.minimized = True

        self.controller.windows.execute.return_value = {
            "window_verified": False
        }

        with self.assertRaises(RuntimeError):
            self.controller.write("Hello")

        self.editor.iface_value.SetValue.assert_not_called()


if __name__ == "__main__":
    unittest.main()
