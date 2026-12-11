import unittest
from unittest.mock import patch

from sovereign.intelligence.client_policy import (
    PROFILE_ENV,
    LIMITS,
    get_inference_profile,
    apply_client_policy,
)


class InferenceProfileTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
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

    def test_accelerated_profile_rejected(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "accelerated",
        }):
            for workload in LIMITS:
                with self.assertRaises(ValueError):
                    apply_client_policy({}, workload)

    def test_cpu_enforcement(self):
        payload = {
            "model": "qwen3.5:4b",
            "options": {
                "num_gpu": 99,
                "num_thread": 24,
                "temperature": 0.3,
            },
        }

        with patch.dict("os.environ", {
            PROFILE_ENV: "compatibility",
        }):
            for workload in LIMITS:
                result = apply_client_policy(payload, workload)
                self.assertEqual(result["model"], "qwen3.5:2b")
                self.assertEqual(result["options"]["num_gpu"], 0)
                self.assertEqual(result["options"]["num_thread"], 6)
                self.assertEqual(result["options"]["temperature"], 0.3)

        self.assertEqual(payload["options"]["num_gpu"], 99)
        self.assertEqual(payload["model"], "qwen3.5:4b")

    def test_invalid_profile(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "invalid",
        }):
            with self.assertRaises(ValueError):
                get_inference_profile()

    def test_profile_normalization(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: " COMPATIBILITY ",
        }):
            self.assertEqual(
                get_inference_profile(),
                "compatibility",
            )

    def test_invalid_options(self):
        with self.assertRaises(TypeError):
            apply_client_policy(
                {"options": None},
                "conversation",
            )


if __name__ == "__main__":
    unittest.main()
