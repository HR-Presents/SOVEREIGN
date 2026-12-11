import io
import unittest

from sovereign.intelligence.response import (
    InferenceResponseError,
    decode_object,
    read_object,
    completed_content,
)


class InferenceResponseTests(unittest.TestCase):

    def test_valid_json(self):
        self.assertEqual(
            decode_object(b'{"answer":"ready"}'),
            {"answer": "ready"},
        )

    def test_duplicate_keys(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'{"a":1,"a":2}')

    def test_nested_duplicate_keys(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'{"a":{"b":1,"b":2}}')

    def test_invalid_json(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'invalid')

    def test_invalid_utf8(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'\xff')

    def test_non_object(self):
        for raw in (b'[]', b'null', b'123', b'"text"'):
            with self.subTest(raw=raw):
                with self.assertRaises(InferenceResponseError):
                    decode_object(raw)

    def test_non_finite_constants(self):
        for value in (b'NaN', b'Infinity', b'-Infinity'):
            with self.subTest(value=value):
                with self.assertRaises(InferenceResponseError):
                    decode_object(b'{"value":' + value + b'}')

    def test_empty_response(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'')

    def test_oversized_response(self):
        with self.assertRaises(InferenceResponseError):
            decode_object(b'{"a":1}', limit=4)

    def test_bounded_read(self):
        stream = io.BytesIO(b'x' * 100)

        with self.assertRaises(InferenceResponseError):
            read_object(stream, limit=16)

        self.assertEqual(stream.tell(), 17)

    def test_valid_bounded_read(self):
        self.assertEqual(
            read_object(io.BytesIO(b'{"a":1}')),
            {"a": 1},
        )

    def test_completed_response(self):
        self.assertEqual(
            completed_content({
                "done": True,
                "done_reason": "stop",
                "message": {"content": "Ready"},
            }),
            "Ready",
        )

    def test_incomplete_response(self):
        with self.assertRaises(InferenceResponseError):
            completed_content({
                "done": False,
                "message": {"content": "Partial"},
            })

    def test_truncated_response(self):
        with self.assertRaises(InferenceResponseError):
            completed_content({
                "done": True,
                "done_reason": "length",
                "message": {"content": "Partial"},
            })

    def test_provider_error(self):
        with self.assertRaises(InferenceResponseError):
            completed_content({
                "error": "Provider unavailable",
            })

    def test_invalid_message(self):
        with self.assertRaises(InferenceResponseError):
            completed_content({
                "done": True,
                "done_reason": "stop",
                "message": "Invalid",
            })

    def test_empty_content(self):
        with self.assertRaises(InferenceResponseError):
            completed_content({
                "done": True,
                "done_reason": "stop",
                "message": {"content": " "},
            })

    def test_non_string_content(self):
        with self.assertRaises(InferenceResponseError):
            completed_content({
                "done": True,
                "done_reason": "stop",
                "message": {"content": 123},
            })

    def test_invalid_limit(self):
        for limit in (0, -1, True, None):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    read_object(
                        io.BytesIO(b'{}'),
                        limit=limit,
                    )


if __name__ == "__main__":
    unittest.main()
