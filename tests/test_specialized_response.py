import io
import json
import unittest
from unittest.mock import patch

from sovereign.intelligence import structured
from sovereign.intelligence.response import (
    InferenceResponseError,
)


def envelope(content, reason="stop"):
    return json.dumps({
        "done": True,
        "done_reason": reason,
        "message": {"content": content},
    }).encode("utf-8")


class SpecializedResponseTests(unittest.TestCase):

    def run_worker(self, raw):
        output = io.StringIO()

        stdin = io.TextIOWrapper(
            io.BytesIO(b'{"model":"test"}'),
            encoding="utf-8",
        )

        with patch.object(structured.sys, "stdin", stdin):
            with patch.object(structured.sys, "stdout", output):
                with patch.object(
                    structured, "build_local_opener"
                ) as opener:
                    opener.return_value.open.return_value = (
                        io.BytesIO(raw)
                    )

                    structured.main()

        return json.loads(output.getvalue())

    def test_valid_worker_response(self):
        self.assertEqual(
            self.run_worker(envelope('{"answer":"ready"}')),
            {"answer": "ready"},
        )

    def test_worker_rejects_duplicate_keys(self):
        with self.assertRaises(InferenceResponseError):
            self.run_worker(
                envelope('{"answer":1,"answer":2}')
            )

    def test_worker_rejects_numeric_overflow(self):
        with self.assertRaises(InferenceResponseError):
            self.run_worker(
                envelope('{"answer":1e999}')
            )

    def test_worker_rejects_non_object(self):
        with self.assertRaises(InferenceResponseError):
            self.run_worker(envelope('[]'))

    def test_worker_rejects_truncation(self):
        with self.assertRaises(ValueError):
            self.run_worker(
                envelope('{"answer":1}', "length")
            )

    def test_worker_rejects_oversized_response(self):
        with self.assertRaises(ValueError):
            self.run_worker(b"x" * 65537)

    def test_worker_rejects_provider_error(self):
        raw = json.dumps({
            "done": True,
            "done_reason": "stop",
            "error": "Provider failure",
            "message": {
                "content": '{"answer":"ready"}'
            },
        }).encode("utf-8")

        with self.assertRaises(InferenceResponseError):
            self.run_worker(raw)

    def test_worker_rejects_invalid_utf8(self):
        with self.assertRaises(InferenceResponseError):
            self.run_worker(b'\xff')


if __name__ == "__main__":
    unittest.main()
