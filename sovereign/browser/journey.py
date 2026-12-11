
"""Bounded observation-driven public navigation."""

from sovereign.browser.observation import BrowserObservation
from sovereign.browser.navigation import NavigationScope, ScopedNavigation
from sovereign.browser.interaction import BrowserInteraction
from sovereign.browser.policy import BrowserPolicy


def normalize(value):
    return " ".join(value.casefold().split())


def select_link(snapshot, label):
    target = normalize(label)
    matches = {}

    for element in snapshot["elements"]:
        if (
            element["tag"] != "a"
            or element["navigation_candidate"] is not True
            or element["sensitive"]
            or element["disabled"]
            or normalize(element["label"]) != target
        ):
            continue

        destination = element["href"]

        try:
            NavigationScope.issue(snapshot["url"], destination)
        except (ValueError, PermissionError):
            continue

        matches.setdefault(destination, element)

    if len(matches) != 1:
        raise PermissionError("Missing or ambiguous destination.")

    return next(iter(matches.values()))



def stable_observation(engine, operation, should_stop):
    from playwright.sync_api import Error as PlaywrightError

    page = BrowserInteraction(engine).page()
    url = page.url
    generation = engine._generation

    def check():
        if should_stop():
            raise InterruptedError("Observation cancelled.")
        if (
            BrowserInteraction(engine).page() is not page
            or page.url != url
            or engine._generation != generation
        ):
            raise PermissionError("Observation scope changed.")

    for attempt in range(3):
        check()

        try:
            result = operation()
            check()
            return result

        except (PlaywrightError, RuntimeError):
            check()

            if attempt == 2:
                raise

            page.wait_for_timeout(250 * (attempt + 1))

class BrowserJourney:
    def __init__(self, engine):
        self.engine = engine
        self.observer = BrowserObservation(engine)

    def run(self, operation, payload, *, authorize,
            should_stop, progress, grant=None):

        result = {"status": "incomplete", "steps": []}

        def finish(status):
            result["status"] = should_stop() or status
            return result

        if should_stop():
            return finish("cancelled")

        try:
            page = BrowserInteraction(self.engine).page()
            host = BrowserPolicy.validate(page.url).hostname

            if operation == "read":
                evidence = stable_observation(
                    self.engine, self.engine.observe, should_stop
                )

                if should_stop():
                    return finish("cancelled")

                if evidence.get("content_available") is not True:
                    return finish("unverified")

                result["page"] = {
                    "url": evidence["url"],
                    "title": evidence["title"],
                    "text": evidence["text"][:6000],
                    "headings": evidence["headings"]
                }

                result["steps"].append({
                    "operation": "read",
                    "verified": True
                })

                return finish("completed")

            if operation == "scoped":
                if grant is None or not grant.active():
                    return finish("denied")
                labels = list(grant.destinations)
            elif operation == "journey":
                labels = [
                    item.strip()
                    for item in payload.split(" then ")
                ]
            else:
                labels = [payload.strip()]

            if (
                not 1 <= len(labels) <= 4
                or any(not x or len(x) > 200 for x in labels)
            ):
                return finish("unsupported")

            visited = {page.url}

            for label in labels:
                if should_stop():
                    return finish("cancelled")

                progress("thinking")

                snapshot = stable_observation(
                    self.engine, self.observer.capture, should_stop
                )
                generation = self.engine._generation

                planning_route = "direct"

                if operation == "scoped":
                    from sovereign.browser.journey_scope import select_destination

                    element = select_destination(snapshot, label)
                    planning_route = "scoped_destination"
                else:
                    try:
                        element = select_link(snapshot, label)
                    except PermissionError:
                        from sovereign.browser.intelligent_navigation import choose_link

                        element = choose_link(
                            snapshot, label, should_stop=should_stop
                        )
                        planning_route = "local_model"

                result["planning_route"] = planning_route
                destination = element["href"]

                if (
                    BrowserPolicy.validate(destination).hostname != host
                    or destination in visited
                ):
                    return finish("scope_changed")

                if operation == "find":
                    result["match"] = {
                        "label": element["label"],
                        "url": destination
                    }
                    result["steps"].append({
                        "operation": "find",
                        "verified": True
                    })
                    return finish("completed")

                if operation == "scoped":
                    permitted = grant.authorize(
                        snapshot["url"], destination
                    )
                else:
                    permitted = authorize(
                        snapshot["url"], destination, element["label"]
                    )

                if permitted is not True:
                    return finish("denied")

                if should_stop():
                    return finish("cancelled")

                if self.engine._generation != generation:
                    return finish("scope_changed")

                # Re-observe after approval and reject changed targets.
                fresh = stable_observation(
                    self.engine, self.observer.capture, should_stop
                )

                if fresh["url"] != snapshot["url"]:
                    return finish("scope_changed")

                matches = [
                    e for e in fresh["elements"]
                    if e.get("href") == destination
                    and e.get("label") == element["label"]
                    and e.get("tag") == "a"
                    and e.get("navigation_candidate") is True
                    and e.get("sensitive") is False
                    and e.get("disabled") is False
                ]

                if not matches:
                    return finish("scope_changed")

                current = matches[0]

                if current["href"] != destination:
                    return finish("scope_changed")

                scope = NavigationScope.issue(
                    fresh["url"], destination
                )

                progress("executing")

                if should_stop():
                    return finish("cancelled")

                if operation == "scoped" and not grant.active():
                    return finish("denied")

                evidence = ScopedNavigation(
                    self.engine, self.observer, scope
                ).follow(
                    fresh["snapshot_id"], current["id"]
                )

                progress("verifying")

                verified = (
                    evidence.get("status") == "completed"
                    and evidence.get("navigation_verified") is True
                    and self.engine.page.url == destination
                )

                result["steps"].append({
                    "operation": "follow",
                    "verified": verified,
                    "destination": destination
                })

                if not verified:
                    return finish("unverified")

                if operation == "scoped":
                    if not grant.verify(destination):
                        return finish("incomplete")

                visited.add(destination)

            if operation == "scoped" and not grant.complete():
                return finish("incomplete")

            return finish("completed")

        except Exception as error:
            result["error_type"] = type(error).__name__
            return finish("incomplete")

        finally:
            if grant is not None:
                grant.revoke()
            self.observer.invalidate()
