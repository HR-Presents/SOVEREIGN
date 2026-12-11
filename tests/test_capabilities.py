
import unittest
from unittest.mock import Mock

from sovereign.agent.tools import (
    create_registry, verify_result
)


class CapabilityTests(unittest.TestCase):

    def test_registry(self):
        names = {
            item["name"]
            for item in create_registry().describe()
        }
        self.assertEqual(len(names), 10)
        self.assertTrue({
            "browser_navigate",
            "browser_observe",
            "browser_close",
        }.issubset(names))
        self.assertIn("control_window", names)
        self.assertIn("save_document", names)
        self.assertIn("write_notepad", names)

    def test_missing_evidence(self):
        self.assertFalse(verify_result("open_app", {}))

    def test_positive_window_evidence(self):
        self.assertTrue(verify_result(
            "open_app", {"window_verified": True}
        ))

    def test_non_boolean_evidence(self):
        self.assertFalse(verify_result(
            "open_app", {"window_verified": 1}
        ))

    def test_conflicting_evidence(self):
        self.assertFalse(verify_result(
            "open_app",
            {"window_verified": True, "verified": False}
        ))

    def test_document_hash_required(self):
        self.assertFalse(verify_result(
            "save_document", {"file_verified": True}
        ))

    def test_document_hash(self):
        self.assertTrue(verify_result(
            "save_document",
            {"file_verified": True, "sha256": "a" * 64}
        ))

    def test_notepad_evidence(self):
        self.assertTrue(verify_result(
            "write_notepad", {"content_verified": True}
        ))

    def test_unknown_capability(self):
        self.assertFalse(verify_result(
            "unknown", {"verified": True}
        ))

    def test_read_only_capabilities(self):
        registry = create_registry()
        for name in ("system_info", "current_time"):
            self.assertTrue(verify_result(
                name, registry.execute(name, {})
            ))

    def test_document_approval_required(self):
        registry = create_registry()
        with self.assertRaises(PermissionError):
            registry.execute(
                "save_document",
                {"filename": "test.txt", "text": "Hello"}
            )

    def test_long_document_validation(self):
        registry = create_registry()
        registry.validate(
            "write_notepad", {"text": "a" * 1000}
        )
        with self.assertRaises(ValueError):
            registry.validate(
                "write_notepad", {"text": "a" * 20001}
            )

    def test_window_policy(self):
        registry = create_registry()
        with self.assertRaises(PermissionError):
            registry.execute(
                "control_window",
                {"app": "powershell", "operation": "focus"},
                approve=lambda *_: True
            )


if __name__ == "__main__":
    unittest.main()
