import unittest

from sovereign.engineering.verification import BehavioralVerifier


class BehavioralVerificationTests(unittest.TestCase):

    def test_correct_result(self):

        self.assertTrue(
            BehavioralVerifier.compare(
                {"kind": "return", "value": 120},
                {"kind": "return", "value": 120}
            )
        )

    def test_incorrect_result(self):

        self.assertFalse(
            BehavioralVerifier.compare(
                {"kind": "return", "value": 119},
                {"kind": "return", "value": 120}
            )
        )

    def test_boolean_not_integer(self):

        self.assertFalse(
            BehavioralVerifier.compare(
                {"kind": "return", "value": 1},
                {"kind": "return", "value": True}
            )
        )

    def test_integer_not_boolean(self):

        self.assertFalse(
            BehavioralVerifier.compare(
                {"kind": "return", "value": True},
                {"kind": "return", "value": 1}
            )
        )

    def test_expected_exception(self):

        self.assertTrue(
            BehavioralVerifier.compare(
                {"kind": "exception", "type": "ValueError"},
                {"kind": "exception", "types": ["ValueError"]}
            )
        )

    def test_unexpected_exception(self):

        self.assertFalse(
            BehavioralVerifier.compare(
                {"kind": "exception", "type": "RuntimeError"},
                {"kind": "exception", "types": ["ValueError"]}
            )
        )

    def test_float_comparison(self):

        self.assertTrue(
            BehavioralVerifier.compare(
                {"kind": "return", "value": 0.30000000000000004},
                {"kind": "return", "value": 0.3}
            )
        )

    def test_invalid_function_name(self):

        with self.assertRaises(ValueError):

            BehavioralVerifier.build_program(
                "pass",
                "invalid.name",
                []
            )

    def test_program_compiles(self):

        program = BehavioralVerifier.build_program(
            "def add(a, b): return a + b",
            "add",
            [2, 3]
        )

        compile(program, "<verification>", "exec")


if __name__ == "__main__":
    unittest.main()
