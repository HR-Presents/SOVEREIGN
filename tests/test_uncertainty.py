import unittest

from sovereign.commands import Command
from sovereign.uncertainty import UncertaintyDetector


class UncertaintyTests(unittest.TestCase):

    def setUp(self):

        self.detector = UncertaintyDetector()

    def test_misrecognized_shutdown(self):

        result = self.detector.detect(
            "Shirt down Sovereign"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result.command, Command.EXIT)

    def test_misrecognized_reset(self):

        result = self.detector.detect(
            "Clear the conversasion"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result.command, Command.RESET)

    def test_misrecognized_status(self):

        result = self.detector.detect(
            "Show runtime statis"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result.command, Command.STATUS)

    def test_exact_command_bypasses_detector(self):

        self.assertIsNone(
            self.detector.detect("Shut down Sovereign")
        )

    def test_negation(self):

        self.assertIsNone(
            self.detector.detect(
                "Do not shut down Sovereign"
            )
        )

    def test_windows_shutdown(self):

        self.assertIsNone(
            self.detector.detect(
                "Shut down my computer"
            )
        )

    def test_normal_conversation(self):

        self.assertIsNone(
            self.detector.detect(
                "How are you doing today?"
            )
        )

    def test_explanation_request(self):

        self.assertIsNone(
            self.detector.detect(
                "Explain how to shut down Sovereign"
            )
        )

    def test_empty_input(self):

        self.assertIsNone(
            self.detector.detect("")
        )


if __name__ == "__main__":
    unittest.main()
