
import io
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import MagicMock

from sovereign.memory.context import ContextMemory
from sovereign.memory.runtime import spoken_memory_response
from sovereign.intelligence.engine import IntelligenceEngine


class ContextMemoryTests(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = Path(self.temp.name) / "memory.sqlite3"
        self.memory = ContextMemory(self.path)

    def test_history_disabled_by_default(self):

        self.assertFalse(self.memory.history_enabled())
        self.assertFalse(self.memory.save_turn("Hello", "Hi"))
        self.assertEqual(self.memory.recent_messages(), [])

    def test_history_persistence(self):

        self.memory.set_history_enabled(True)
        self.memory.save_turn("Hello", "Hi")

        reopened = ContextMemory(self.path)

        self.assertTrue(reopened.history_enabled())

        self.assertEqual(
            reopened.recent_messages(),
            [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi"}
            ]
        )

    def test_disable_history(self):

        self.memory.set_history_enabled(True)
        self.memory.save_turn("Hello", "Hi")
        self.memory.set_history_enabled(False)
        self.memory.set_history_enabled(True)

        self.assertEqual(self.memory.recent_messages(), [])

    def test_clear_preserves_preferences(self):

        self.memory.remember("I prefer Linux")
        self.memory.set_history_enabled(True)
        self.memory.save_turn("Hello", "Hi")
        self.memory.clear_conversation()

        self.assertEqual(self.memory.count(), 1)
        self.assertEqual(self.memory.recent_messages(), [])

    def test_sensitive_turn_rejected(self):

        self.memory.set_history_enabled(True)

        self.assertFalse(
            self.memory.save_turn(
                "My password is example",
                "Understood"
            )
        )

    def test_relevant_context(self):

        self.memory.remember("My editor is VS Code")
        self.memory.remember("My favorite color is green")

        result = self.memory.relevant_context("Which editor?")

        self.assertEqual(len(result), 1)
        self.assertIn("VS Code", result[0]["content"])

    def test_context_budget(self):

        for index in range(10):
            self.memory.remember(
                f"Linux {index} " + "x" * 180
            )

        result = self.memory.relevant_context("Linux")

        self.assertLessEqual(
            sum(len(item["content"]) for item in result),
            400
        )

    def test_task_persistence(self):

        self.memory.record_task(
            "desktop", "completed", True
        )

        reopened = ContextMemory(self.path)
        task = reopened.recent_tasks()[0]

        self.assertEqual(task["category"], "desktop")
        self.assertEqual(task["outcome"], "completed")
        self.assertEqual(task["verified"], 1)

    def test_task_failure(self):

        self.memory.record_task(
            "research", "failed", False
        )

        self.assertEqual(
            self.memory.recent_tasks()[0]["verified"],
            0
        )

    def test_clear_tasks(self):

        self.memory.record_task(
            "desktop", "completed", True
        )

        self.memory.clear_tasks()

        self.assertEqual(self.memory.recent_tasks(), [])

    def test_spoken_recall(self):

        response = spoken_memory_response({
            "operation": "recall",
            "memories": [
                {"id": 1, "content": "My editor is VS Code"}
            ]
        })

        self.assertIn("VS Code", response)

    def test_engine_injects_relevant_memory(self):

        self.memory.remember("My editor is VS Code")

        engine = IntelligenceEngine(self.memory)

        response = MagicMock()

        response.__enter__.return_value = io.BytesIO(
            json.dumps({
                "message": {"content": "VS Code."},
                "done": False
            }).encode("utf-8") + b"\n" +
            json.dumps({
                "message": {"content": ""},
                "done": True,
                "done_reason": "stop"
            }).encode("utf-8") + b"\n"
        )

        engine.opener = MagicMock()
        engine.opener.open.return_value = response

        answer = "".join(engine.stream("Which editor?"))

        self.assertEqual(answer, "VS Code.")

        request = engine.opener.open.call_args.args[0]
        payload = json.loads(request.data)

        self.assertIn(
            "My editor is VS Code",
            payload["messages"][0]["content"]
        )

    def test_engine_restores_history(self):

        self.memory.set_history_enabled(True)
        self.memory.save_turn("Hello", "Hi")

        engine = IntelligenceEngine(self.memory)

        self.assertEqual(len(engine.history), 2)

        engine.reset()

        self.assertEqual(engine.history, [])
        self.assertEqual(self.memory.recent_messages(), [])


if __name__ == "__main__":
    unittest.main()
