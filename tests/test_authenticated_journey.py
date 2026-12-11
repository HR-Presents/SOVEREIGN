
import unittest
from unittest.mock import Mock

from sovereign.browser.authenticated_engine import AuthenticatedEngine
from sovereign.browser.authenticated_journey import AuthenticatedJourney


class AuthenticatedJourneyTests(unittest.TestCase):

    def setUp(self):
        self.root = "https://example.com/"
        self.first = self.root + "dashboard/"
        self.second = self.root + "course/"

        self.engine = AuthenticatedEngine(
            self.root, approved=True, transport=Mock()
        )

        self.engine.page = Mock()
        self.engine.page.url = self.root
        self.engine.page.is_closed.return_value = False
        self.engine.verified_url = self.root
        self.engine.delivered = True
        self.engine.handover(approved=True)

        self.journey = AuthenticatedJourney(self.engine)
        self.journey.observed_link = Mock(return_value=True)

        def navigate(url, **kwargs):
            self.engine.page.url = url
            self.engine.verified_url = url
            return {"navigation_verified": True}

        self.engine.navigate = Mock(side_effect=navigate)
        self.authorize = Mock(return_value=True)

    def run_journey(self, destinations=None, **kwargs):
        return self.journey.run(
            destinations if destinations is not None
            else [self.first, self.second],
            authorize=self.authorize,
            **kwargs
        )

    def test_completed_journey(self):
        result = self.run_journey()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["steps"]), 2)

    def test_single_authorization(self):
        self.run_journey()
        self.authorize.assert_called_once_with(
            self.root, (self.first, self.second)
        )

    def test_ordered_execution(self):
        self.run_journey()
        urls = [
            call.args[0]
            for call in self.engine.navigate.call_args_list
        ]
        self.assertEqual(urls, [self.first, self.second])

    def test_denial(self):
        self.authorize.return_value = False
        self.assertEqual(
            self.run_journey()["status"], "denied"
        )
        self.engine.navigate.assert_not_called()

    def test_cancelled(self):
        result = self.run_journey(should_stop=lambda: True)
        self.assertEqual(result["status"], "cancelled")
        self.engine.navigate.assert_not_called()

    def test_cross_host(self):
        with self.assertRaises(PermissionError):
            self.run_journey(["https://python.org/"])

    def test_query_rejected(self):
        with self.assertRaises(PermissionError):
            self.run_journey([self.first + "?action=change"])

    def test_fragment_rejected(self):
        with self.assertRaises(PermissionError):
            self.run_journey([self.first + "#section"])

    def test_repeated_destination(self):
        with self.assertRaises(PermissionError):
            self.run_journey([self.first, self.first])

    def test_return_to_source_rejected(self):
        with self.assertRaises(PermissionError):
            self.run_journey([self.first, self.root])

    def test_empty_journey(self):
        with self.assertRaises(ValueError):
            self.run_journey([])

    def test_step_limit(self):
        with self.assertRaises(ValueError):
            self.run_journey([
                self.root + str(i) for i in range(5)
            ])

    def test_unobserved_link(self):
        self.journey.observed_link.return_value = False
        self.assertEqual(
            self.run_journey()["status"], "link_not_observed"
        )
        self.engine.navigate.assert_not_called()

    def test_unverified_navigation_stops(self):
        self.engine.navigate.side_effect = None
        self.engine.navigate.return_value = {
            "navigation_verified": False
        }
        self.assertEqual(
            self.run_journey()["status"], "incomplete"
        )
        self.engine.navigate.assert_called_once()

    def test_manual_mode_rejected(self):
        self.engine.pause()
        with self.assertRaises(PermissionError):
            self.run_journey()

    def test_revocation_during_authorization(self):
        def revoke(*args):
            self.engine.scope.revoke()
            return True

        self.authorize.side_effect = revoke
        self.assertEqual(
            self.run_journey()["status"], "incomplete"
        )
        self.engine.navigate.assert_not_called()

    def test_stale_page_rejected(self):
        self.engine.verified_url = None
        with self.assertRaises(PermissionError):
            self.run_journey()

    def test_running_state_cleared(self):
        self.run_journey()
        self.assertFalse(self.journey.running)

    def test_parallel_journey_denied(self):
        self.journey.running = True
        with self.assertRaises(PermissionError):
            self.run_journey()

    def test_fresh_authorization_required(self):
        self.run_journey()
        self.authorize.reset_mock()
        self.authorize.return_value = False

        result = self.run_journey([
            self.root + "lesson/"
        ])

        self.assertEqual(result["status"], "denied")
        self.authorize.assert_called_once()


if __name__ == "__main__":
    unittest.main()
