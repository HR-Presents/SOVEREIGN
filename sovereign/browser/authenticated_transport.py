
"""Restricted credential-bearing HTTPS transport.

Internal browser broker component. Never expose directly to the model.
"""

from dataclasses import dataclass, field
from time import monotonic
from urllib.parse import urljoin

from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.transport import (
    PinnedHTTPSConnection,
    validate_address
)


@dataclass(frozen=True, slots=True, repr=False)
class ProtectedResponse:
    status: int
    headers: tuple = field(repr=False)
    body: bytes = field(repr=False)

    def __repr__(self):
        return "ProtectedResponse(status=%d)" % self.status


class AuthenticatedTransport:

    MAX_REQUEST_BYTES = 256 * 1024
    MAX_RESPONSE_BYTES = 8 * 1024 * 1024
    MAX_HEADER_BYTES = 65536
    TIMEOUT_SECONDS = 15

    ALLOWED_HEADERS = {
        "accept",
        "accept-language",
        "content-type",
        "cookie",
        "origin",
        "referer",
        "user-agent"
    }

    def __init__(self, scope):
        self.scope = scope

    def validate_request(self, url, method, headers, body):
        parsed = self.scope.validate(url)

        if method not in {"GET", "HEAD", "POST"}:
            raise PermissionError("Unsupported method.")

        if method == "POST" and self.scope.state != "manual":
            raise PermissionError("POST requires manual mode.")

        if "#" in url:
            raise PermissionError("Fragment denied.")

        if not isinstance(body, bytes):
            raise ValueError("Invalid request body.")

        if len(body) > self.MAX_REQUEST_BYTES:
            raise ValueError("Request body too large.")

        if method != "POST" and body:
            raise PermissionError("Unexpected request body.")

        if not isinstance(headers, dict):
            raise ValueError("Invalid request headers.")

        cleaned = {}

        for name, value in headers.items():
            if not isinstance(name, str):
                raise ValueError("Invalid header name.")

            name = name.lower()

            if name not in self.ALLOWED_HEADERS:
                raise PermissionError("Request header denied.")

            if name in cleaned:
                raise ValueError("Duplicate header.")

            if not isinstance(value, str):
                raise ValueError("Invalid header value.")

            if any(ord(c) < 32 or ord(c) == 127 for c in value):
                raise ValueError("Unsafe header value.")

            value.encode("latin-1")

            if name in {"origin", "referer"}:
                self.scope.validate(value)

            cleaned[name] = value

        if sum(len(k) + len(v) + 4
               for k, v in cleaned.items()) > self.MAX_HEADER_BYTES:
            raise ValueError("Request headers too large.")

        cleaned.update({
            "host": parsed.hostname,
            "accept-encoding": "identity",
            "connection": "close"
        })

        return parsed, cleaned

    def fetch(self, url, method="GET", *,
              headers=None, body=b"",
              authorize, should_stop=lambda: False):

        if should_stop():
            raise InterruptedError("Request cancelled.")

        parsed, request_headers = self.validate_request(
            url, method,
            {} if headers is None else headers,
            body
        )

        initial_state = self.scope.state
        initial_generation = self.scope._generation

        def check_authority():
            if should_stop():
                raise InterruptedError("Request cancelled.")

            self.scope.validate(url)

            if (
                self.scope.state != initial_state
                or self.scope._generation != initial_generation
            ):
                raise PermissionError("Session authority changed.")

        if authorize(method, url) is not True:
            raise PermissionError("Request authorization denied.")

        check_authority()

        deadline = monotonic() + self.TIMEOUT_SECONDS

        def remaining():
            check_authority()

            value = deadline - monotonic()

            if value <= 0:
                raise TimeoutError("Request deadline exceeded.")

            return value

        addresses = BrowserPolicy.resolve_public(url)

        validated = sorted(
            (validate_address(ip) for ip in addresses),
            key=lambda ip: (ip.version, int(ip))
        )

        if not validated:
            raise PermissionError("No public network destination.")

        target = parsed.path or "/"

        if parsed.query:
            target += "?" + parsed.query

        connection = PinnedHTTPSConnection(
            parsed.hostname,
            str(validated[0]),
            remaining()
        )

        response = None

        try:
            remaining()

            connection.request(
                method,
                target,
                body=body if method == "POST" else None,
                headers=request_headers
            )

            timeout = remaining()

            if connection.sock is not None:
                connection.sock.settimeout(timeout)

            response = connection.getresponse()

            remaining()

            response_headers = tuple(response.getheaders())

            if sum(len(k) + len(v) + 4
                   for k, v in response_headers) > self.MAX_HEADER_BYTES:
                raise ValueError("Response headers too large.")

            if not 200 <= response.status <= 599:
                raise ValueError("Invalid response status.")

            if any(
                any(ord(c) < 32 or ord(c) == 127 for c in value)
                for _, value in response_headers
            ):
                raise ValueError("Unsafe response header.")

            if 300 <= response.status < 400:
                locations = [
                    value for name, value in response_headers
                    if name.lower() == "location"
                ]

                if (
                    response.status not in {301, 302, 303, 307, 308}
                    or len(locations) != 1
                ):
                    raise PermissionError("Unsupported redirect.")

                location = locations[0]

                if (
                    not location
                    or len(location) > 4096
                    or any(
                        ord(c) <= 32 or ord(c) == 127 or c == chr(92)
                        for c in location
                    )
                ):
                    raise PermissionError("Unsafe redirect.")

                destination = urljoin(url, location)

                self.scope.validate(destination)

                # Never follow a redirect automatically.
                # The next request requires independent authorization.
                remaining()

                return ProtectedResponse(
                    response.status,
                    response_headers,
                    b""
                )

            lengths = [
                v.strip() for k, v in response_headers
                if k.lower() == "content-length"
            ]

            transfers = [
                v.strip().lower() for k, v in response_headers
                if k.lower() == "transfer-encoding"
            ]

            encodings = [
                v.strip().lower() for k, v in response_headers
                if k.lower() == "content-encoding"
            ]

            if len(lengths) > 1 or (lengths and transfers):
                raise ValueError("Ambiguous response framing.")

            if transfers and transfers != ["chunked"]:
                raise ValueError("Unsupported transfer encoding.")

            if encodings and encodings != ["identity"]:
                raise ValueError("Compressed response denied.")

            if lengths:
                if not lengths[0].isascii() or not lengths[0].isdigit():
                    raise ValueError("Invalid content length.")

                if int(lengths[0]) > self.MAX_RESPONSE_BYTES:
                    raise ValueError("Response body too large.")

            data = bytearray()

            if method != "HEAD":
                while True:
                    timeout = remaining()

                    if connection.sock is not None:
                        connection.sock.settimeout(timeout)

                    chunk = response.read1(min(
                        65536,
                        self.MAX_RESPONSE_BYTES - len(data) + 1
                    ))

                    if not chunk:
                        break

                    data.extend(chunk)

                    if len(data) > self.MAX_RESPONSE_BYTES:
                        raise ValueError("Response body too large.")

                if (
                    lengths
                    and response.status != 204
                    and len(data) != int(lengths[0])
                ):
                    raise ValueError("Incomplete response body.")

            remaining()

            return ProtectedResponse(
                response.status,
                response_headers,
                bytes(data)
            )

        finally:
            try:
                if response is not None:
                    response.close()
            finally:
                connection.close()
