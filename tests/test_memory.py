
import tempfile
import unittest

from pathlib import Path

from sovereign.memory.store import MemoryStore
from sovereign.memory.service import (
    MemoryService,
    parse_memory_command
)


class MemoryTests(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = Path(self.temp.name) / "memory.sqlite3"
        self.store = MemoryStore(self.path)

    def test_persistence(self):

        self.store.remember("My preferred editor is VS Code.")

        reopened = MemoryStore(self.path)

        self.assertEqual(reopened.count(), 1)
        self.assertEqual(
            reopened.list_memories()[0]["content"],
            "My preferred editor is VS Code."
        )

    def test_duplicate(self):

        first = self.store.remember("I prefer Linux")
        second = self.store.remember("i prefer linux")

        self.assertEqual(first["id"], second["id"])
        self.assertEqual(self.store.count(), 1)

    def test_recall(self):

        self.store.remember("My preferred editor is VS Code")
        self.store.remember("My favorite color is green")

        results = self.store.recall("preferred editor")

        self.assertEqual(len(results), 1)
        self.assertIn("VS Code", results[0]["content"])

    def test_no_match(self):

        self.store.remember("I prefer Linux")
        self.assertEqual(self.store.recall("astronomy"), [])

    def test_forget(self):

        memory = self.store.remember("Temporary preference")

        self.assertTrue(self.store.forget(memory["id"]))
        self.assertEqual(MemoryStore(self.path).count(), 0)

    def test_missing_id(self):
        self.assertFalse(self.store.forget(999))

    def test_invalid_id(self):

        with self.assertRaises(ValueError):
            self.store.forget(True)

    def test_empty_memory(self):

        with self.assertRaises(ValueError):
            self.store.remember("   ")

    def test_oversized_memory(self):

        with self.assertRaises(ValueError):
            self.store.remember("x" * 1001)

    def test_credential_rejection(self):

        with self.assertRaises(ValueError):
            self.store.remember("My password is example")

    def test_sql_injection_is_data(self):

        self.store.remember("'; DROP TABLE memories; --")
        self.assertEqual(self.store.count(), 1)

    def test_retrieval_limit(self):

        for index in range(10):
            self.store.remember(f"Linux preference {index}")

        self.assertEqual(
            len(self.store.recall("Linux", limit=3)),
            3
        )

    def test_parser_remember(self):

        self.assertEqual(
            parse_memory_command("Remember that I prefer Linux"),
            ("remember", "I prefer Linux")
        )

    def test_parser_recall(self):

        self.assertEqual(
            parse_memory_command("Recall my editor"),
            ("recall", "my editor")
        )

    def test_parser_list(self):

        self.assertEqual(
            parse_memory_command("What do you remember?"),
            ("list", None)
        )

    def test_parser_forget(self):

        self.assertEqual(
            parse_memory_command("Forget memory 1"),
            ("forget", 1)
        )

    def test_negation(self):

        self.assertIsNone(
            parse_memory_command("Do not remember that I prefer Linux")
        )

    def test_conversation_unchanged(self):

        self.assertIsNone(
            parse_memory_command("Explain SQLite")
        )

    def test_service(self):

        service = MemoryService(self.store)

        result = service.execute(("remember", "I prefer Python"))

        self.assertEqual(result["status"], "completed")

        result = service.execute(("recall", "Python"))

        self.assertEqual(len(result["memories"]), 1)

        result = service.execute(("forget", 1))

        self.assertTrue(result["deleted"])


if __name__ == "__main__":
    unittest.main()
