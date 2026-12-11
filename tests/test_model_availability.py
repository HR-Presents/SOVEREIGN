import json
import unittest
from unittest.mock import MagicMock, patch

from sovereign.session import RuntimeSession
from sovereign.intelligence.client_policy import PROFILE_ENV


class ModelAvailabilityTests(unittest.TestCase):

    def setUp(self):
        self.session = RuntimeSession()
        self.addCleanup(self.session.close)

    def check_models(self, profile, names, expected):
        response = MagicMock()
        response.status = 200
        response.read.return_value = json.dumps({
            "models": [{"name": name} for name in names]
        }).encode()

        with patch.dict("os.environ", {
            PROFILE_ENV: profile,
        }):
            with patch(
                "sovereign.session.http.client.HTTPConnection"
            ) as connection:
                connection.return_value.getresponse.return_value = response
                result = self.session.models()["ollama"]

        self.assertEqual(result["status"], expected)

        expected_model = (
            "qwen3.5:4b"
            if profile == "accelerated"
            else "qwen3.5:2b"
        )

        self.assertEqual(result["name"], expected_model)

    def test_compatibility_installed(self):
        self.check_models(
            "compatibility", ["qwen3.5:2b"], "installed"
        )

    def test_accelerated_installed(self):
        self.check_models(
            "accelerated", ["qwen3.5:4b"], "installed"
        )

    def test_accelerated_missing(self):
        self.check_models(
            "accelerated", ["qwen3.5:2b"], "missing"
        )

    def test_compatibility_missing(self):
        self.check_models(
            "compatibility", ["qwen3.5:4b"], "missing"
        )

    def test_empty_inventory(self):
        self.check_models(
            "accelerated", [], "missing"
        )

    def test_service_unavailable(self):
        with patch(
            "sovereign.session.http.client.HTTPConnection",
            side_effect=OSError("Unavailable"),
        ):
            result = self.session.models()["ollama"]

        self.assertEqual(result["status"], "unavailable")

    def test_malformed_response(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"invalid JSON"

        with patch(
            "sovereign.session.http.client.HTTPConnection"
        ) as connection:
            connection.return_value.getresponse.return_value = response
            result = self.session.models()["ollama"]

        self.assertEqual(result["status"], "unavailable")

    def test_oversized_response(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"x" * 262145

        with patch(
            "sovereign.session.http.client.HTTPConnection"
        ) as connection:
            connection.return_value.getresponse.return_value = response
            result = self.session.models()["ollama"]

        self.assertEqual(result["status"], "unavailable")

    def test_http_failure(self):
        response = MagicMock()
        response.status = 503

        with patch(
            "sovereign.session.http.client.HTTPConnection"
        ) as connection:
            connection.return_value.getresponse.return_value = response
            result = self.session.models()["ollama"]

        self.assertEqual(result["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
