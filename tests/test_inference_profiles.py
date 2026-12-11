import unittest
from unittest.mock import patch

from sovereign.intelligence.client_policy import (
    PROFILE_ENV,
    LIMITS,
    ACCELERATED_LIMITS,
    get_inference_profile,
    apply_client_policy,
)


class InferenceProfileTests(unittest.TestCase):

    def test_default_compatibility(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(
                get_inference_profile(),
                "compatibility",
            )

    def test_compatibility_policy(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "compatibility",
        }):
            for workload, limits in LIMITS.items():
                result = apply_client_policy({}, workload)

                self.assertEqual(
                    result["model"], "qwen3.5:2b"
                )
                self.assertEqual(
                    result["options"]["num_gpu"], 0
                )
                self.assertEqual(
                    result["options"]["num_thread"], 6
                )
                self.assertEqual(
                    result["options"]["num_ctx"], limits[0]
                )
                self.assertEqual(
                    result["options"]["num_predict"], limits[1]
                )
                self.assertEqual(
                    result["keep_alive"], "30m"
                )

    def test_accelerated_policy(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "accelerated",
        }):
            for workload, limits in ACCELERATED_LIMITS.items():
                result = apply_client_policy({}, workload)

                self.assertEqual(
                    result["model"], "qwen3.5:4b"
                )
                self.assertNotIn(
                    "num_gpu", result["options"]
                )
                self.assertNotIn(
                    "num_thread", result["options"]
                )
                self.assertEqual(
                    result["options"]["num_ctx"], limits[0]
                )
                self.assertEqual(
                    result["options"]["num_predict"], limits[1]
                )
                self.assertEqual(
                    result["keep_alive"], "5m"
                )

    def test_accelerated_removes_cpu_restrictions(self):
        payload = {
            "options": {
                "num_gpu": 0,
                "num_thread": 6,
                "temperature": 0.3,
            }
        }

        with patch.dict("os.environ", {
            PROFILE_ENV: "accelerated",
        }):
            result = apply_client_policy(
                payload, "conversation"
            )

        self.assertNotIn("num_gpu", result["options"])
        self.assertNotIn("num_thread", result["options"])
        self.assertEqual(
            result["options"]["temperature"], 0.3
        )
        self.assertEqual(payload["options"]["num_gpu"], 0)

    def test_invalid_profile(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "invalid",
        }):
            with self.assertRaises(ValueError):
                get_inference_profile()

    def test_profile_normalization(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: " ACCELERATED ",
        }):
            self.assertEqual(
                get_inference_profile(),
                "accelerated",
            )

    def test_invalid_options(self):
        with self.assertRaises(TypeError):
            apply_client_policy(
                {"options": None},
                "conversation",
            )


if __name__ == "__main__":
    unittest.main()
