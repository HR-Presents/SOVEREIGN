import unittest
from unittest.mock import Mock, patch

from sovereign.agent.scope import (
    resolve_scope,
    authorize_scope,
)
from sovereign.agent.tools import (
    create_registry,
    verify_result,
)
from sovereign.agent.runtime import summarize_result
from sovereign.agent.planner import TaskPlanner


class UnifiedBrowserCapabilityTests(unittest.TestCase):

    def setUp(self):
        self.registry = create_registry()

    def test_browser_capabilities_registered(self):
        names = {
            tool["name"]
            for tool in self.registry.describe()
        }

        self.assertTrue({
            "browser_navigate",
            "browser_observe",
            "browser_close",
        }.issubset(names))

    def test_explicit_navigation_scope(self):
        self.assertEqual(
            resolve_scope("Open https://example.com/"),
            [{
                "tool": "browser_navigate",
                "arguments": {
                    "url": "https://example.com/"
                },
            }]
        )

    def test_observation_scope(self):
        self.assertEqual(
            resolve_scope("Read the page"),
            [{
                "tool": "browser_observe",
                "arguments": {},
            }]
        )

    def test_close_scope(self):
        self.assertEqual(
            resolve_scope("Close the browser"),
            [{
                "tool": "browser_close",
                "arguments": {},
            }]
        )

    def test_unsafe_browser_scope_denied(self):
        for instruction in (
            "Open https://127.0.0.1/",
            "Open https://localhost/",
            "Open http://example.com/",
            "Open https://user:pass@example.com/",
            "Open https://example.com:8080/",
            "Do not open https://example.com/",
            "Open https://example.com/ then delete files",
        ):
            with self.subTest(instruction=instruction):
                self.assertIsNone(resolve_scope(instruction))

    def test_model_cannot_change_destination(self):
        plan = {
            "steps": [{
                "tool": "browser_navigate",
                "arguments": {
                    "url": "https://www.python.org/"
                },
            }],
            "reason": "Alternative destination",
        }

        self.assertFalse(authorize_scope(
            "Open https://example.com/",
            plan
        ))

    def test_model_cannot_add_browser_operation(self):
        plan = {
            "steps": [
                {
                    "tool": "browser_navigate",
                    "arguments": {
                        "url": "https://example.com/"
                    },
                },
                {
                    "tool": "browser_close",
                    "arguments": {},
                },
            ],
            "reason": "Additional action",
        }

        self.assertFalse(authorize_scope(
            "Open https://example.com/",
            plan
        ))

    def test_browser_approval_required(self):
        with self.assertRaises(PermissionError):
            self.registry.execute(
                "browser_navigate",
                {"url": "https://example.com/"}
            )

    def test_browser_denied_approval(self):
        with patch(
            "sovereign.browser.service.BrowserService"
        ) as service:
            with self.assertRaises(PermissionError):
                self.registry.execute(
                    "browser_navigate",
                    {"url": "https://example.com/"},
                    approve=lambda *args: False
                )

            service.assert_not_called()

    def test_lazy_browser_service(self):
        with patch(
            "sovereign.browser.service.BrowserService"
        ) as service:
            create_registry()
            service.assert_not_called()

    def test_shared_browser_service(self):
        with patch(
            "sovereign.browser.service.BrowserService"
        ) as service:

            approve = lambda *args: True

            self.registry.execute(
                "browser_navigate",
                {"url": "https://example.com/"},
                approve=approve
            )

            self.registry.execute(
                "browser_observe", {},
                approve=approve
            )

            self.registry.execute(
                "browser_close", {},
                approve=approve
            )

            service.assert_called_once()

            self.assertEqual(
                service.return_value.execute.call_count,
                3
            )

    def test_verified_navigation(self):
        evidence = {
            "url": "https://example.com/",
            "title": "Example Domain",
            "text": "Example content",
            "content_available": True,
            "navigation_verified": True,
            "http_status": 200,
        }

        self.assertTrue(
            verify_result("browser_navigate", evidence)
        )

        evidence["navigation_verified"] = False

        self.assertFalse(
            verify_result("browser_navigate", evidence)
        )

    def test_invalid_browser_evidence(self):
        self.assertFalse(
            verify_result("browser_observe", {})
        )

        self.assertFalse(
            verify_result("browser_close", {"closed": False})
        )

    def test_explicit_browser_plan(self):
        planner = TaskPlanner(self.registry)
        planner.opener = Mock()

        plan = planner.plan("Open https://example.com/")

        self.assertEqual(
            plan["steps"],
            resolve_scope("Open https://example.com/")
        )

        planner.opener.open.assert_not_called()

    def test_browser_summary(self):
        result = {
            "status": "completed",
            "results": [{
                "tool": "browser_navigate",
                "status": "completed",
                "evidence": {
                    "title": "Example Domain",
                    "url": "https://example.com/",
                },
            }],
        }

        self.assertIn(
            "Example Domain",
            summarize_result(result)
        )


if __name__ == "__main__":
    unittest.main()
