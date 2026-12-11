
"""Restricted authenticated browser request gateway."""

from sovereign.browser.authenticated_transport import (
    AuthenticatedTransport
)


class AuthenticatedGateway:

    RESPONSE_HEADERS = {
        "content-type",
        "content-language",
        "content-security-policy",
        "content-security-policy-report-only",
        "x-content-type-options",
        "x-frame-options",
        "referrer-policy",
        "permissions-policy",
        "cross-origin-resource-policy",
        "cross-origin-opener-policy",
        "cross-origin-embedder-policy",
        "set-cookie"
    }

    MAX_REQUESTS = 100
    MAX_TOTAL_BYTES = 32 * 1024 * 1024

    def __init__(self, scope, transport=None):
        self.scope = scope
        self.transport = (
            transport if transport is not None
            else AuthenticatedTransport(scope)
        )
        self.requests = 0
        self.delivered_bytes = 0
        self.closed = False

    def close(self):
        self.closed = True
        self.scope.revoke()

    def response_headers(self, response):
        if not 200 <= response.status <= 599:
            raise PermissionError("Invalid response status.")

        if 300 <= response.status < 400:
            raise PermissionError("Redirect requires separate handling.")

        result = {}

        for name, value in response.headers:
            name = name.lower()

            if name not in self.RESPONSE_HEADERS:
                continue

            if name in result:
                raise PermissionError("Duplicate response header.")

            if not isinstance(value, str):
                raise ValueError("Invalid response header.")

            if any(ord(c) < 32 or ord(c) == 127 for c in value):
                raise ValueError("Unsafe response header.")

            result[name] = value

        result["cache-control"] = "no-store"

        return result

    def deliver(self, route, *, authorize, should_stop):
        try:
            if self.closed or should_stop():
                raise PermissionError("Gateway unavailable.")

            if self.scope.state == "revoked":
                raise PermissionError("Session revoked.")

            if self.requests >= self.MAX_REQUESTS:
                raise PermissionError("Request budget exhausted.")

            request = route.request
            url = request.url
            method = request.method

            self.scope.validate(url)

            if method not in {"GET", "HEAD", "POST"}:
                raise PermissionError("Unsupported request method.")

            if method == "POST" and self.scope.state != "manual":
                raise PermissionError("Automated POST denied.")

            if request.redirected_from is not None:
                raise PermissionError("Redirected request denied.")

            state = self.scope.state
            generation = self.scope._generation

            if authorize(method, url) is not True:
                raise PermissionError("Request denied.")

            def active():
                return (
                    not self.closed
                    and not should_stop()
                    and self.scope.state == state
                    and self.scope._generation == generation
                )

            if not active():
                raise PermissionError("Authorization changed.")

            self.requests += 1

            headers = {}

            for item in request.headers_array():
                name = item["name"].lower()

                if name not in AuthenticatedTransport.ALLOWED_HEADERS:
                    continue

                if name in headers:
                    raise PermissionError("Duplicate request header.")

                headers[name] = item["value"]

            body = request.post_data_buffer or b""

            response = self.transport.fetch(
                url,
                method,
                headers=headers,
                body=body,
                authorize=lambda m, u: (
                    active() and m == method and u == url
                ),
                should_stop=lambda: not active()
            )

            self.delivered_bytes += len(response.body)

            if self.delivered_bytes > self.MAX_TOTAL_BYTES:
                self.close()
                raise PermissionError("Response budget exhausted.")

            response_headers = self.response_headers(response)

            if not active():
                raise PermissionError("Authorization expired.")

            route.fulfill(
                status=response.status,
                headers=response_headers,
                body=response.body
            )

            return True

        except Exception:
            try:
                route.abort()
            except Exception:
                pass

            return False

    def status(self):
        return {
            "closed": self.closed,
            "requests": self.requests,
            "delivered_bytes": self.delivered_bytes
        }
