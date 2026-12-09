import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from sovereign.engineering.engine import (
    EngineeringEngine,
    parse_engineering_command
)


class EngineeringTests(unittest.TestCase):

    def test_valid_filename(self):

        self.assertEqual(
            EngineeringEngine.validate_filename("report.py"),
            "report.py"
        )

    def test_traversal_denied(self):

        with self.assertRaises(PermissionError):
            EngineeringEngine.validate_filename("../main.py")

    def test_reserved_filename(self):

        with self.assertRaises(PermissionError):
            EngineeringEngine.validate_filename("CON.py")

    def test_non_python_denied(self):

        with self.assertRaises(PermissionError):
            EngineeringEngine.validate_filename("script.exe")

    def test_valid_source(self):

        result = EngineeringEngine.inspect_code(
            "def add(a, b):\n    return a + b\n"
        )

        self.assertTrue(result["syntax_valid"])
        self.assertEqual(result["functions"], ["add"])
        self.assertFalse(result["executed"])

    def test_invalid_source(self):

        with self.assertRaises(SyntaxError):
            EngineeringEngine.inspect_code("def broken(")

    def test_empty_source(self):

        with self.assertRaises(ValueError):
            EngineeringEngine.inspect_code("")

    def test_import_discovery(self):

        result = EngineeringEngine.inspect_code(
            "import json\nfrom pathlib import Path\n"
        )

        self.assertEqual(
            result["imports"],
            ["json", "pathlib"]
        )

    def test_verified_creation(self):

        with tempfile.TemporaryDirectory() as directory:

            engine = EngineeringEngine()

            with patch.object(
                engine, "workspace",
                return_value=Path(directory)
            ), patch.object(
                engine, "generate",
                return_value="print('hello')\n"
            ):

                result = engine.create(
                    "hello world",
                    "hello.py"
                )

                self.assertTrue(result["file_verified"])
                self.assertTrue(result["syntax_valid"])
                self.assertFalse(result["executed"])

    def test_no_overwrite(self):

        with tempfile.TemporaryDirectory() as directory:

            root = Path(directory)

            target = root / "hello.py"

            target.write_text(
                "original",
                encoding="utf-8"
            )

            engine = EngineeringEngine()

            with patch.object(
                engine, "workspace",
                return_value=root
            ), patch.object(
                engine, "generate"
            ) as generate:

                with self.assertRaises(FileExistsError):
                    engine.create("new", "hello.py")

                generate.assert_not_called()

            self.assertEqual(
                target.read_text(encoding="utf-8"),
                "original"
            )

    def test_command_routing(self):

        self.assertEqual(
            parse_engineering_command(
                "Create a Python script to add numbers "
                "and save it as calculator.py"
            ),
            ("to add numbers", "calculator.py")
        )

    def test_negation(self):

        self.assertIsNone(
            parse_engineering_command(
                "Do not create a Python script "
                "to add numbers and save it as test.py"
            )
        )


if __name__ == "__main__":
    unittest.main()
