from datetime import datetime
from time import perf_counter
from urllib.parse import urlsplit

from playwright.sync_api import (
    sync_playwright,
    Error as PlaywrightError
)

from sovereign.config import settings
from sovereign.browser.policy import BrowserPolicy


class BrowserEngine:

    def __init__(self):

        self.playwright = None
        self.context = None
        self.page = None
        self.allowed_hosts = set()
        self._generation = 0
        self._recovery_required = False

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
        generation = self._generation
        response = None

        try:
            request = route.request

            if self._recovery_required:
                raise PermissionError("Recovery pending.")

            if request.frame.page is not self.page:
                raise PermissionError("Inactive browser page.")

            if request.method not in {"GET", "HEAD"}:
                raise PermissionError("Request method denied.")

            parsed = BrowserPolicy.validate(request.url)

            if parsed.hostname not in self.allowed_hosts:
                raise PermissionError("Host outside current scope.")

            BrowserPolicy.resolve_public(request.url)

            if generation != self._generation:
                raise PermissionError("Authorization revoked.")

            response = route.fetch(
                max_redirects=0,
                max_retries=0,
                timeout=15000
            )

            if (
                generation != self._generation
                or self._recovery_required
                or request.frame.page is not self.page
            ):
                raise PermissionError("Authorization expired.")

            if 300 <= response.status < 400:
                self._abort_request(route)
                return

            route.fulfill(response=response)

        except Exception:
            self._abort_request(route)

        finally:
            if response is not None:
                try:
                    response.dispose()
                except PlaywrightError as error:
                    if not self.is_closed_error(error):
                        self._mark_recovery()

    def navigate(self, url):

        BrowserPolicy.validate(url)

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

        start = perf_counter()

        response = self.page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=30000
        )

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

                try:
                    context.unroute_all(behavior="wait")
                except PlaywrightError as error:
                    if not self.is_closed_error(error):
                        raise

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
