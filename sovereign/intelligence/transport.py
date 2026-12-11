"""Protected HTTP transport for local inference."""

import urllib.request
from urllib.parse import urlsplit


def validate_local_endpoint(url):
    """Permit only numeric IPv4 loopback HTTP endpoints."""

    if not isinstance(url, str) or not url:
        raise PermissionError("Invalid inference endpoint.")

    if any(ord(char) <= 32 or ord(char) == 127 for char in url):
        raise PermissionError("Invalid endpoint characters.")

    if "\\" in url:
        raise PermissionError("Invalid endpoint separator.")

    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as error:
        raise PermissionError("Invalid endpoint.") from error

    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or parsed.username is not None
        or parsed.password is not None
        or port is None
        or not 1 <= port <= 65535
        or parsed.fragment
        or parsed.netloc != f"127.0.0.1:{port}"
    ):
        raise PermissionError(
            "Non-local inference endpoint denied."
        )

    return url


class NoInferenceRedirect(
    urllib.request.HTTPRedirectHandler
):

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        return None


class LocalEndpointGuard(
    urllib.request.BaseHandler
):

    handler_order = 100

    def default_open(self, request):
        validate_local_endpoint(request.full_url)
        return None


def build_local_opener():
    """Restrict inference to local HTTP without redirects."""

    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        NoInferenceRedirect(),
        LocalEndpointGuard(),
    )
