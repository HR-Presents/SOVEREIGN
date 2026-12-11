import io
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock

from sovereign.memory.context import ContextMemory
from sovereign.intelligence.engine import IntelligenceEngine
from sovereign.intelligence.response import InferenceResponseError


def frame(content="", done=False, reason="stop"):
    event = {
        "done": done,
        "message": {"content": content},
    }

    if done:
        event["done_reason"] = reason

    return json.dumps(event).encode("utf-8") + b"\n"


class PersistentStreamSecurityTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = Path(self.temp.name) / "memory.db"

        self.memory = ContextMemory(self.path)
        self.memory.set_history_enabled(True)

    def make_engine(self, raw):
        engine = IntelligenceEngine(self.memory)

        engine.opener = Mock()
        engine.opener.open.return_value = io.BytesIO(raw)

        return engine

    def assert_database_empty(self):
        reopened = ContextMemory(self.path)
        self.assertEqual(reopened.recent_messages(), [])

    def test_valid_response_persisted(self):
        engine = self.make_engine(
            frame("Ready") + frame(done=True)
        )

        self.assertEqual(
            "".join(engine.stream("Hello")),
            "Ready",
        )

        reopened = ContextMemory(self.path)

        self.assertEqual(
            reopened.recent_messages(),
            [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Ready"},
            ],
        )

    def test_incomplete_response_not_saved(self):
        engine = self.make_engine(frame("Partial"))

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assertEqual(engine.history, [])
        self.assert_database_empty()

    def test_truncated_response_not_saved(self):
        engine = self.make_engine(
            frame("Partial") +
            frame(done=True, reason="length")
        )

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assertEqual(engine.history, [])
        self.assert_database_empty()

    def test_malformed_response_not_saved(self):
        engine = self.make_engine(
            frame("Partial") + b"invalid\n"
        )

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assert_database_empty()

    def test_cancelled_response_not_saved(self):
        engine = self.make_engine(
            frame("Partial") + frame(done=True)
        )

        stream = engine.stream("Hello")

        self.assertEqual(next(stream), "Partial")

        stream.close()

        self.assertEqual(engine.history, [])
        self.assert_database_empty()

    def test_provider_error_not_saved(self):
        engine = self.make_engine(
            frame("Partial") +
            b'{"error":"Provider failure"}\n'
        )

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assert_database_empty()

    def test_existing_history_preserved_after_failure(self):
        self.memory.save_turn("Previous", "Valid")

        baseline = self.memory.recent_messages()

        engine = self.make_engine(frame("Partial"))

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("New question"))

        reopened = ContextMemory(self.path)

        self.assertEqual(
            reopened.recent_messages(),
            baseline,
        )

    def test_disabled_history_not_persisted(self):
        self.memory.set_history_enabled(False)

        engine = self.make_engine(
            frame("Ready") + frame(done=True)
        )

        self.assertEqual(
            "".join(engine.stream("Hello")),
            "Ready",
        )

        reopened = ContextMemory(self.path)
        reopened.set_history_enabled(True)

        self.assertEqual(reopened.recent_messages(), [])


if __name__ == "__main__":
    unittest.main()
