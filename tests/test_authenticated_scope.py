
import unittest

from sovereign.browser.authenticated_scope import AuthenticatedScope


class AuthenticatedScopeTests(unittest.TestCase):

    def setUp(self):
        self.url = "https://example.com/"
        self.destination = self.url + "dashboard/"
        self.now = 100.0

    def scope(self, handover=True):
        scope = AuthenticatedScope(
            self.url,
            approved=True,
            clock=lambda: self.now
        )

        if handover:
            scope.handover(self.url, approved=True)

        return scope

    def issue(self, scope):
        return scope.issue(
            self.url, self.destination,
            approved=True,
            should_stop=lambda: False
        )

    def consume(self, scope, token, destination=None):
        return scope.consume(
            token, self.url,
            destination or self.destination,
            should_stop=lambda: False
        )

    def test_initial_manual_state(self):
        self.assertEqual(
            self.scope(False).state, "manual"
        )

    def test_session_denial(self):
        with self.assertRaises(PermissionError):
            AuthenticatedScope(self.url, approved=False)

    def test_manual_mode_blocks_automation(self):
        with self.assertRaises(PermissionError):
            self.issue(self.scope(False))

    def test_handover_requires_approval(self):
        scope = self.scope(False)
        with self.assertRaises(PermissionError):
            scope.handover(self.url, approved=False)

    def test_authorized_state(self):
        self.assertEqual(
            self.scope().state, "authorized"
        )

    def test_cross_host_denied(self):
        with self.assertRaises(PermissionError):
            self.scope().validate("https://python.org/")

    def test_action_grant(self):
        scope = self.scope()
        self.assertTrue(
            self.consume(scope, self.issue(scope))
        )

    def test_replay_denied(self):
        scope = self.scope()
        token = self.issue(scope)
        self.assertTrue(self.consume(scope, token))
        self.assertFalse(self.consume(scope, token))

    def test_wrong_destination(self):
        scope = self.scope()
        token = self.issue(scope)
        self.assertFalse(
            self.consume(scope, token, self.url + "other/")
        )

    def test_wrong_token(self):
        scope = self.scope()
        self.issue(scope)
        self.assertFalse(self.consume(scope, "invalid"))

    def test_grant_expiration(self):
        scope = self.scope()
        token = self.issue(scope)
        self.now += 31
        self.assertFalse(self.consume(scope, token))

    def test_session_expiration(self):
        scope = self.scope()
        self.now += 901
        self.assertEqual(scope.state, "revoked")

    def test_pause_invalidates_grant(self):
        scope = self.scope()
        token = self.issue(scope)
        scope.pause()
        self.assertFalse(self.consume(scope, token))
        self.assertEqual(scope.state, "manual")

    def test_revoke_invalidates_grant(self):
        scope = self.scope()
        token = self.issue(scope)
        scope.revoke()
        self.assertFalse(self.consume(scope, token))

    def test_revoked_session_cannot_resume(self):
        scope = self.scope()
        scope.revoke()
        with self.assertRaises(PermissionError):
            scope.handover(self.url, approved=True)

    def test_cancelled_action(self):
        scope = self.scope()
        token = self.issue(scope)
        self.assertFalse(scope.consume(
            token, self.url, self.destination,
            should_stop=lambda: True
        ))

    def test_no_parallel_grants(self):
        scope = self.scope()
        self.issue(scope)
        with self.assertRaises(PermissionError):
            self.issue(scope)

    def test_status_contains_no_grant(self):
        scope = self.scope()
        token = self.issue(scope)
        self.assertNotIn(token, str(scope.status()))


if __name__ == "__main__":
    unittest.main()
