import unittest

from types import SimpleNamespace
from unittest.mock import patch

from sovereign.intelligence.client_policy import (
    LIMITS,
    get_cpu_threads,
    get_context_limit,
    apply_client_policy,
    apply_specialized_policy,
)

MODULE = "sovereign.intelligence.client_policy"


class ResourceAllocationTests(unittest.TestCase):

    def test_cpu_hardware_matrix(self):
        cases = [
            (1, 1, 1),
            (2, 4, 1),
            (4, 8, 3),
            (6, 12, 4),
            (8, 16, 6),
            (12, 24, 9),
            (16, 32, 12),
            (32, 64, 12),
            (None, 8, 3),
            (None, None, 1),
            (8, 4, 3),
        ]

        for physical, logical, expected in cases:
            with self.subTest(
                physical=physical, logical=logical
            ), patch(
                MODULE + ".psutil.cpu_count",
                return_value=physical,
            ), patch(
                MODULE + ".cpu_count",
                return_value=logical,
            ):
                self.assertEqual(get_cpu_threads(), expected)

                for workload in LIMITS:
                    result = apply_client_policy({}, workload)
                    self.assertEqual(
                        result["options"]["num_thread"], expected
                    )
                    self.assertEqual(
                        result["options"]["num_gpu"], 0
                    )

                result = apply_specialized_policy({})
                self.assertEqual(
                    result["options"]["num_thread"], expected
                )
                self.assertEqual(result["options"]["num_gpu"], 0)

    def test_memory_hardware_matrix(self):
        gib = 1024 ** 3

        cases = [
            (4, 2, 2048),
            (8, 2, 2048),
            (8, 4, 4096),
            (12, 8, 4096),
            (16, 4, 4096),
            (16, 8, 8192),
            (32, 2, 2048),
            (32, 4, 4096),
            (32, 16, 8192),
            (64, 32, 8192),
            (7, 3, 4096),
            (15, 6, 8192),
        ]

        for total, available, expected in cases:
            memory = SimpleNamespace(
                total=total * gib,
                available=available * gib,
            )

            with self.subTest(
                total=total, available=available
            ), patch(
                MODULE + ".psutil.virtual_memory",
                return_value=memory,
            ):
                self.assertEqual(get_context_limit(), expected)

                for workload, limits in LIMITS.items():
                    effective = min(limits[0], expected)

                    if limits[1] > effective // 2:
                        with self.assertRaisesRegex(
                            RuntimeError,
                            "Insufficient inference context",
                        ):
                            apply_client_policy({}, workload)
                        continue

                    result = apply_client_policy({}, workload)
                    self.assertEqual(
                        result["options"]["num_ctx"],
                        effective,
                    )
                    self.assertEqual(
                        result["options"]["num_predict"],
                        limits[1],
                    )

                result = apply_specialized_policy({
                    "options": {"num_ctx": 8192}
                })

                self.assertEqual(
                    result["options"]["num_ctx"], expected
                )

    def test_specialized_token_budget(self):
        with patch(
            MODULE + ".get_context_limit",
            return_value=2048,
        ):
            for tokens in (128, 1024):
                with self.subTest(tokens=tokens):
                    result = apply_specialized_policy({
                        "options": {
                            "num_ctx": 8192,
                            "num_predict": tokens,
                        }
                    })

                    self.assertEqual(
                        result["options"]["num_ctx"], 2048
                    )
                    self.assertEqual(
                        result["options"]["num_predict"], tokens
                    )

            for tokens in (1025, 3072):
                with self.subTest(tokens=tokens):
                    with self.assertRaisesRegex(
                        RuntimeError,
                        "Insufficient inference context",
                    ):
                        apply_specialized_policy({
                            "options": {
                                "num_ctx": 8192,
                                "num_predict": tokens,
                            }
                        })

    def test_invalid_generation_budget(self):
        for tokens in (True, False, None, 0, -1, 1.5, "128"):
            with self.subTest(tokens=tokens):
                with self.assertRaises(ValueError):
                    apply_specialized_policy({
                        "options": {
                            "num_ctx": 2048,
                            "num_predict": tokens,
                        }
                    })

    def test_specialized_context_validation(self):
        for value in (True, False, None, 0, -1, 2.5, "4096"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    apply_specialized_policy({
                        "options": {"num_ctx": value}
                    })

    def test_specialized_payload_unchanged(self):
        payload = {
            "model": "unapproved-model",
            "options": {
                "num_gpu": 99,
                "num_thread": 24,
                "num_ctx": 8192,
                "num_predict": 128,
            },
        }

        with patch(
            MODULE + ".get_context_limit",
            return_value=2048,
        ), patch(
            MODULE + ".get_cpu_threads",
            return_value=3,
        ):
            result = apply_specialized_policy(payload)

        self.assertEqual(result["model"], "qwen3.5:2b")
        self.assertEqual(result["options"]["num_gpu"], 0)
        self.assertEqual(result["options"]["num_thread"], 3)
        self.assertEqual(result["options"]["num_ctx"], 2048)
        self.assertEqual(result["options"]["num_predict"], 128)

        self.assertEqual(payload["model"], "unapproved-model")
        self.assertEqual(payload["options"]["num_gpu"], 99)
        self.assertEqual(payload["options"]["num_thread"], 24)
        self.assertEqual(payload["options"]["num_ctx"], 8192)


if __name__ == "__main__":
    unittest.main()
