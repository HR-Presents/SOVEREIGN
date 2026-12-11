
"""Experimental isolated authenticated browser lifecycle."""

from playwright.sync_api import sync_playwright

from sovereign.browser.authenticated_scope import AuthenticatedScope
from sovereign.browser.authenticated_gateway import AuthenticatedGateway


class AuthenticatedEngine:

    def __init__(self, url, *, approved, transport=None):
        self.scope = AuthenticatedScope(url, approved=approved)
        self.gateway = AuthenticatedGateway(self.scope, transport)
        self.initial_url = url
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.pending = None
        self.closed = False
        self.verified_url = None
        self.delivered = False
        self.should_stop = lambda: False

    def start(self):
        if self.closed or self.browser is not None:
            raise RuntimeError("Invalid browser lifecycle.")

        if self.scope.state != "manual":
            raise PermissionError("Manual session required.")

        try:
            self.playwright = sync_playwright().start()

            self.browser = self.playwright.chromium.launch(
                headless=False,
                chromium_sandbox=True,
                args=[
                    "--disable-background-networking",
                    "--disable-quic",
                    "--disable-extensions",
                    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"
                ]
            )

            self.context = self.browser.new_context(
                accept_downloads=False,
                ignore_https_errors=False,
                service_workers="block",
                java_script_enabled=False
            )

            self.context.route("**/*", self.guard_request)

            self.context.route_web_socket(
                "**/*", lambda socket: socket.close()
            )

            self.page = self.context.new_page()
            self.page.set_default_timeout(8000)

            self.context.on("page", self.guard_page)

        except BaseException:
            self.close()
            raise

    def guard_page(self, page):
        if page is not self.page:
            page.close()

    def guard_request(self, route):
        try:
            request = route.request

            if (
                self.closed
                or self.should_stop()
                or self.page is None
                or request.frame.page is not self.page
                or request.frame != self.page.main_frame
                or request.resource_type != "document"
                or not request.is_navigation_request()
                or request.redirected_from is not None
                or self.pending is None
            ):
                route.abort()
                return

            expected = self.pending

            if (request.method, request.url) != expected:
                route.abort()
                return

            # Consume before forwarding. No automatic retry.
            self.pending = None

            self.delivered = self.gateway.deliver(
                route,
                authorize=lambda method, url: (
                    not self.closed
                    and not self.should_stop()
                    and (method, url) == expected
                ),
                should_stop=lambda: (
                    self.closed or self.should_stop()
                )
            )

        except Exception:
            try:
                route.abort()
            except Exception:
                pass

    def require_page(self):
        if (
            self.closed
            or self.page is None
            or self.page.is_closed()
            or self.scope.state == "revoked"
        ):
            raise PermissionError("Session unavailable.")

        return self.page

    def navigate(self, url, *, approved, should_stop=lambda: False):
        page = self.require_page()
        self.scope.validate(url)

        if approved is not True or should_stop():
            raise PermissionError("Navigation denied.")

        if self.pending is not None:
            raise PermissionError("Another request is pending.")

        if "?" in url or "#" in url:
            raise PermissionError("Unsupported destination.")

        if self.scope.state == "authorized":
            token = self.scope.issue(
                page.url,
                url,
                approved=True,
                should_stop=should_stop
            )

            if not self.scope.consume(
                token,
                page.url,
                url,
                should_stop=should_stop
            ):
                raise PermissionError("Navigation grant invalid.")

        elif self.scope.state != "manual":
            raise PermissionError("Invalid session state.")

        self.verified_url = None
        self.pending = ("GET", url)
        self.should_stop = should_stop
        self.delivered = False

        try:
            response = page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=20000
            )

            verified = (
                self.delivered
                and response is not None
                and 200 <= response.status < 300
                and page.url == url
                and not should_stop()
                and self.scope.state != "revoked"
            )

            self.verified_url = url if verified else None
            return {
                "status": "completed" if verified else "unverified",
                "navigation_verified": verified
            }

        except Exception:
            return {
                "status": "cancelled" if should_stop() else "incomplete",
                "navigation_verified": False
            }

        finally:
            self.pending = None
            self.should_stop = lambda: False

    def handover(self, *, approved):
        page = self.require_page()

        if (
            self.pending is not None
            or not self.delivered
            or self.verified_url != page.url
        ):
            raise PermissionError("Verified navigation required.")

        self.scope.handover(page.url, approved=approved)

    def pause(self):
        self.pending = None
        self.scope.pause()

    def status(self):
        return {
            "session": self.scope.status(),
            "gateway": self.gateway.status(),
            "browser_alive": bool(
                self.browser is not None
                and self.browser.is_connected()
            )
        }

    def close(self):
        self.closed = True
        self.verified_url = None
        self.pending = None
        self.gateway.close()

        context, browser, playwright = (
            self.context, self.browser, self.playwright
        )

        self.page = None
        self.context = None
        self.browser = None
        self.playwright = None

        try:
            if context is not None:
                context.close()
        finally:
            try:
                if browser is not None:
                    browser.close()
            finally:
                if playwright is not None:
                    playwright.stop()
