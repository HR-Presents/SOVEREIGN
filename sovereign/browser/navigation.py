"""Independently authorized, observation-bound navigation."""

from dataclasses import dataclass
from time import monotonic

from sovereign.browser.policy import BrowserPolicy


@dataclass(frozen=True, slots=True)
class NavigationScope:
    source_url: str
    destination_url: str
    expires_at: float

    @classmethod
    def issue(cls, source_url, destination_url):
        if isinstance(destination_url, str) and ("?" in destination_url or "#" in destination_url):
            raise PermissionError("Query and fragment destinations are unsupported.")

        source = BrowserPolicy.validate(source_url)
        destination = BrowserPolicy.validate(destination_url)

        if source.hostname != destination.hostname:
            raise PermissionError("Cross-host navigation denied.")

        if destination.fragment or destination.query:
            raise PermissionError(
                "Query and fragment navigation not supported."
            )

        if source_url == destination_url:
            raise PermissionError("Same-page navigation denied.")

        return cls(
            source_url,
            destination_url,
            monotonic() + 30
        )


class ScopedNavigation:
    def __init__(self, engine, observer, scope):
        if observer.engine is not engine:
            raise ValueError("Observer and browser must match.")

        if not isinstance(scope, NavigationScope):
            raise TypeError("Explicit navigation scope required.")

        self.engine = engine
        self.observer = observer
        self.scope = scope
        self.consumed = False

    def follow(self, snapshot_id, element_id):
        if self.consumed:
            raise PermissionError("Authorization already consumed.")

        if monotonic() >= self.scope.expires_at:
            raise PermissionError("Authorization expired.")

        element = self.observer.resolve_reference(
            snapshot_id, element_id
        )

        original = self.observer.snapshot

        if original["url"] != self.scope.source_url:
            raise PermissionError("Source page not authorized.")

        if (
            element["tag"] != "a"
            or element["navigation_candidate"] is not True
            or element["sensitive"]
            or element["disabled"]
        ):
            raise PermissionError("Element not eligible.")

        destination = element["href"]

        if destination != self.scope.destination_url:
            raise PermissionError("Destination not authorized.")

        parsed = BrowserPolicy.validate(destination)

        if parsed.hostname not in self.engine.allowed_hosts:
            raise PermissionError("Host outside browser scope.")

        fresh = self.observer.capture()

        if fresh["url"] != original["url"]:
            raise PermissionError("Source page changed.")

        if fresh["elements"] != original["elements"]:
            raise PermissionError("Observed elements changed.")

        if monotonic() >= self.scope.expires_at:
            raise PermissionError("Authorization expired.")

        if self.engine.page.url != self.scope.source_url:
            raise PermissionError("Source page changed.")

        BrowserPolicy.resolve_public(destination)

        # Consume before execution; failures cannot replay the grant.
        self.consumed = True
        self.observer.invalidate()

        result = self.engine.navigate(destination)

        if (
            result.get("navigation_verified") is not True
            or result.get("content_available") is not True
            or result.get("url") != destination
            or self.engine.page.url != destination
        ):
            raise RuntimeError("Navigation outcome not verified.")

        return {
            "status": "completed",
            "source_url": self.scope.source_url,
            "destination_url": destination,
            "element_id": element_id,
            "navigation_verified": True,
            "title": result.get("title", ""),
            "http_status": result.get("http_status"),
        }
