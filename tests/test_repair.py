import unittest

from unittest.mock import Mock

from sovereign.engineering.repair import RepairEngine


class RepairTests(unittest.TestCase):

    def setUp(self):

        self.engineer = Mock()
        self.verifier = Mock()

        self.engine = RepairEngine(
            self.engineer,
            self.verifier
        )

        self.artifact = {
            "sha256": "original",
            "source": "def add(a, b): return a - b",
            "signatures": [
                {"name": "add", "arguments": "a, b"}
            ]
        }

        self.verifier.inspect.return_value = self.artifact

        self.failed = {
            "sha256": "original",
            "passed": 0,
            "total": 1,
            "all_tests_passed": False,
            "results": [{
                "name": "addition",
                "passed": False,
                "expected": 5,
                "actual": -1
            }]
        }

        self.passed = {
            **self.failed,
            "passed": 1,
            "all_tests_passed": True
        }

    def test_passing_source_not_repaired(self):

        self.verifier.verify.return_value = self.passed

        result = self.engine.repair(
            "add.py", "Add numbers", [{}]
        )

        self.assertEqual(
            result["status"],
            "already_passing"
        )

        self.engineer.create.assert_not_called()

    def test_repair_attempts_bounded(self):

        self.verifier.verify.return_value = self.failed

        self.engineer.create.side_effect = RuntimeError(
            "Generation failed."
        )

        result = self.engine.repair(
            "add.py", "Add numbers", [{}]
        )

        self.assertEqual(
            result["status"],
            "repair_exhausted"
        )

        self.assertEqual(
            self.engineer.create.call_count,
            2
        )

    def test_failure_evidence_included(self):

        instruction = self.engine.build_instruction(
            "Add numbers",
            self.artifact["source"],
            self.failed
        )

        self.assertIn("addition", instruction)
        self.assertIn("return a - b", instruction)
        self.assertIn("FAILED TEST EVIDENCE", instruction)

    def test_original_change_detected(self):

        self.verifier.verify.return_value = {
            **self.failed,
            "sha256": "changed"
        }

        with self.assertRaises(RuntimeError):

            self.engine.repair(
                "add.py", "Add numbers", [{}]
            )

        self.engineer.create.assert_not_called()

    def test_invalid_requirements(self):

        with self.assertRaises(ValueError):

            self.engine.repair(
                "add.py", "", [{}]
            )


if __name__ == "__main__":
    unittest.main()
