import threading
import unittest
import urllib.error
import urllib.request

from http.server import BaseHTTPRequestHandler, HTTPServer

from sovereign.intelligence.transport import (
    build_local_opener,
)


class RedirectServer(BaseHTTPRequestHandler):

    def do_GET(self):
        self.server.visited.append(self.path)

        if self.path.startswith("/redirect/"):
            status = int(self.path.rsplit("/", 1)[1])

            self.send_response(status)
            self.send_header("Location", "/destination")
            self.end_headers()
            return

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, *args):
        pass


class InferenceTransportTests(unittest.TestCase):

    def setUp(self):
        self.server = HTTPServer(
            ("127.0.0.1", 0),
            RedirectServer,
        )

        self.server.visited = []

        self.thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )

        self.thread.start()
        self.addCleanup(self.cleanup_server)

        self.base = (
            f"http://127.0.0.1:"
            f"{self.server.server_port}"
        )

        self.opener = build_local_opener()

    def cleanup_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def test_normal_local_request(self):
        with self.opener.open(
            self.base + "/normal",
            timeout=5,
        ) as response:
            self.assertEqual(response.read(), b"OK")

    def check_redirect(self, status):
        path = f"/redirect/{status}"

        with self.assertRaises(
            urllib.error.HTTPError
        ) as error:
            self.opener.open(
                self.base + path,
                timeout=5,
            )

        try:
            self.assertEqual(error.exception.code, status)
            self.assertEqual(self.server.visited, [path])
        finally:
            error.exception.close()

    def test_redirect_301(self):
        self.check_redirect(301)

    def test_redirect_302(self):
        self.check_redirect(302)

    def test_redirect_303(self):
        self.check_redirect(303)

    def test_redirect_307(self):
        self.check_redirect(307)

    def test_redirect_308(self):
        self.check_redirect(308)

    def test_no_active_proxy(self):
        proxies = [
            handler
            for handler in self.opener.handlers
            if isinstance(
                handler,
                urllib.request.ProxyHandler,
            )
        ]

        self.assertTrue(
            all(not handler.proxies for handler in proxies)
        )


if __name__ == "__main__":
    unittest.main()
