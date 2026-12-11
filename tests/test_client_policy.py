import unittest

from sovereign.intelligence.client_policy import (
    apply_client_policy, LIMITS
)

class ClientPolicyTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from unittest.mock import patch

        for name, value in [
            ("get_cpu_threads", 6),
            ("get_context_limit", 8192),
        ]:
            fixture = patch(
                "sovereign.intelligence.client_policy." + name,
                return_value=value,
            )
            fixture.start()
            cls.addClassCleanup(fixture.stop)


    def test_cpu(self):
        self.assertEqual(apply_client_policy({}, "conversation")["options"]["num_gpu"], 0)

    def test_threads(self):
        self.assertEqual(apply_client_policy({}, "conversation")["options"]["num_thread"], 6)

    def test_model(self):
        self.assertEqual(apply_client_policy({}, "conversation")["model"], "qwen3.5:2b")

    def test_residency(self):
        self.assertEqual(apply_client_policy({}, "conversation")["keep_alive"], "30m")

    def test_workloads(self):
        for workload, limits in LIMITS.items():
            result = apply_client_policy({}, workload)["options"]
            self.assertEqual(result["num_ctx"], limits[0])
            self.assertEqual(result["num_predict"], limits[1])

    def test_preservation(self):
        payload = {"options": {"temperature": 0.3}}
        result = apply_client_policy(payload, "conversation")
        self.assertEqual(result["options"]["temperature"], 0.3)
        self.assertEqual(payload, {"options": {"temperature": 0.3}})

    def test_unknown_workload(self):
        with self.assertRaises(ValueError):
            apply_client_policy({}, "unknown")

    def test_invalid_payload(self):
        with self.assertRaises(TypeError):
            apply_client_policy(None, "conversation")

    def test_integrations(self):
        from pathlib import Path
        targets = {
            "sovereign/intelligence/engine.py": "conversation",
            "sovereign/agent/planner.py": "planning",
            "sovereign/intelligence/documents.py": "documents",
            "sovereign/browser/research.py": "research",
            "sovereign/engineering/engine.py": "engineering",
        }
        for filename, workload in targets.items():
            source = Path(filename).read_text(encoding="utf-8-sig")
            self.assertIn(
                f"apply_client_policy(payload, {workload!r})",
                source
            )
