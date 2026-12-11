"""Serve the built UI alongside the official SOVEREIGN Python package."""
import argparse
import functools
import json
import sqlite3
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
import urllib.request

from sovereign.config import settings
from sovereign.intelligence.engine import IntelligenceEngine
from sovereign.memory.store import MemoryStore
from sovereign.memory.service import MemoryService, parse_memory_command

import voice_runtime

DIST = Path(__file__).resolve().parent / "dist"
LOCK = Lock()
ENGINE = None


def status():
    models = []
    state = "offline"
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{settings.ollama_url}/api/tags", timeout=2) as response:
            models = [item["name"] for item in json.load(response)["models"]]
        state = "ready" if settings.llm_model in models else "missing"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"state": state, "model": settings.llm_model, "models": models, "voice": voice_runtime.capabilities()}


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'")
        super().end_headers()

    def trusted(self, mutation=False):
        origins = ("http://" + self.server.expected_host,)
        origin = self.headers.get("Origin")
        return (self.headers.get("Host") == self.server.expected_host
                and self.headers.get("Sec-Fetch-Site") not in ("cross-site", "same-site")
                and (origin in origins if mutation else origin is None or origin in origins))

    def send_json(self, value, status_code=200):
        payload = json.dumps(value).encode()
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if not self.trusted():
            return self.send_error(403)
        if self.path == "/_sovereign/health":
            return self.send_json(status())
        if self.path == "/_sovereign/memory":
            try:
                return self.send_json([dict(item) for item in MemoryStore().list_memories(limit=100)])
            except (OSError, sqlite3.Error, ValueError):
                return self.send_json({"error": "Memory unavailable"}, 503)
        return super().do_GET()

    def do_POST(self):
        global ENGINE
        if not self.trusted(mutation=True):
            return self.send_error(403)
        if self.path in {"/_sovereign/transcribe", "/_sovereign/speak"}:
            return self.voice()
        if self.path != "/_sovereign/chat":
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 32768:
                return self.send_error(400)
            payload = json.loads(self.rfile.read(size))
            prompt = payload.get("prompt") if isinstance(payload, dict) else None
            if not isinstance(prompt, str) or not 0 < len(prompt.strip()) <= 8000:
                return self.send_error(400)
        except (ValueError, UnicodeError):
            return self.send_error(400)
        if not LOCK.acquire(blocking=False):
            return self.send_error(409)
        stream = None
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.end_headers()
            try:
                command = parse_memory_command(prompt)
                if command:
                    if command[0] == "forget":
                        self.event({"type": "error", "message": "Use the terminal to review and delete saved memories."})
                        return
                    result = MemoryService().execute(command)
                    entries = result.get("memories", [])
                    text = result["message"]
                    if entries:
                        text += "\n\n" + "\n".join(f"• {item['content']}" for item in entries)
                    self.event({"type": "delta", "text": text})
                    self.event({"type": "done"})
                    return
                if ENGINE is None:
                    ENGINE = IntelligenceEngine()
                stream = ENGINE.stream(prompt)
                for text in stream:
                    self.event({"type": "delta", "text": text})
                self.event({"type": "done"})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                self.event({"type": "error", "message": "Local model could not finish this response."})
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            try:
                if stream is not None:
                    stream.close()
            finally:
                LOCK.release()

    def voice(self):
        capture = self.path.endswith("/transcribe")
        expected = "application/octet-stream" if capture else "application/json"
        if self.headers.get_content_type() != expected:
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_error(400)
        if not 0 < size <= (960000 if capture else 8192) or (capture and size % 2):
            return self.send_error(400)
        if not voice_runtime.capabilities()["input" if capture else "output"]:
            return self.send_json({"error": "Local voice dependencies or model assets are missing."}, 503)
        if not voice_runtime.SPEECH_LOCK.acquire(blocking=False):
            return self.send_json({"error": "Local speech is busy. Try again shortly."}, 409)
        try:
            payload = self.rfile.read(size)
            if capture:
                return self.send_json({"text": voice_runtime.transcribe(payload)})
            value = json.loads(payload)
            text = value.get("text") if isinstance(value, dict) else None
            if not isinstance(text, str) or not 0 < len(text.strip()) <= 2000:
                return self.send_error(400)
            audio = voice_runtime.synthesize(text)
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(audio)))
            self.end_headers()
            self.wfile.write(audio)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self.send_json({"error": "Local speech processing failed. Check the installed voice assets."}, 503)
        finally:
            voice_runtime.SPEECH_LOCK.release()

    def event(self, value):
        self.wfile.write((json.dumps(value) + "\n").encode())
        self.wfile.flush()


def serve(port):
    if not (DIST / "index.html").is_file():
        raise SystemExit("Build the frontend with npm run build first.")
    factory = functools.partial(Handler, directory=DIST)
    with ThreadingHTTPServer(("127.0.0.1", port), factory) as server:
        server.expected_host = f"127.0.0.1:{server.server_port}"
        print(f"SOVEREIGN at http://{server.expected_host}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    serve(parser.parse_args().port)
