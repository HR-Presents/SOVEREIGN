
"""Fail-closed authorization lifecycle for authenticated browsing."""

from time import monotonic
from uuid import uuid4
from sovereign.browser.policy import BrowserPolicy


class AuthenticatedScope:

    def __init__(self, url, *, approved, clock=monotonic):
        if approved is not True:
            raise PermissionError("Session not authorized.")

        parsed = BrowserPolicy.validate(url)

        self._host = parsed.hostname
        self._clock = clock
        self._state = "manual"
        self._expires = clock() + 900
        self._grant = None
        self._generation = 0

    @property
    def state(self):
        if self._state != "revoked" and self._clock() >= self._expires:
            self.revoke()
        return self._state

    def validate(self, url):
        parsed = BrowserPolicy.validate(url)

        if parsed.hostname != self._host:
            raise PermissionError("Destination outside session.")

        if self.state == "revoked":
            raise PermissionError("Session revoked.")

        return parsed

    def handover(self, url, *, approved):
        if self.state != "manual" or approved is not True:
            raise PermissionError("Manual handover required.")

        self.validate(url)
        self._generation += 1
        self._state = "authorized"

    def pause(self):
        if self.state != "authorized":
            raise PermissionError("No authorized session.")

        self._grant = None
        self._generation += 1
        self._state = "manual"

    def issue(self, source, destination, *,
              approved, should_stop):

        if (
            self.state != "authorized"
            or approved is not True
            or should_stop()
            or self._grant is not None
        ):
            raise PermissionError("Action not authorized.")

        self.validate(source)
        self.validate(destination)

        if source == destination:
            raise PermissionError("Repeated destination.")

        if "?" in destination or "#" in destination:
            raise PermissionError("Unsupported destination.")

        token = uuid4().hex

        self._grant = (
            token, source, destination,
            self._generation, self._clock() + 30
        )

        return token

    def consume(self, token, source, destination, *,
                should_stop):

        grant, self._grant = self._grant, None

        if (
            self.state != "authorized"
            or should_stop()
            or grant is None
        ):
            return False

        expected = (
            token, source, destination,
            self._generation
        )

        if grant[:4] != expected:
            return False

        if self._clock() >= grant[4]:
            return False

        self.validate(source)
        self.validate(destination)

        return True

    def revoke(self):
        self._grant = None
        self._generation += 1
        self._state = "revoked"

    def status(self):
        return {
            "state": self.state,
            "host": self._host,
            "automation_authorized":
                self.state == "authorized"
        }
