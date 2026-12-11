
"""Temporary ordered destination grants for public browsing."""

from time import monotonic
from sovereign.browser.navigation import NavigationScope


def validate_destinations(source, payload):
    destinations = tuple(
        item.strip() for item in payload.split(" then ")
    )

    if not 1 <= len(destinations) <= 4:
        raise ValueError("Invalid journey length.")

    visited = {source}
    previous = source

    for destination in destinations:
        if not destination or destination in visited:
            raise PermissionError("Invalid repeated destination.")

        NavigationScope.issue(previous, destination)

        visited.add(destination)
        previous = destination

    return destinations


class JourneyGrant:
    def __init__(self, source, destinations, *,
                 approved, should_stop, clock=monotonic):

        if approved is not True or should_stop():
            raise PermissionError("Journey not authorized.")

        self.destinations = validate_destinations(
            source, " then ".join(destinations)
        )

        self.source = source
        self.index = 0
        self.pending = None
        self.revoked = False
        self.should_stop = should_stop
        self.clock = clock
        self.expires_at = clock() + 120

    def active(self):
        return (
            not self.revoked
            and not self.should_stop()
            and self.clock() < self.expires_at
        )

    def authorize(self, source, destination):
        if (
            not self.active()
            or self.pending is not None
            or self.index >= len(self.destinations)
            or source != self.source
            or destination != self.destinations[self.index]
        ):
            return False

        NavigationScope.issue(source, destination)
        self.pending = destination
        return True

    def verify(self, destination):
        if (
            not self.active()
            or self.pending is None
            or destination != self.pending
        ):
            self.revoke()
            return False

        self.source = destination
        self.index += 1
        self.pending = None
        return True

    def complete(self):
        return (
            self.active()
            and self.pending is None
            and self.index == len(self.destinations)
        )

    def revoke(self):
        self.revoked = True
        self.pending = None


def select_destination(snapshot, destination):
    NavigationScope.issue(snapshot["url"], destination)

    for element in snapshot["elements"]:
        if (
            element.get("tag") == "a"
            and element.get("href") == destination
            and element.get("navigation_candidate") is True
            and element.get("sensitive") is False
            and element.get("disabled") is False
        ):
            return element

    raise PermissionError("Authorized destination not observed.")
