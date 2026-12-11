import ast
import io
import unittest
from pathlib import Path

from sovereign.intelligence.response import (
    InferenceResponseError,
    decode_object,
    read_object,
    MAX_RESPONSE_BYTES,
)


ROOT = Path(__file__).resolve().parents[1]

CLIENTS = (
    "sovereign/agent/planner.py",
    "sovereign/engineering/engine.py",
    "sovereign/intelligence/documents.py",
)


class BoundedInferenceTests(unittest.TestCase):

    def test_positive_numeric_overflow(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'{"value":1e999}')

    def test_negative_numeric_overflow(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'{"value":-1e999}')

    def test_nested_numeric_overflow(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'{"values":[1e999]}')

    def test_finite_number(self):
        self.assertEqual(
            decode_object(b'{"value":1.25}'),
            {"value": 1.25},
        )

    def test_default_response_budget(self):
        stream = io.BytesIO(
            b"x" * (MAX_RESPONSE_BYTES + 100)
        )

        with self.assertRaises(InferenceResponseError):
            read_object(stream)

        self.assertEqual(
            stream.tell(),
            MAX_RESPONSE_BYTES + 1,
        )

    def test_clients_use_bounded_reader(self):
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

                self.assertIn("read_object", calls)
                self.assertNotIn("json.load", calls)


if __name__ == "__main__":
    unittest.main()
