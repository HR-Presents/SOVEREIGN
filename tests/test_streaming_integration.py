import ast
import io
import json
import unittest

from pathlib import Path
from unittest.mock import Mock

from sovereign.intelligence.engine import IntelligenceEngine
from sovereign.intelligence.response import InferenceResponseError


ROOT = Path(__file__).resolve().parents[1]


def frame(content="", done=False, reason="stop"):
    event = {
        "done": done,
        "message": {"content": content},
    }

    if done:
        event["done_reason"] = reason

    return json.dumps(event).encode("utf-8") + b"\n"


class StreamingIntegrationTests(unittest.TestCase):

    def make_engine(self, raw):
        engine = IntelligenceEngine()
        engine.history = []
        engine.opener = Mock()
        engine.opener.open.return_value = io.BytesIO(raw)

        return engine

    def test_valid_conversation(self):
        engine = self.make_engine(
            frame("Ready") + frame(done=True)
        )

        answer = "".join(engine.stream("Hello"))

        self.assertEqual(answer, "Ready")
        self.assertEqual(len(engine.history), 2)
        self.assertEqual(
            engine.history[-1]["content"],
            "Ready",
        )

    def test_incomplete_conversation_not_saved(self):
        engine = self.make_engine(frame("Partial"))

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assertEqual(engine.history, [])

    def test_truncated_conversation_not_saved(self):
        engine = self.make_engine(
            frame("Partial") +
            frame(done=True, reason="length")
        )

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assertEqual(engine.history, [])

    def test_malformed_conversation_not_saved(self):
        engine = self.make_engine(
            frame("Partial") + b"invalid\n"
        )

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assertEqual(engine.history, [])

    def test_provider_failure_not_saved(self):
        engine = self.make_engine(
            frame("Partial") +
            b'{"error":"Provider failure"}\n'
        )

        with self.assertRaises(InferenceResponseError):
            list(engine.stream("Hello"))

        self.assertEqual(engine.history, [])

    def test_cancelled_stream_not_saved(self):
        engine = self.make_engine(
            frame("Partial") + frame(done=True)
        )

        stream = engine.stream("Hello")

        self.assertEqual(next(stream), "Partial")

        stream.close()

        self.assertEqual(engine.history, [])

    def test_streaming_clients_use_validator(self):
        clients = (
            "sovereign/intelligence/engine.py",
            "sovereign/browser/research.py",
        )

        for relative in clients:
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

                self.assertIn("iter_events", calls)

    def test_research_uses_strict_json(self):
        tree = ast.parse(
            (ROOT / "sovereign/browser/research.py")
            .read_text(encoding="utf-8-sig")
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
