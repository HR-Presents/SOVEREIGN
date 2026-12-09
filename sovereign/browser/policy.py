import ipaddress
import re
import socket

from urllib.parse import urlsplit


class BrowserPolicy:

    MAX_URL_LENGTH = 4096

    @classmethod
    def validate(cls, url):

        if not isinstance(url, str):
            raise ValueError("Invalid URL.")

        if not url or len(url) > cls.MAX_URL_LENGTH:
            raise ValueError("Invalid URL length.")

        if any(ord(char) <= 32 or ord(char) == 127 for char in url):
            raise PermissionError("Unsafe URL characters.")

        if "\\" in url:
            raise PermissionError("Backslashes are not permitted.")

        parsed = urlsplit(url)

        if parsed.scheme != "https":
            raise PermissionError("Only HTTPS navigation is permitted.")

        if parsed.username is not None or parsed.password is not None:
            raise PermissionError("Embedded credentials denied.")

        if parsed.port not in {None, 443}:
            raise PermissionError("Nonstandard port denied.")

        host = parsed.hostname

        if not host:
            raise ValueError("Missing hostname.")

        if not host.isascii() or host.endswith("."):
            raise PermissionError("Noncanonical hostname denied.")

        host = host.lower()

        if len(host) > 253:
            raise PermissionError("Hostname too long.")

        labels = host.split(".")

        if any(
            not re.fullmatch(
                r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",
                label
            )
            for label in labels
        ):
            raise PermissionError("Invalid hostname label.")

        if not re.fullmatch(r"[a-z][a-z0-9-]*", labels[-1]):
            raise PermissionError("Ambiguous numeric hostname denied.")

        if re.fullmatch(r"0x[0-9a-f]+", labels[-1]):
            raise PermissionError("Ambiguous numeric hostname denied.")

        if parsed.netloc.lower() not in {host, host + ":443"}:
            raise PermissionError("Noncanonical authority denied.")

        if "." not in host or host.endswith(
            (".local", ".localhost", ".internal", ".home.arpa")
        ):
            raise PermissionError("Local hostname denied.")

        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise PermissionError("Direct IP navigation denied.")

        return parsed

    @classmethod
    def resolve_public(cls, url):

        parsed = cls.validate(url)

        records = socket.getaddrinfo(
            parsed.hostname,
            443,
            type=socket.SOCK_STREAM
        )

        addresses = {
            record[4][0]
            for record in records
        }

        if not addresses:
            raise RuntimeError("Hostname resolution failed.")

        for address in addresses:

            ip = ipaddress.ip_address(address)

            if (
                not ip.is_global
                or ip.is_multicast
                or ip.is_reserved
                or ip.is_loopback
                or ip.is_link_local
                or getattr(ip, "ipv4_mapped", None) is not None
            ):
                raise PermissionError(
                    "Non-public network destination denied."
                )

        return addresses
