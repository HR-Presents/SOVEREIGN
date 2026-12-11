from datetime import datetime
from sovereign.browser.diagnostics import RequestDiagnostics
from contextvars import ContextVar

# Internal execution policy, never supplied by website content.
evidence_reading = ContextVar("evidence_reading", default=False)
from time import perf_counter, monotonic
from urllib.parse import urlsplit

from playwright.sync_api import (
    sync_playwright,
    Error as PlaywrightError
)

from sovereign.config import settings
from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.gateway import (
    BrowserRequestGateway,
    RequestBudget
)


class BrowserEngine:

    def __init__(self):

        self.playwright = None
        self.context = None
        self.page = None
        self.allowed_hosts = set()
        self._active_requests = 0
        self._generation = 0
        self._gateway = BrowserRequestGateway()
        self._request_budget = RequestBudget()
        self._recovery_required = False
        self._document_only = False
        self.diagnostics = RequestDiagnostics()

    @staticmethod
    def is_closed_error(error):

        message = str(error).casefold()

        return any(fragment in message for fragment in (
            "target page, context or browser has been closed",
            "connection closed",
            "playwright connection closed",
            "browser has been closed"
        ))

    def session_alive(self):

        if self.context is None:
            return False

        try:

            browser = self.context.browser

            if browser is not None:
                if not browser.is_connected():
                    return False

            return (
                self.page is not None
                and not self.page.is_closed()
            )

        except PlaywrightError:
            return False

    def start(self):

        if self.session_alive():
            return

        if (
            self.context is not None
            or self.playwright is not None
        ):
            self.close()

        profile = settings.data_directory / "browser_profile"

        profile.mkdir(parents=True, exist_ok=True)

        self.playwright = sync_playwright().start()

        try:

            self.context = (
                self.playwright.chromium.launch_persistent_context(
                    user_data_dir=str(profile),
                    headless=False,
                    ignore_https_errors=False,
                    accept_downloads=False,
                    service_workers="block",
                    args=[
                        "--disable-background-networking",
                        "--disable-quic"
                    ]
                )
            )

            self.context.route("**/*", self.guard_request)

            self.context.route_web_socket(
                "**/*",
                lambda websocket: websocket.close()
            )

            self.page = self.context.new_page()
            self.page.set_default_timeout(8000)

        except Exception:
            self.close()
            raise

    def _revoke_scope(self):
        self._generation += 1
        self.allowed_hosts.clear()
        self._request_budget = RequestBudget()

    def _mark_recovery(self):
        self._revoke_scope()
        self._recovery_required = True

    def _abort_request(self, route):
        try:
            route.abort("blockedbyclient")
        except PlaywrightError as error:
            if not self.is_closed_error(error):
                self._mark_recovery()

    def guard_request(self, route):
        self._active_requests += 1
        try:
            return self._guard_request(route)
        finally:
            self._active_requests -= 1

    def _guard_request(self, route):
        generation = self._generation
        page = self.page
        budget = self._request_budget

        diagnostics = self.diagnostics
        started = perf_counter()
        outcome = "blocked"
        kind = "unknown"
        try:
            request = route.request
            kind = getattr(request, "resource_type", "unknown")
            parsed = BrowserPolicy.validate(request.url)
            if self._document_only and (
                request.resource_type != "document"
                or request.frame != page.main_frame
            ):
                outcome = "policy_denied"
                self._abort_request(route)
                return

            def authorized():
                return (
                    generation == self._generation
                    and not self._recovery_required
                    and page is not None
                    and self.page is page
                    and request.frame.page is page
                    and parsed.hostname in self.allowed_hosts
                    and request.method in {"GET", "HEAD"}
                    and budget is self._request_budget
                )

            self._gateway.deliver(
                route,
                authorized,
                budget
            )

            outcome = "delivered"
        except Exception as error:
            outcome = self.diagnostics.classify(error)
            self._abort_request(route)
        finally:
            diagnostics.record(kind, outcome, perf_counter() - started)

    def navigate(self, url):

        BrowserPolicy.validate(url)
        self.diagnostics = RequestDiagnostics()

        if self._recovery_required:
            self.close()

        try:
            return self._navigate_once(url)

        except PlaywrightError as error:

            message = str(error).casefold()

            if (
                "err_blocked_by_client" in message
                or "chrome-error://chromewebdata/" in message
            ):
                self._mark_recovery()
                raise

            if not self.is_closed_error(error):
                self._mark_recovery()
                raise

            print(
                "[RECOVERY] Browser session lost. "
                "Reconnecting once...",
                flush=True
            )

            self.close()

            try:
                return self._navigate_once(url)
            except Exception:
                self._mark_recovery()
                raise

        except Exception:
            self._mark_recovery()
            raise

    def _navigate_once(self, url):

        parsed = BrowserPolicy.validate(url)
        BrowserPolicy.resolve_public(url)

        self.start()

        if self.page is None or self.page.is_closed():
            self.page = self.context.new_page()

        # Restrict this navigation to the explicitly requested host.
        self._revoke_scope()
        self.allowed_hosts = {parsed.hostname}
        self._document_only = evidence_reading.get()
        if self._document_only:
            self._request_budget = RequestBudget(deadline=monotonic() + 25)
            self._request_budget.MAX_REQUESTS = 4

        start = perf_counter()

        response = self.page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=30000
        )

        self._request_budget.check_deadline()

        if response is None:
            raise RuntimeError("No HTTP response received.")

        if not response.ok:
            raise RuntimeError(
                f"Navigation returned HTTP {response.status}."
            )

        final = BrowserPolicy.validate(self.page.url)

        if final.hostname not in self.allowed_hosts:
            raise PermissionError("Unexpected navigation destination.")

        result = self.observe()

        result.update({
            "requested_url": url,
            "http_status": response.status,
            "navigation_verified": True,
            "elapsed_seconds": round(
                perf_counter() - start, 3
            )
        })

        return result

    def observe(self):

        if self.page is None or self.page.is_closed():
            raise RuntimeError("No active browser page.")

        parsed = BrowserPolicy.validate(self.page.url)

        if parsed.hostname not in self.allowed_hosts:
            raise PermissionError("Page outside authorized scope.")

        data = self.page.evaluate("""
            () => ({
                title: document.title,
                text: document.body
                    ? document.body.innerText.slice(0, 16000)
                    : "",
                headings: Array.from(
                    document.querySelectorAll("h1,h2,h3")
                ).slice(0, 30).map(
                    node => node.innerText.slice(0, 300)
                ),
                links: Array.from(
                    document.querySelectorAll("a[href]")
                ).slice(0, 150).map(node => ({
                    text: node.innerText.trim().slice(0, 200),
                    url: node.href
                }))
            })
        """)

        links = []

        for link in data["links"]:

            try:
                BrowserPolicy.validate(link["url"])
            except (ValueError, PermissionError):
                continue

            links.append(link)

        return {
            "url": self.page.url,
            "title": data["title"],
            "headings": data["headings"],
            "text": data["text"],
            "links": links[:50],
            "content_available": bool(data["text"].strip()),
            "observed_at": datetime.now().astimezone().isoformat()
        }

    def close(self):

        self._revoke_scope()
        self._recovery_required = True

        context = self.context
        playwright = self.playwright

        self.context = None
        self.playwright = None
        self.page = None
        self.allowed_hosts.clear()

        try:

            if context is not None:

                # Authorization is revoked. Keep interception
                # installed while existing handlers finish.
                deadline = monotonic() + 2.0

                while (
                    self._active_requests > 0
                    and monotonic() < deadline
                ):
                    try:
                        pages = context.pages
                        if not pages:
                            break
                        pages[0].wait_for_timeout(25)
                    except PlaywrightError as error:
                        if not self.is_closed_error(error):
                            raise
                        break

                try:
                    context.close()

                except PlaywrightError as error:

                    if not self.is_closed_error(error):
                        raise

                    print(
                        "[BROWSER] Context already closed.",
                        flush=True
                    )

        finally:

            if playwright is not None:

                try:
                    playwright.stop()

                except PlaywrightError as error:

                    if not self.is_closed_error(error):
                        raise

                    print(
                        "[BROWSER] Driver already disconnected.",
                        flush=True
                    )

        self._recovery_required = False
