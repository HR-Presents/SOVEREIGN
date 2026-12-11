import json
import unittest

from copy import deepcopy
from unittest.mock import MagicMock

from sovereign.browser.planner import BrowserActionPlanner
from sovereign.intelligence.client_policy import apply_client_policy


class BrowserPlannerTests(unittest.TestCase):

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


    def setUp(self):

        self.planner = BrowserActionPlanner()

        self.snapshot = {
            "snapshot_id": "snapshot-1",
            "observation_only": True,
            "url": "https://www.python.org/",
            "title": "Welcome to Python.org",
            "elements": [
                self.element("E001", "About", "/about/"),
                self.element("E002", "Downloads", "/downloads/"),
            ],
        }

    @staticmethod
    def element(reference, label, path):
        return {
            "id": reference,
            "label": label,
            "tag": "a",
            "href": "https://www.python.org" + path,
            "navigation_candidate": True,
            "disabled": False,
            "sensitive": False,
        }

    def mock_model(self, decision, **overrides):

        result = {
            "done": True,
            "done_reason": "stop",
            "message": {
                "content": json.dumps(decision)
            },
        }

        result.update(overrides)

        self.planner.opener = MagicMock()

        response = (
            self.planner.opener.open.return_value
            .__enter__.return_value
        )

        response.read.return_value = json.dumps(
            result
        ).encode("utf-8")

    def test_candidates(self):
        result = self.planner.candidates(self.snapshot)
        self.assertEqual(set(result), {"E001", "E002"})

    def test_cross_host_denied(self):
        self.snapshot["elements"][0]["href"] = (
            "https://example.com/"
        )
        result = self.planner.candidates(self.snapshot)
        self.assertNotIn("E001", result)

    def test_query_denied(self):
        self.snapshot["elements"][0]["href"] += "?action=1"
        self.assertNotIn(
            "E001", self.planner.candidates(self.snapshot)
        )

    def test_fragment_denied(self):
        self.snapshot["elements"][0]["href"] += "#section"
        self.assertNotIn(
            "E001", self.planner.candidates(self.snapshot)
        )

    def test_same_page_denied(self):
        self.snapshot["elements"][0]["href"] = self.snapshot["url"]
        self.assertNotIn(
            "E001", self.planner.candidates(self.snapshot)
        )

    def test_sensitive_denied(self):
        self.snapshot["elements"][0]["sensitive"] = True
        self.assertNotIn(
            "E001", self.planner.candidates(self.snapshot)
        )

    def test_disabled_denied(self):
        self.snapshot["elements"][0]["disabled"] = True
        self.assertNotIn(
            "E001", self.planner.candidates(self.snapshot)
        )

    def test_button_denied(self):
        self.snapshot["elements"][0]["tag"] = "button"
        self.assertNotIn(
            "E001", self.planner.candidates(self.snapshot)
        )

    def test_visited_denied(self):
        result = self.planner.candidates(
            self.snapshot,
            ["https://www.python.org/about/"],
        )
        self.assertNotIn("E001", result)

    def test_duplicate_reference_denied(self):
        self.snapshot["elements"].append(
            deepcopy(self.snapshot["elements"][0])
        )
        with self.assertRaises(ValueError):
            self.planner.candidates(self.snapshot)

    def test_invalid_snapshot_denied(self):
        self.snapshot["observation_only"] = False
        with self.assertRaises(ValueError):
            self.planner.candidates(self.snapshot)

    def test_follow_proposal(self):
        self.mock_model({
            "action": "follow", "element_id": "E002"
        })

        result = self.planner.plan(
            "Find downloads", self.snapshot
        )

        self.assertEqual(result["element_id"], "E002")
        self.assertTrue(result["proposal_only"])
        self.assertEqual(result["snapshot_id"], "snapshot-1")
        self.assertNotIn("navigation_verified", result)

    def test_fabricated_reference_denied(self):
        self.mock_model({
            "action": "follow", "element_id": "E999"
        })

        with self.assertRaises(PermissionError):
            self.planner.plan("Find downloads", self.snapshot)

    def test_extra_fields_denied(self):
        self.mock_model({
            "action": "follow",
            "element_id": "E001",
            "url": "https://example.com/",
        })

        with self.assertRaises(ValueError):
            self.planner.plan("Find information", self.snapshot)

    def test_unsupported_action_denied(self):
        self.mock_model({
            "action": "type", "element_id": "E001"
        })

        with self.assertRaises(PermissionError):
            self.planner.plan("Type text", self.snapshot)

    def test_finish_is_only_proposal(self):
        self.mock_model({
            "action": "finish", "element_id": ""
        })

        result = self.planner.plan(
            "Find Python homepage", self.snapshot
        )

        self.assertEqual(result["action"], "finish")
        self.assertTrue(result["proposal_only"])
        self.assertNotIn("completed", result)

    def test_invalid_terminal_reference(self):
        self.mock_model({
            "action": "finish", "element_id": "E001"
        })

        with self.assertRaises(ValueError):
            self.planner.plan("Find Python", self.snapshot)

    def test_truncated_model_denied(self):
        self.mock_model({
            "action": "follow", "element_id": "E001"
        }, done_reason="length")

        with self.assertRaises(RuntimeError):
            self.planner.plan("Find About", self.snapshot)

    def test_incomplete_model_denied(self):
        self.mock_model({
            "action": "follow", "element_id": "E001"
        }, done=False)

        with self.assertRaises(RuntimeError):
            self.planner.plan("Find About", self.snapshot)

    def test_no_candidates_skips_model(self):
        self.snapshot["elements"] = []
        self.planner.opener = MagicMock()

        result = self.planner.plan(
            "Find About", self.snapshot
        )

        self.assertEqual(result["action"], "stop")
        self.assertFalse(result["model_used"])
        self.planner.opener.open.assert_not_called()

    def test_empty_objective_denied(self):
        with self.assertRaises(ValueError):
            self.planner.plan("", self.snapshot)

    def test_snapshot_not_modified(self):
        original = deepcopy(self.snapshot)

        self.mock_model({
            "action": "follow", "element_id": "E001"
        })

        self.planner.plan("Find About", self.snapshot)
        self.assertEqual(self.snapshot, original)

    def test_cpu_policy(self):
        result = apply_client_policy(
            {}, "browser_planning"
        )

        self.assertEqual(result["model"], "qwen3.5:2b")
        self.assertEqual(result["options"]["num_gpu"], 0)
        self.assertEqual(result["options"]["num_thread"], 6)
        self.assertEqual(result["options"]["num_ctx"], 4096)
        self.assertEqual(result["options"]["num_predict"], 128)

    def test_schema_only_observed_ids(self):
        candidates = self.planner.candidates(self.snapshot)
        schema = self.planner.schema(candidates)

        self.assertEqual(
            schema["properties"]["element_id"]["enum"],
            ["", "E001", "E002"],
        )


if __name__ == "__main__":
    unittest.main()
