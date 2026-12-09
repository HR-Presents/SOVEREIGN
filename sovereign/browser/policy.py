import ipaddress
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

        if any(ord(char) <= 32 for char in url):
            raise PermissionError("Unsafe URL characters.")

        if "\\" in url:
            raise PermissionError("Backslashes are not permitted.")

        parsed = urlsplit(url)

        if parsed.scheme != "https":
            raise PermissionError("Only HTTPS navigation is permitted.")

        if parsed.username or parsed.password:
            raise PermissionError("Embedded credentials denied.")

        if parsed.port not in {None, 443}:
            raise PermissionError("Nonstandard port denied.")

        host = parsed.hostname

        if not host:
            raise ValueError("Missing hostname.")

        host = host.rstrip(".").lower()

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

            if not ip.is_global or ip.is_multicast:
                raise PermissionError(
                    "Non-public network destination denied."
                )

        return addresses
