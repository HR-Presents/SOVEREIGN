"""Restricted public, read-only browser request gateway."""

import re
from time import monotonic

from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.transport import SecureTransport


class RequestBudget:

    MAX_REQUESTS = 150
    MAX_TOTAL_BYTES = 32 * 1024 * 1024

    def __init__(self, deadline=None):
        self.deadline = deadline
        self.requests = 0
        self.bytes = 0

    def check_deadline(self):
        if self.deadline is not None and monotonic() >= self.deadline:
            raise TimeoutError("Navigation request deadline exceeded.")

    def reserve(self):
        self.check_deadline()
        if self.requests >= self.MAX_REQUESTS:
            raise PermissionError("Request budget exhausted.")

        if self.bytes >= self.MAX_TOTAL_BYTES:
            raise PermissionError("Transfer budget exhausted.")

        self.requests += 1

    def charge(self, size):
        self.bytes += size

        if self.bytes > self.MAX_TOTAL_BYTES:
            raise PermissionError("Transfer budget exceeded.")


def sanitize_headers(headers):

    allowed = {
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
        "access-control-allow-origin"
    }

    result = {}

    for name, value in headers:

        name = name.lower()

        if name not in allowed:
            continue

        if not re.fullmatch(r"[a-z0-9-]+", name):
            raise ValueError("Invalid header name.")

        if any(
            ord(char) < 32 or ord(char) == 127
            for char in value
        ):
            raise ValueError("Invalid header value.")

        if name in result:
            raise ValueError("Duplicate response header.")

        result[name] = value

    result["cache-control"] = "no-store"

    return result


class BrowserRequestGateway:

    def __init__(self, transport=None):
        self.transport = (
            transport if transport is not None
            else SecureTransport()
        )

    def deliver(self, route, authorized, budget):

        if authorized() is not True:
            raise PermissionError("Authorization denied.")

        request = route.request

        if request.method not in {"GET", "HEAD"}:
            raise PermissionError("Method denied.")

        BrowserPolicy.validate(request.url)

        budget.reserve()

        options = {} if budget.deadline is None else {"deadline": budget.deadline}
        response = self.transport.fetch(request.url, request.method, **options)
        budget.check_deadline()

        budget.charge(len(response.body))

        if not 200 <= response.status <= 599:
            raise ValueError("Invalid response status.")

        if 300 <= response.status < 400:
            raise PermissionError("Redirect denied.")

        headers = sanitize_headers(response.headers)

        if authorized() is not True:
            raise PermissionError("Authorization revoked.")

        route.fulfill(
            status=response.status,
            headers=headers,
            body=response.body
        )
