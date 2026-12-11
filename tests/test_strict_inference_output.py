import ast
import unittest
from pathlib import Path

from sovereign.intelligence.response import (
    decode_object,
    completed_content,
    InferenceResponseError,
)


ROOT = Path(__file__).resolve().parents[1]

CLIENTS = (
    "sovereign/agent/planner.py",
    "sovereign/browser/planner.py",
    "sovereign/engineering/engine.py",
    "sovereign/intelligence/documents.py",
)


def envelope(content, reason="stop"):
    return {
        "done": True,
        "done_reason": reason,
        "message": {"content": content},
    }


class StrictInferenceOutputTests(unittest.TestCase):

    def test_valid_structured_content(self):
        result = envelope('{"steps":[]}')

        self.assertEqual(
            decode_object(
                completed_content(result).encode("utf-8")
            ),
            {"steps": []},
        )

    def test_duplicate_plan_keys(self):
        result = envelope(
            '{"steps":[],"steps":[{"tool":"unknown"}]}'
        )

        with self.assertRaises(InferenceResponseError):
            decode_object(
                completed_content(result).encode("utf-8")
            )

    def test_nested_duplicate_arguments(self):
        result = envelope(
            '{"arguments":{"app":"notepad","app":"paint"}}'
        )

        with self.assertRaises(InferenceResponseError):
            decode_object(
                completed_content(result).encode("utf-8")
            )

    def test_inner_numeric_overflow(self):
        result = envelope('{"value":1e999}')

        with self.assertRaises(InferenceResponseError):
            decode_object(
                completed_content(result).encode("utf-8")
            )

    def test_unexpected_termination(self):
        for reason in ("length", "error", "", None):
            with self.subTest(reason=reason):
                with self.assertRaises(InferenceResponseError):
                    completed_content(
                        envelope("Partial", reason)
                    )

    def test_missing_termination_reason(self):
        result = envelope("Partial")
        del result["done_reason"]

        with self.assertRaises(InferenceResponseError):
            completed_content(result)

    def test_provider_error_with_content(self):
        result = envelope("Apparently valid")
        result["error"] = "Provider failure"

        with self.assertRaises(InferenceResponseError):
            completed_content(result)

    def test_completion_validation_integration(self):
        for relative in CLIENTS:
            with self.subTest(client=relative):
                tree = ast.parse(
                    (ROOT / relative).read_text(
                        encoding="utf-8-sig"
                    )
                )

                calls = [
                    ast.unparse(node.func)
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Call)
                ]

                self.assertIn("completed_content", calls)

    def test_structured_validation_integration(self):
        for relative in CLIENTS[:3]:
            with self.subTest(client=relative):
                tree = ast.parse(
                    (ROOT / relative).read_text(
                        encoding="utf-8-sig"
                    )
                )

                calls = [
                    ast.unparse(node.func)
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Call)
                ]

                self.assertIn("decode_object", calls)
                self.assertNotIn("json.loads", calls)


if __name__ == "__main__":
    unittest.main()
