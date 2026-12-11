
"""Bounded, observation-grounded authenticated navigation."""

from time import monotonic
from sovereign.browser.authenticated_observation import eligible_links


class AuthenticatedJourney:

    MAX_STEPS = 4
    MAX_SECONDS = 120

    def __init__(self, engine):
        self.engine = engine
        self.running = False

    def validate(self, destinations):
        engine = self.engine
        page = engine.require_page()

        if (
            engine.scope.state != "authorized"
            or engine.verified_url != page.url
            or engine.pending is not None
            or self.running
        ):
            raise PermissionError("Authorized session required.")

        if type(destinations) not in (list, tuple):
            raise ValueError("Invalid destinations.")

        if not 1 <= len(destinations) <= self.MAX_STEPS:
            raise ValueError("Invalid journey length.")

        visited = {page.url}

        for url in destinations:
            if not isinstance(url, str):
                raise ValueError("Invalid destination.")

            engine.scope.validate(url)

            if "?" in url or "#" in url or url in visited:
                raise PermissionError("Unsupported destination.")

            visited.add(url)

        return page, tuple(destinations)

    def observed_link(self, page, destination):
        return any(item["href"] == destination
                   for item in eligible_links(self.engine, page))

    def run(self, destinations, *,
            authorize,
            should_stop=lambda: False):

        page, destinations = self.validate(destinations)

        engine = self.engine
        source = page.url
        generation = engine.scope._generation
        deadline = monotonic() + self.MAX_SECONDS

        result = {
            "status": "incomplete",
            "steps": []
        }

        def active():
            return (
                not should_stop()
                and monotonic() < deadline
                and not engine.closed
                and engine.page is page
                and not page.is_closed()
                and engine.scope.state == "authorized"
                and engine.scope._generation == generation
            )

        self.running = True

        try:
            if not active():
                result["status"] = "cancelled"
                return result

            if authorize(source, destinations) is not True:
                result["status"] = "denied"
                return result

            if not active() or page.url != source:
                return result

            current = source

            for index, destination in enumerate(destinations, 1):

                if (
                    not active()
                    or page.url != current
                    or engine.verified_url != current
                ):
                    break

                if not self.observed_link(page, destination):
                    result["status"] = "link_not_observed"
                    return result

                if not active() or page.url != current:
                    break

                navigation = engine.navigate(
                    destination,
                    approved=True,
                    should_stop=lambda: not active()
                )

                verified = (
                    navigation["navigation_verified"] is True
                    and active()
                    and page.url == destination
                    and engine.verified_url == destination
                )

                result["steps"].append({
                    "step": index,
                    "operation": "authenticated_navigation",
                    "verified": verified
                })

                if not verified:
                    break

                current = destination

            if should_stop():
                result["status"] = "cancelled"

            elif (
                active()
                and len(result["steps"]) == len(destinations)
                and all(step["verified"] for step in result["steps"])
            ):
                result["status"] = "completed"

            return result

        except Exception as error:
            result["error_type"] = type(error).__name__
            return result

        finally:
            self.running = False
