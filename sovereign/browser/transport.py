"""Bounded, DNS-pinned HTTPS transport for public browser resources."""

import http.client
import ipaddress
import socket
import ssl

from dataclasses import dataclass
from time import monotonic

from sovereign.browser.policy import BrowserPolicy


@dataclass(frozen=True, slots=True)
class TransportResponse:
    status: int
    headers: tuple
    body: bytes
    peer_ip: str


def validate_address(address):
    ip = ipaddress.ip_address(address)

    if (
        not ip.is_global
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_unspecified
        or getattr(ip, "ipv4_mapped", None) is not None
        or getattr(ip, "scope_id", None) is not None
        or getattr(ip, "sixtofour", None) is not None
        or getattr(ip, "teredo", None) is not None
    ):
        raise PermissionError("Unsafe transport address.")

    return ip


class PinnedHTTPSConnection(http.client.HTTPSConnection):

    def __init__(self, host, address, timeout):
        self.address = validate_address(address)

        super().__init__(
            host,
            port=443,
            timeout=timeout,
            context=ssl.create_default_context()
        )

    def connect(self):
        family = (
            socket.AF_INET6
            if self.address.version == 6
            else socket.AF_INET
        )

        raw = socket.socket(
            family,
            socket.SOCK_STREAM
        )

        try:
            raw.settimeout(self.timeout)

            destination = (
                (str(self.address), 443, 0, 0)
                if self.address.version == 6
                else (str(self.address), 443)
            )

            raw.connect(destination)

            peer = ipaddress.ip_address(
                raw.getpeername()[0]
            )

            if peer != self.address:
                raise PermissionError(
                    "Unexpected network peer."
                )

            self.sock = self._context.wrap_socket(
                raw,
                server_hostname=self.host
            )

        except BaseException:
            raw.close()
            raise


class SecureTransport:

    MAX_BODY_BYTES = 8 * 1024 * 1024
    MAX_HEADER_BYTES = 65536
    CHUNK_BYTES = 65536
    TIMEOUT_SECONDS = 15

    def fetch(self, url, method="GET", *, deadline=None, redirect_metadata=False):
        external_deadline = deadline
        deadline = min(deadline, monotonic() + self.TIMEOUT_SECONDS) if deadline is not None else monotonic() + self.TIMEOUT_SECONDS

        def remaining_time():
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError("HTTPS deadline exceeded.")
            return remaining

        remaining_time()

        if method not in {"GET", "HEAD"}:
            raise PermissionError("Method denied.")

        parsed = BrowserPolicy.validate(url)

        addresses = BrowserPolicy.resolve_public(url)

        if not addresses:
            raise PermissionError("No public addresses.")

        validated = [
            validate_address(address)
            for address in addresses
        ]

        # Prefer IPv4 for initial Windows compatibility.
        validated.sort(
            key=lambda ip: (ip.version, int(ip))
        )

        address = str(validated[0])

        target = parsed.path or "/"

        if parsed.query:
            target += "?" + parsed.query

        remaining_time()

        connection = PinnedHTTPSConnection(
            parsed.hostname,
            address,
            self.TIMEOUT_SECONDS if external_deadline is None else remaining_time()
        )

        response = None

        try:
            connection.request(
                method,
                target,
                headers={
                    "Host": parsed.hostname,
                    "Accept": "*/*",
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                    "User-Agent": "SOVEREIGN/0.2"
                }
            )

            remaining_time()
            if connection.sock is not None:
                connection.sock.settimeout(remaining_time())
            response = connection.getresponse()
            remaining_time()

            if 300 <= response.status < 400 and redirect_metadata is not True:
                raise PermissionError(
                    "Redirect response denied."
                )

            headers = tuple(response.getheaders())

            header_size = sum(
                len(name) + len(value) + 4
                for name, value in headers
            )

            if header_size > self.MAX_HEADER_BYTES:
                raise ValueError("Response headers too large.")

            if 300 <= response.status < 400:
                locations = [v for k,v in headers if k.lower() == "location"]
                if response.status not in {301,302,303,307,308} or len(locations) != 1:
                    raise PermissionError("Invalid redirect.")
                location = locations[0]
                if not location or len(location)>4096 or any(ord(c)<=32 or ord(c)==127 or c=="\\" for c in location):
                    raise PermissionError("Unsafe redirect location.")
                return TransportResponse(response.status, (("Location", location),), b"", address)

            lengths = [
                value.strip()
                for name, value in headers
                if name.lower() == "content-length"
            ]

            transfers = [
                value.strip().lower()
                for name, value in headers
                if name.lower() == "transfer-encoding"
            ]

            if len(lengths) > 1:
                raise ValueError("Ambiguous content length.")

            if transfers and lengths:
                raise ValueError("Ambiguous response framing.")

            if transfers and transfers != ["chunked"]:
                raise ValueError("Unsupported transfer encoding.")

            if lengths:
                if not lengths[0].isascii() or not lengths[0].isdigit():
                    raise ValueError("Invalid content length.")

                if int(lengths[0]) > self.MAX_BODY_BYTES:
                    raise ValueError("Response body too large.")

            encodings = [
                value.strip().lower()
                for name, value in headers
                if name.lower() == "content-encoding"
            ]

            if encodings and encodings != ["identity"]:
                raise ValueError("Compressed response denied.")

            body = bytearray()

            if method != "HEAD":
                while True:

                    if monotonic() >= deadline:
                        raise TimeoutError(
                            "Response deadline exceeded."
                        )

                    remaining = (
                        self.MAX_BODY_BYTES - len(body)
                    )

                    if connection.sock is not None:
                        connection.sock.settimeout(remaining_time())
                    chunk = response.read1(
                        min(self.CHUNK_BYTES, remaining + 1)
                    )

                    if not chunk:
                        break

                    body.extend(chunk)

                    if len(body) > self.MAX_BODY_BYTES:
                        raise ValueError(
                            "Response body too large."
                        )

                if (
                    lengths
                    and response.status not in {204, 304}
                    and len(body) != int(lengths[0])
                ):
                    raise ValueError("Incomplete response body.")

            remaining_time()
            return TransportResponse(
                status=response.status,
                headers=headers,
                body=bytes(body),
                peer_ip=address
            )

        finally:
            try:
                if response is not None:
                    response.close()
            finally:
                connection.close()
