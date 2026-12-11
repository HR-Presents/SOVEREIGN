import unittest
from unittest.mock import patch

from sovereign.intelligence.client_policy import (
    PROFILE_ENV,
    apply_specialized_policy,
)


class SpecializedInferenceTests(unittest.TestCase):

    def setUp(self):
        self.payload = {
            "model": "qwen3.5:2b",
            "keep_alive": "2m",
            "think": False,
            "format": {"type": "object"},
            "options": {
                "num_gpu": 0,
                "num_thread": 6,
                "num_ctx": 4096,
                "num_predict": 64,
                "temperature": 0,
            },
        }

    def test_compatibility_preserved(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "compatibility",
        }):
            result = apply_specialized_policy(self.payload)

        self.assertEqual(result, self.payload)
        self.assertIsNot(result, self.payload)

    def test_compatibility_preserves_4b(self):
        self.payload["model"] = "qwen3.5:4b"

        with patch.dict("os.environ", {
            PROFILE_ENV: "compatibility",
        }):
            result = apply_specialized_policy(self.payload)

        self.assertEqual(result["model"], "qwen3.5:4b")

    def test_accelerated_model(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "accelerated",
        }):
            result = apply_specialized_policy(self.payload)

        self.assertEqual(result["model"], "qwen3.5:4b")
        self.assertEqual(result["keep_alive"], "5m")
        self.assertNotIn("num_gpu", result["options"])
        self.assertNotIn("num_thread", result["options"])

    def test_specialized_limits_preserved(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "accelerated",
        }):
            result = apply_specialized_policy(self.payload)

        self.assertEqual(result["options"]["num_ctx"], 4096)
        self.assertEqual(result["options"]["num_predict"], 64)
        self.assertEqual(result["options"]["temperature"], 0)
        self.assertEqual(result["format"], {"type": "object"})
        self.assertFalse(result["think"])

    def test_original_payload_unchanged(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "accelerated",
        }):
            apply_specialized_policy(self.payload)

        self.assertEqual(self.payload["model"], "qwen3.5:2b")
        self.assertEqual(self.payload["options"]["num_gpu"], 0)

    def test_invalid_payload(self):
        with self.assertRaises(TypeError):
            apply_specialized_policy(None)

    def test_invalid_options(self):
        with self.assertRaises(TypeError):
            apply_specialized_policy({"options": None})

    def test_invalid_profile(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "invalid",
        }):
            with self.assertRaises(ValueError):
                apply_specialized_policy(self.payload)


if __name__ == "__main__":
    unittest.main()
