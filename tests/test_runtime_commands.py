import unittest
from unittest.mock import Mock

from sovereign.main import Sovereign
from sovereign.commands import CommandRouter
from sovereign.uncertainty import UncertaintyDetector


class RuntimeCommandTests(unittest.TestCase):

    def setUp(self):

        self.runtime = Sovereign.__new__(Sovereign)

        self.runtime.router = CommandRouter()
        self.runtime.uncertainty = UncertaintyDetector()
        self.runtime.intelligence = Mock()
        self.runtime.intelligence.history = []
        self.runtime.synthesis = Mock()
        self.runtime.respond = Mock()
        self.runtime.announce = Mock()

    def test_keyboard_exit(self):

        result = self.runtime.handle_input("/exit")

        self.assertFalse(result)
        self.runtime.respond.assert_not_called()
        self.runtime.synthesis.stop.assert_called_once()

    def test_voice_exit(self):

        result = self.runtime.handle_input(
            "Shut down Sovereign.",
            spoken=True,
        )

        self.assertFalse(result)
        self.runtime.respond.assert_not_called()

    def test_polite_voice_exit(self):

        result = self.runtime.handle_input(
            "Can you shut down Sovereign please?",
            spoken=True,
        )

        self.assertFalse(result)

    def test_keyboard_reset(self):

        result = self.runtime.handle_input("/reset")

        self.assertTrue(result)
        self.runtime.intelligence.reset.assert_called_once()
        self.runtime.respond.assert_not_called()

    def test_voice_reset(self):

        result = self.runtime.handle_input(
            "Clear conversation.",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.intelligence.reset.assert_called_once()

    def test_status(self):

        result = self.runtime.handle_input("/status")

        self.assertTrue(result)
        self.runtime.announce.assert_called_once()
        self.runtime.respond.assert_not_called()

    def test_ambiguous_shutdown(self):

        result = self.runtime.handle_input(
            "Can you shut down please?",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.announce.assert_called_once()
        self.runtime.respond.assert_not_called()
        self.runtime.synthesis.stop.assert_not_called()

    def test_windows_shutdown_is_not_runtime_exit(self):

        result = self.runtime.handle_input(
            "Shut down my computer.",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.respond.assert_called_once()
        self.runtime.synthesis.stop.assert_not_called()

    def test_negated_shutdown(self):

        result = self.runtime.handle_input(
            "Do not shut down Sovereign.",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.respond.assert_called_once()

    def test_conversation(self):

        result = self.runtime.handle_input(
            "How are you doing today?"
        )

        self.assertTrue(result)

        self.runtime.respond.assert_called_once_with(
            "How are you doing today?"
        )

    def test_empty_input(self):

        result = self.runtime.handle_input(" ")

        self.assertTrue(result)
        self.runtime.respond.assert_not_called()
        self.runtime.announce.assert_not_called()

    def test_legacy_exit_alias(self):

        result = self.runtime.handle_input("\\exit")

        self.assertFalse(result)


    def test_uncertain_voice_shutdown(self):

        result = self.runtime.handle_input(
            "Shirt down Sovereign",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.announce.assert_called_once()
        self.runtime.respond.assert_not_called()
        self.runtime.synthesis.stop.assert_not_called()

    def test_uncertain_voice_reset(self):

        result = self.runtime.handle_input(
            "Clear the conversasion",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.announce.assert_called_once()
        self.runtime.intelligence.reset.assert_not_called()
        self.runtime.respond.assert_not_called()

    def test_uncertain_voice_status(self):

        result = self.runtime.handle_input(
            "Show runtime statis",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.announce.assert_called_once()
        self.runtime.respond.assert_not_called()

    def test_uncertain_keyboard_input(self):

        result = self.runtime.handle_input(
            "Shirt down Sovereign",
            spoken=False,
        )

        self.assertTrue(result)
        self.runtime.respond.assert_called_once()
        self.runtime.announce.assert_not_called()

    def test_uncertainty_does_not_authorize_later_input(self):

        self.runtime.handle_input(
            "Shirt down Sovereign",
            spoken=True,
        )

        result = self.runtime.handle_input(
            "Yes",
            spoken=True,
        )

        self.assertTrue(result)
        self.runtime.synthesis.stop.assert_not_called()

    def test_exact_command_after_clarification(self):

        self.runtime.handle_input(
            "Shirt down Sovereign",
            spoken=True,
        )

        result = self.runtime.handle_input(
            "/exit"
        )

        self.assertFalse(result)
        self.runtime.synthesis.stop.assert_called_once()


if __name__ == "__main__":
    unittest.main()
