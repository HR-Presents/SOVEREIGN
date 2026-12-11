import io
import json
import unittest

from sovereign.intelligence.streaming import iter_events
from sovereign.intelligence.response import (
    InferenceResponseError,
)


def frame(content="", done=False, reason="stop"):
    event = {
        "done": done,
        "message": {"content": content},
    }

    if done:
        event["done_reason"] = reason

    return json.dumps(event).encode("utf-8") + b"\n"


class StreamingSecurityTests(unittest.TestCase):

    def parse(self, raw, **kwargs):
        return list(iter_events(io.BytesIO(raw), **kwargs))

    def test_valid_stream(self):
        events = self.parse(
            frame("Hello") +
            frame(" world") +
            frame(done=True)
        )

        self.assertEqual(len(events), 3)
        self.assertIs(events[-1]["done"], True)

    def test_incomplete_stream(self):
        with self.assertRaises(InferenceResponseError):
            self.parse(frame("Partial"))

    def test_empty_stream(self):
        with self.assertRaises(InferenceResponseError):
            self.parse(b"")

    def test_truncated_completion(self):
        with self.assertRaises(InferenceResponseError):
            self.parse(frame("Partial", True, "length"))

    def test_invalid_completion_flag(self):
        raw = b'{"done":"true","message":{"content":"x"}}\n'

        with self.assertRaises(InferenceResponseError):
            self.parse(raw)

    def test_duplicate_keys(self):
        raw = b'{"done":false,"done":true}\n'

        with self.assertRaises(InferenceResponseError):
            self.parse(raw)

    def test_invalid_utf8(self):
        with self.assertRaises(InferenceResponseError):
            self.parse(b"\xff\n")

    def test_invalid_json(self):
        with self.assertRaises(InferenceResponseError):
            self.parse(b"invalid\n")

    def test_provider_error(self):
        with self.assertRaises(InferenceResponseError):
            self.parse(b'{"error":"failed"}\n')

    def test_invalid_message(self):
        raw = b'{"done":false,"message":[]}\n'

        with self.assertRaises(InferenceResponseError):
            self.parse(raw)

    def test_invalid_content(self):
        raw = b'{"done":false,"message":{"content":42}}\n'

        with self.assertRaises(InferenceResponseError):
            self.parse(raw)

    def test_event_limit(self):
        stream = io.BytesIO(b"x" * 1000)

        with self.assertRaises(InferenceResponseError):
            list(iter_events(stream, event_limit=64))

        self.assertEqual(stream.tell(), 65)

    def test_total_limit(self):
        raw = frame("hello") + frame(done=True)

        with self.assertRaises(InferenceResponseError):
            self.parse(raw, total_limit=len(raw) - 1)

    def test_event_count_limit(self):
        raw = frame("a") + frame("b") + frame(done=True)

        with self.assertRaises(InferenceResponseError):
            self.parse(raw, event_count_limit=2)

    def test_blank_lines(self):
        events = self.parse(
            b"\n\n" + frame(done=True)
        )

        self.assertEqual(len(events), 1)

    def test_blank_lines_count_towards_budget(self):
        with self.assertRaises(InferenceResponseError):
            self.parse(b"\n" * 100, total_limit=16)

    def test_missing_completion_reason(self):
        raw = b'{"done":true,"message":{"content":""}}\n'

        with self.assertRaises(InferenceResponseError):
            self.parse(raw)

    def test_numeric_overflow(self):
        raw = (
            b'{"done":false,"message":{"content":"x"},'
            b'"value":1e999}\n'
        )

        with self.assertRaises(InferenceResponseError):
            self.parse(raw)

    def test_invalid_limits(self):
        for value in (0, -1, True, None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.parse(
                        frame(done=True),
                        event_limit=value,
                    )


if __name__ == "__main__":
    unittest.main()
