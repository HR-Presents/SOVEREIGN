"""Integration smoke test using the official engine and a disposable Ollama fixture."""
import dataclasses
import functools
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import launch
from sovereign.intelligence import engine
from sovereign.memory import store


class OllamaFixture(BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path == "/api/tags"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"models":[{"name":"qwen3.5:2b"}]}')

    def do_POST(self):
        assert self.path == "/api/chat"
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert request["messages"][-1]["content"] == "Bridge smoke test"
        assert request["model"] == "qwen3.5:2b"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"message":{"content":"fixture text"},"done":false}\n{"done":true}\n')


def run():
    factory = functools.partial(launch.Handler, directory=launch.DIST)
    with (TemporaryDirectory() as folder,
          ThreadingHTTPServer(("127.0.0.1", 0), OllamaFixture) as ollama,
          ThreadingHTTPServer(("127.0.0.1", 0), factory) as bridge):
        config = dataclasses.replace(launch.settings, data_directory=Path(folder),
                                     ollama_url=f"http://127.0.0.1:{ollama.server_port}")
        launch.settings = engine.settings = store.settings = config
        class NoHistory:
            def recent_messages(self):
                return []

            def relevant_context(self, _):
                return ""

            def save_turn(self, *_):
                pass

        launch.ENGINE = engine.IntelligenceEngine(memory=NoHistory())
        store.MemoryStore().remember("Use keyboard shortcuts.")
        bridge.expected_host = f"127.0.0.1:{bridge.server_port}"
        for server in (ollama, bridge):
            Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://{bridge.expected_host}"
        try:
            with urlopen(base + "/_sovereign/health", timeout=4) as response:
                assert json.load(response)["state"] == "ready"
            with urlopen(base + "/_sovereign/memory", timeout=4) as response:
                assert json.load(response)[0]["content"] == "Use keyboard shortcuts."
            for origin in ("https://example.invalid", base):
                request = Request(base + "/_sovereign/chat",
                                  json.dumps({"prompt": "Bridge smoke test"}).encode(),
                                  {"Origin": origin, "Content-Type": "application/json"})
                try:
                    with urlopen(request, timeout=4) as response:
                        assert origin == base
                        assert [json.loads(line) for line in response] == [
                            {"type": "delta", "text": "fixture text"}, {"type": "done"}]
                except HTTPError as error:
                    assert origin != base and error.code == 403
            def request(path, payload, content_type, origin=base):
                return urlopen(Request(base + path, payload, {
                    "Origin": origin, "Content-Type": content_type,
                }), timeout=4)

            with request("/_sovereign/chat", b'{"prompt":"recall keyboard"}', "application/json") as response:
                result = [json.loads(line) for line in response]
                assert "Use keyboard shortcuts." in result[0]["text"]
                assert result[-1]["type"] == "done"
            with (patch.object(launch.voice_runtime, "capabilities", return_value={"input": True, "output": True}),
                  patch.object(launch.voice_runtime, "transcribe", return_value="Spoken fixture") as transcribe,
                  patch.object(launch.voice_runtime, "synthesize", return_value=b"RIFFfixture") as synthesize):
                with request("/_sovereign/transcribe", b"\x00\x00" * 512, "application/octet-stream") as response:
                    assert json.load(response) == {"text": "Spoken fixture"}
                transcribe.assert_called_once()
                with request("/_sovereign/speak", b'{"text":"Test speech"}', "application/json") as response:
                    assert response.headers.get_content_type() == "audio/wav"
                    assert response.read() == b"RIFFfixture"
                synthesize.assert_called_once_with("Test speech")
                try:
                    request("/_sovereign/transcribe", b"\x00", "application/octet-stream")
                except HTTPError as error:
                    assert error.code == 400
                else:
                    raise AssertionError("Invalid PCM was accepted.")
        finally:
            for server in (bridge, ollama):
                server.shutdown()
    print("Bridge checks passed: health, SQLite recall, cross-origin rejection, streaming against Ollama fixture, memory command, voice transport fixtures.")


if __name__ == "__main__":
    run()
