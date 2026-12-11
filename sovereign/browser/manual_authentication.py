
"""Restricted manual authentication for the isolated browser."""

from time import monotonic


class ManualAuthentication:

    MAX_WAIT_SECONDS = 120

    def __init__(self, engine):
        self.engine = engine
        self.running = False

    def validate(self, endpoint, approved, should_stop):
        engine = self.engine
        page = engine.require_page()

        if (
            approved is not True
            or should_stop()
            or self.running
            or engine.pending is not None
            or engine.scope.state != "manual"
        ):
            raise PermissionError("Manual authentication denied.")

        engine.scope.validate(page.url)
        engine.scope.validate(endpoint)

        if (
            not engine.delivered
            or engine.verified_url != page.url
        ):
            raise PermissionError("Verified login page required.")

        if "?" in endpoint or "#" in endpoint:
            raise PermissionError("Unsupported login endpoint.")

        return page

    def run(self, endpoint, *,
            approved,
            should_stop=lambda: False,
            timeout=120):

        if type(timeout) is not int or not (
            1 <= timeout <= self.MAX_WAIT_SECONDS
        ):
            raise ValueError("Invalid authentication timeout.")

        page = self.validate(
            endpoint, approved, should_stop
        )

        engine = self.engine
        generation = engine.scope._generation
        deadline = monotonic() + timeout

        def stopped():
            return (
                should_stop()
                or monotonic() >= deadline
                or engine.closed
                or engine.page is not page
                or engine.scope.state != "manual"
                or engine.scope._generation != generation
            )

        self.running = True
        engine.verified_url = None
        engine.delivered = False
        engine.pending = ("POST", endpoint)
        engine.should_stop = stopped

        observed = {
            "status": None,
            "committed": False
        }

        def on_response(response):
            try:
                request = response.request

                if (
                    response.url == endpoint
                    and request.method == "POST"
                    and request.is_navigation_request()
                    and request.frame == page.main_frame
                ):
                    observed["status"] = response.status
            except Exception:
                pass

        def on_navigation(frame):
            if (
                frame == page.main_frame
                and frame.url == endpoint
            ):
                observed["committed"] = True

        try:
            page.on("response", on_response)
            page.on("framenavigated", on_navigation)

            page.bring_to_front()

            while not stopped():

                if page.is_closed():
                    break

                if (
                    engine.pending is None
                    and observed["status"] is not None
                    and observed["committed"]
                ):
                    break

                page.wait_for_timeout(100)

            status = observed["status"]

            verified = (
                not stopped()
                and not page.is_closed()
                and engine.pending is None
                and engine.delivered
                and observed["committed"]
                and status is not None
                and 200 <= status < 300
                and page.url == endpoint
            )

            if verified:
                engine.verified_url = endpoint

            return {
                "status": (
                    "completed" if verified
                    else "cancelled" if should_stop()
                    else "incomplete"
                ),
                "submission_verified": verified,
                "authentication_verified": False,
                "http_status": status
            }

        except Exception:
            return {
                "status": "incomplete",
                "submission_verified": False,
                "authentication_verified": False,
                "http_status": None
            }

        finally:
            engine.pending = None
            engine.should_stop = lambda: False
            self.running = False

            for event, callback in (
                ("response", on_response),
                ("framenavigated", on_navigation)
            ):
                try:
                    page.remove_listener(event, callback)
                except Exception:
                    pass
