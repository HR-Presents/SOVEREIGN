import unittest
from unittest.mock import patch

from sovereign.intelligence.client_policy import (
    PROFILE_ENV,
    get_primary_model,
    apply_client_policy,
)


class RuntimeModelReportingTests(unittest.TestCase):

    def test_compatibility_model(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "compatibility",
        }):
            self.assertEqual(
                get_primary_model(),
                "qwen3.5:2b",
            )

    def test_accelerated_model(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "accelerated",
        }):
            self.assertEqual(
                get_primary_model(),
                "qwen3.5:4b",
            )

    def test_reporting_matches_policy(self):
        for profile in ("compatibility", "accelerated"):
            with patch.dict("os.environ", {
                PROFILE_ENV: profile,
            }):
                self.assertEqual(
                    get_primary_model(),
                    apply_client_policy(
                        {}, "conversation"
                    )["model"],
                )

    def test_invalid_profile(self):
        with patch.dict("os.environ", {
            PROFILE_ENV: "invalid",
        }):
            with self.assertRaises(ValueError):
                get_primary_model()


if __name__ == "__main__":
    unittest.main()
