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

        self.assertEqual(result["name"], "qwen3.5:2b")

    def test_compatibility_installed(self):
        self.check_models(
            "compatibility", ["qwen3.5:2b"], "installed"
        )

    def test_multiple_models_installed(self):
        self.check_models(
            "compatibility", ["qwen3.5:4b", "qwen3.5:2b"], "installed"
        )

    def test_unrelated_model_only(self):
        self.check_models(
            "compatibility", ["unrelated-model"], "missing"
        )

    def test_compatibility_missing(self):
        self.check_models(
            "compatibility", ["qwen3.5:4b"], "missing"
        )

    def test_empty_inventory(self):
        self.check_models(
            "compatibility", [], "missing"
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
