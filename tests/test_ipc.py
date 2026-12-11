import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from queue import Queue
from threading import Thread

from sovereign.ipc import MAX_FRAME, VERSION


BOOTSTRAP = """
from pathlib import Path
import sys
from sovereign.config import settings
from sovereign.ipc import main
from sovereign.session import RuntimeSession

root = Path(sys.argv[1])
object.__setattr__(settings, "data_directory", root / "data")
object.__setattr__(settings, "log_directory", root / "logs")
if sys.argv[2] == "voice":
    def transcribe(self, turn):
        turn.state("listening")
        turn.emit("voice.amplitude", peak=0.5)
        turn.state("transcribing")
        return 'Create a workspace file named sample.txt containing exactly "hello".'
    RuntimeSession.transcribe = transcribe
    RuntimeSession.speak = lambda *args: None
if sys.argv[2] == "chat":
    from time import sleep
    def stream(self, text):
        yield "first"
        sleep(0.6)
        yield "second"
    from sovereign.intelligence.engine import IntelligenceEngine
    IntelligenceEngine.stream = stream
if sys.argv[2] == "step_boundary":
    from time import sleep
    from sovereign.ipc import Turn
    original_state = Turn.state
    def state(self, name, **details):
        original_state(self, name, **details)
        if name == "executing" and details.get("step") == 2:
            sleep(0.6)
    Turn.state = state
if sys.argv[2] == "timeout":
    import sovereign.ipc
    sovereign.ipc.TURN_SECONDS = 0
if sys.argv[2] == "stdio":
    def models(self):
        return {"ambient_stdin_closed": sys.stdin.read(1) == ""}
    RuntimeSession.models = models
if sys.argv[2] == "speaker_failure":
    RuntimeSession.speak = lambda *args: False
main()
"""


class Client:
    def __init__(self, process):
        self.process = process
        self.sequence = 0
        self.frames = Queue()
        self.events = []
        self.responses = {}
        self.reader = Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        for frame in self.process.stdout:
            self.frames.put(frame)
        self.frames.put(None)

    def send(self, data):
        self.process.stdin.write(data)
        self.process.stdin.flush()

    def receive(self):
        self.accept(self.frames.get(timeout=10))

    def receive_nowait(self):
        self.accept(self.frames.get_nowait())

    def accept(self, frame):
        if frame is None:
            raise AssertionError(f"Unexpected EOF. Worker stderr: {self.process.stderr.read()!r}")
        message = json.loads(frame)
        if message["v"] != VERSION:
            raise AssertionError(f"Unexpected protocol version. Frame: {message}")
        if "event" in message:
            self.events.append(message)
        else:
            self.responses[message["id"]] = message

    def request(self, method, params=None, version=VERSION):
        self.sequence += 1
        identifier = str(self.sequence)
        self.send(json.dumps({
            "v": version, "id": identifier, "method": method, "params": params or {},
        }).encode() + b"\n")
        while identifier not in self.responses:
            self.receive()
        return self.responses.pop(identifier)

    def event(self, name, turn_id):
        while True:
            for index, event in enumerate(self.events):
                if event["event"] == name and event["turn_id"] == turn_id:
                    return self.events.pop(index)["data"]
            self.receive()

    def start(self, mode, **params):
        return self.request("turn.start", {"mode": mode, **params})["result"]["turn_id"]

    def turn(self, mode, **params):
        return self.event("turn.finished", self.start(mode, **params))


class PipeContractTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    @contextmanager
    def worker(self, fixture=""):
        with subprocess.Popen(
            [sys.executable, "-c", BOOTSTRAP, str(self.root), fixture],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ) as process:
            client = Client(process)
            try:
                yield client
            finally:
                process.stdin.close()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
                client.reader.join(timeout=2)

    def test_health_capabilities_and_shutdown(self):
        with self.worker() as client:
            health = client.request("runtime.health")["result"]
            self.assertIsNone(health["active_turn_id"])
            self.assertGreaterEqual(health["uptime_seconds"], 0)
            tools = client.request("runtime.capabilities")["result"]["scoped_tools"]
            self.assertIn("current_time", {tool["name"] for tool in tools})
            self.assertEqual(client.request("runtime.shutdown")["result"], {})
            self.assertEqual(client.process.wait(timeout=10), 0)

    def test_library_stdin_is_separate_from_the_protocol(self):
        with self.worker("stdio") as client:
            result = client.turn("models")
            self.assertTrue(result["models"]["ambient_stdin_closed"])
            self.assertIn("result", client.request("runtime.health"))

    def test_speaker_check_reports_playback_failure(self):
        with self.worker("speaker_failure") as client:
            self.assertEqual(client.turn("speaker")["status"], "failed")

    def test_invalid_frames_cannot_enter_execution(self):
        with self.worker() as client:
            self.assertEqual(client.request("turn.start", version=True)["error"]["code"], "unsupported_version")
            self.assertEqual(client.request("tool.execute")["error"]["code"], "unknown_method")
            params = {"mode": "task", "text": "Open Notepad", "tool": "open_app"}
            self.assertEqual(client.request("turn.start", params)["error"]["code"], "invalid_params")
            client.send(b'{"v":1,"v":1}\n')
            client.receive()
            self.assertEqual(client.responses.pop(None)["error"]["code"], "invalid_json")
            client.send(b"x" * (MAX_FRAME + 1))
            client.receive()
            self.assertEqual(client.responses.pop(None)["error"]["code"], "invalid_frame")
            self.assertEqual(client.process.wait(timeout=10), 0)

    def test_verified_task_progress_and_history(self):
        with self.worker() as client:
            turn = client.start("task", text="What is the local time then tell me the operating system")
            result = client.event("turn.finished", turn)
            self.assertEqual(result["status"], "completed")
            self.assertEqual([step["tool"] for step in result["steps"]], ["current_time", "system_info"])
            events = [event for event in client.events if event["turn_id"] == turn]
            self.assertEqual(
                [event["data"]["state"] for event in events if event["event"] == "turn.state"],
                ["planning", "executing", "verifying", "executing", "verifying"],
            )
            self.assertEqual(
                [event["data"]["status"] for event in events if event["event"] == "task.step"],
                ["completed", "completed"],
            )
            history = client.turn("history")["tasks"]
            self.assertEqual(history[0]["verified"], 1)

    def test_unsupported_task_remains_unsupported(self):
        with self.worker() as client:
            result = client.turn("task", text='If you can, open Notepad and browse example.com')
            self.assertEqual(result["status"], "unsupported")

    def test_memory_survives_process_restart(self):
        with self.worker() as client:
            saved = client.turn("memory", text="Remember that I prefer jasmine tea")
            self.assertEqual(saved["status"], "completed")
        with self.worker() as client:
            recalled = client.turn("memory", text="Recall my jasmine preference")
            self.assertEqual(recalled["memory"]["memories"][0]["content"], "I prefer jasmine tea")
            state = client.turn("memory", text="enable conversation history")
            self.assertTrue(state["settings"]["conversation_history_enabled"])

    def test_voice_requires_fresh_native_permission_for_writes(self):
        with self.worker("voice") as client:
            turn = client.start("voice")
            permission = client.event("permission.request", turn)
            self.assertEqual(permission["actions"], ["save_document"])
            path = self.root / "data" / "workspace" / "sample.txt"
            self.assertFalse(path.exists())
            decision = {"turn_id": turn, "permission_id": "stale", "allow": True}
            response = client.request("permission.resolve", decision)
            self.assertEqual(response["error"]["code"], "permission_not_pending")
            decision["permission_id"] = permission["permission_id"]
            client.request("permission.resolve", decision)
            result = client.event("turn.finished", turn)
            self.assertEqual(result["status"], "completed")
            self.assertEqual(path.read_text(encoding="utf-8"), "hello")
            audit = (self.root / "logs" / "agent_audit.jsonl").read_text(encoding="utf-8")
            self.assertNotIn("hello", audit)
            self.assertNotIn("sample.txt", audit)

    def test_muting_cancels_pending_voice_and_blocks_activation(self):
        with self.worker("voice") as client:
            turn = client.start("voice")
            permission = client.event("permission.request", turn)
            client.request("voice.mute", {"muted": True})
            decision = {"turn_id": turn, "permission_id": permission["permission_id"], "allow": True}
            client.request("permission.resolve", decision)
            self.assertEqual(client.event("turn.finished", turn)["status"], "cancelled")
            self.assertFalse((self.root / "data" / "workspace" / "sample.txt").exists())
            self.assertEqual(client.turn("history")["tasks"][0]["outcome"], "cancelled")
            response = client.request("turn.start", {"mode": "voice"})
            self.assertEqual(response["error"]["code"], "microphone_muted")

    def test_cancel_stops_stream_and_releases_execution_lane(self):
        with self.worker("chat") as client:
            turn = client.start("chat", text="Tell me about tea.")
            self.assertEqual(client.event("chat.delta", turn)["text"], "first")
            self.assertEqual(client.request("turn.start", {"mode": "history"})["error"]["code"], "busy")
            self.assertIn("result", client.request("turn.cancel", {"turn_id": turn}))
            self.assertEqual(client.event("turn.finished", turn)["status"], "cancelled")
            self.assertFalse(any(event["event"] == "chat.delta" for event in client.events))
            self.assertEqual(client.turn("history")["status"], "completed")

    def test_cancel_preserves_verified_steps_and_skips_remaining_work(self):
        with self.worker("step_boundary") as client:
            turn = client.start("task", text="What is the local time then tell me the operating system")
            for _ in range(4):
                state = client.event("turn.state", turn)
            self.assertEqual((state["state"], state["step"]), ("executing", 2))
            client.request("turn.cancel", {"turn_id": turn})
            result = client.event("turn.finished", turn)
            self.assertEqual(result["status"], "cancelled")
            self.assertEqual([step["tool"] for step in result["steps"]], ["current_time"])
            history = client.turn("history")["tasks"]
            self.assertEqual(history[0]["outcome"], "cancelled")

    def test_expired_budget_does_not_run_a_task(self):
        with self.worker("timeout") as client:
            result = client.turn("task", text='Create a workspace file named sample.txt containing exactly "hello".')
            self.assertEqual(result["status"], "timed_out")
            self.assertFalse((self.root / "data" / "workspace" / "sample.txt").exists())
