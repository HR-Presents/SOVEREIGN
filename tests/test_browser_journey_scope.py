
import unittest

from sovereign.browser.journey_scope import (
    JourneyGrant,
    validate_destinations,
    select_destination
)
from sovereign.browser.runtime_bridge import route_browser


class JourneyScopeTests(unittest.TestCase):

    def setUp(self):
        self.source = "https://www.python.org/"
        self.about = self.source + "about/"
        self.downloads = self.source + "downloads/"
        self.now = 100.0
        self.cancelled = False

    def grant(self, approved=True):
        return JourneyGrant(
            self.source,
            (self.about, self.downloads),
            approved=approved,
            should_stop=lambda: self.cancelled,
            clock=lambda: self.now
        )

    def test_route(self):
        self.assertEqual(
            route_browser("Browser: scoped " + self.about),
            ("scoped", self.about)
        )

    def test_ordered_execution(self):
        grant = self.grant()

        self.assertTrue(grant.authorize(self.source, self.about))
        self.assertTrue(grant.verify(self.about))
        self.assertTrue(grant.authorize(self.about, self.downloads))
        self.assertTrue(grant.verify(self.downloads))
        self.assertTrue(grant.complete())

    def test_denied_grant(self):
        with self.assertRaises(PermissionError):
            self.grant(False)

    def test_out_of_order(self):
        grant = self.grant()
        self.assertFalse(
            grant.authorize(self.source, self.downloads)
        )

    def test_unapproved_destination(self):
        grant = self.grant()
        self.assertFalse(
            grant.authorize(self.source, self.source + "jobs/")
        )

    def test_wrong_source(self):
        grant = self.grant()
        self.assertFalse(
            grant.authorize(self.downloads, self.about)
        )

    def test_pending_replay(self):
        grant = self.grant()
        self.assertTrue(grant.authorize(self.source, self.about))
        self.assertFalse(grant.authorize(self.source, self.about))

    def test_expiration(self):
        grant = self.grant()
        self.now += 121
        self.assertFalse(grant.authorize(self.source, self.about))

    def test_cancellation(self):
        grant = self.grant()
        self.cancelled = True
        self.assertFalse(grant.authorize(self.source, self.about))

    def test_revocation(self):
        grant = self.grant()
        grant.revoke()
        self.assertFalse(grant.authorize(self.source, self.about))

    def test_failed_verification(self):
        grant = self.grant()
        grant.authorize(self.source, self.about)
        self.assertFalse(grant.verify(self.downloads))
        self.assertFalse(grant.active())

    def test_cross_host(self):
        with self.assertRaises(PermissionError):
            validate_destinations(
                self.source, "https://example.com/"
            )

    def test_query_denied(self):
        with self.assertRaises(PermissionError):
            validate_destinations(
                self.source, self.about + "?action=delete"
            )

    def test_fragment_denied(self):
        with self.assertRaises(PermissionError):
            validate_destinations(
                self.source, self.about + "#section"
            )

    def test_repeated_destination(self):
        with self.assertRaises(PermissionError):
            validate_destinations(
                self.source,
                self.about + " then " + self.about
            )

    def test_destination_limit(self):
        with self.assertRaises(ValueError):
            validate_destinations(
                self.source,
                " then ".join(
                    self.source + str(i) + "/" for i in range(5)
                )
            )

    def test_observed_destination(self):
        element = {
            "id": "E001",
            "tag": "a",
            "href": self.about,
            "label": "About",
            "navigation_candidate": True,
            "sensitive": False,
            "disabled": False
        }

        snapshot = {
            "url": self.source,
            "elements": [element]
        }

        self.assertEqual(
            select_destination(snapshot, self.about),
            element
        )

    def test_missing_destination(self):
        with self.assertRaises(PermissionError):
            select_destination(
                {"url": self.source, "elements": []},
                self.about
            )

    def test_sensitive_destination(self):
        snapshot = {
            "url": self.source,
            "elements": [{
                "tag": "a",
                "href": self.about,
                "navigation_candidate": True,
                "sensitive": True,
                "disabled": False
            }]
        }

        with self.assertRaises(PermissionError):
            select_destination(snapshot, self.about)


if __name__ == "__main__":
    unittest.main()
