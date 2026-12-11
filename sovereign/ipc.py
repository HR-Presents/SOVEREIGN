"""Versioned local protocol over pipes inherited from the native process."""

import json
import os
import re
import stat
import sys
from dataclasses import dataclass, field
from queue import Queue
from threading import Event, Lock, Thread
from time import monotonic, process_time
from uuid import uuid4

from sovereign.config import settings
from sovereign.session import RuntimeSession


VERSION = 1
MAX_FRAME = 16 * 1024
TURN_SECONDS = 180
PERMISSION_SECONDS = 30
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}")


class RequestError(Exception):
    pass


@dataclass
class PendingPermission:
    id: str
    expires_at: float
    ready: Event = field(default_factory=Event)
    allowed: bool = False


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields


def invalid_constant(_value):
    raise ValueError("Invalid JSON constant")


def decode(frame):
    return json.loads(
        frame.decode("utf-8"), object_pairs_hook=unique_fields,
        parse_constant=invalid_constant,
    )


class Turn:
    def __init__(self, mode, publish):
        self.id = uuid4().hex
        self.mode = mode
        self.publish = publish
        self.deadline = monotonic() + TURN_SECONDS
        self.cancelled = Event()
        self.pending_permission = None

    def stop_reason(self):
        if self.cancelled.is_set():
            return "cancelled"
        if monotonic() >= self.deadline:
            return "timed_out"
        return None

    def emit(self, event, **data):
        self.publish({"event": event, "turn_id": self.id, "data": data})

    def state(self, state, **details):
        self.emit("turn.state", state=state, **details)


class PipeRuntime:
    def __init__(self, output, session=None):
        self.output = output
        self.session = session or RuntimeSession()
        self.write_lock = Lock()
        self.state_lock = Lock()
        self.started = monotonic()
        self.active = None
        self.pending = Queue()
        self.closed = False
        self.muted = False

    def send(self, message):
        frame = json.dumps({"v": VERSION, **message}, ensure_ascii=True, allow_nan=False)
        with self.write_lock:
            self.output.write(frame.encode("ascii") + b"\n")
            self.output.flush()

    def reply(self, request_id, **payload):
        self.send({"id": request_id, **payload})

    def require_permission(self, turn, transcript, actions):
        pending = PendingPermission(uuid4().hex, monotonic() + PERMISSION_SECONDS)
        with self.state_lock:
            if turn.stop_reason() or self.closed:
                return False
            turn.pending_permission = pending
            turn.state("waiting_for_authorization")
            turn.emit(
                "permission.request", permission_id=pending.id,
                transcript=transcript, actions=actions,
                expires_in_seconds=PERMISSION_SECONDS,
            )
        while (
            not pending.ready.is_set()
            and not turn.stop_reason()
            and (remaining := pending.expires_at - monotonic()) > 0
        ):
            pending.ready.wait(min(0.1, remaining))
        with self.state_lock:
            turn.pending_permission = None
            return pending.allowed and not turn.stop_reason() and not self.closed

    def run_turn(self, turn, mode, text):
        try:
            result = self.session.run(turn, mode, text, self.require_permission)
        except Exception as error:
            print(f"[IPC] Turn failed: {type(error).__name__}", file=sys.stderr)
            result = {"status": "failed", "code": "operation_failed"}
        with self.state_lock:
            if reason := turn.stop_reason():
                result = {**result, "status": reason}
            self.active = None
            if not self.closed:
                turn.emit("turn.finished", **result)

    def work(self):
        # Audio and desktop automation stay on one OS thread for the session.
        try:
            while (job := self.pending.get()) is not None:
                self.run_turn(*job)
        finally:
            cleanup = getattr(self.session, "close", None)
            if callable(cleanup):
                cleanup()

    def dispatch(self, request_id, method, params):
        if method == "runtime.health" and not params:
            self.reply(request_id, result={
                "version": settings.version,
                "uptime_seconds": round(monotonic() - self.started, 3),
                "process_cpu_seconds": round(process_time(), 3),
                "logical_processors": os.cpu_count(),
                "active_turn_id": self.active.id if self.active else None,
                "microphone_muted": self.muted,
            })
            return
        if method == "runtime.capabilities" and not params:
            self.reply(request_id, result=self.session.capabilities())
            return
        if method == "runtime.shutdown" and not params:
            self.reply(request_id, result={})
            self.closed = True
            return
        if method == "voice.mute" and set(params) == {"muted"} and type(params["muted"]) is bool:
            self.muted = params["muted"]
            if self.muted and self.active and self.active.mode == "voice":
                self.active.cancelled.set()
            self.reply(request_id, result={"muted": self.muted})
            return
        if method == "turn.cancel" and set(params) == {"turn_id"}:
            if not self.active or params["turn_id"] != self.active.id:
                raise RequestError("turn_not_active")
            self.active.cancelled.set()
            self.reply(request_id, result={"turn_id": self.active.id})
            return
        if method == "permission.resolve" and set(params) == {"turn_id", "permission_id", "allow"}:
            if type(params["allow"]) is not bool:
                raise RequestError("invalid_params")
            if not self.active or params["turn_id"] != self.active.id:
                raise RequestError("permission_not_pending")
            pending = self.active.pending_permission
            if (
                not pending or pending.id != params["permission_id"]
                or pending.ready.is_set() or monotonic() >= pending.expires_at
                or self.active.stop_reason()
            ):
                raise RequestError("permission_not_pending")
            pending.allowed = params["allow"]
            pending.ready.set()
            self.reply(request_id, result={})
            return
        if method != "turn.start":
            raise RequestError("invalid_params" if method in {
                "runtime.health", "runtime.capabilities", "runtime.shutdown",
                "voice.mute", "turn.cancel", "permission.resolve",
            } else "unknown_method")

        mode = params.get("mode")
        text = params.get("text")
        if mode in ("chat", "task", "memory"):
            if (
                set(params) != {"mode", "text"} or not isinstance(text, str)
                or not text.strip() or len(text) > 2000 or "\x00" in text
                or any(0xD800 <= ord(char) <= 0xDFFF for char in text)
            ):
                raise RequestError("invalid_params")
        elif mode not in ("voice", "speaker", "history", "reset", "models") or set(params) != {"mode"}:
            raise RequestError("invalid_params")

        if self.active is not None:
            raise RequestError("busy")
        if mode == "voice" and self.muted:
            raise RequestError("microphone_muted")
        turn = Turn(mode, self.send)
        self.active = turn
        self.reply(request_id, result={"turn_id": turn.id})
        self.pending.put((turn, mode, text))

    def receive(self, frame):
        request_id = None
        try:
            request = decode(frame)
            if not isinstance(request, dict):
                raise RequestError("invalid_request")
            candidate = request.get("id")
            if isinstance(candidate, str) and IDENTIFIER.fullmatch(candidate):
                request_id = candidate
            if request_id is None or set(request) != {"v", "id", "method", "params"}:
                raise RequestError("invalid_request")
            if type(request["v"]) is not int or request["v"] != VERSION:
                raise RequestError("unsupported_version")
            if not isinstance(request["method"], str) or not isinstance(request["params"], dict):
                raise RequestError("invalid_request")
            with self.state_lock:
                self.dispatch(request_id, request["method"], request["params"])
        except (ValueError, RecursionError):
            self.reply(request_id, error={"code": "invalid_json"})
        except RequestError as error:
            self.reply(request_id, error={"code": str(error)})

    def serve(self, stream):
        worker = Thread(target=self.work, name="sovereign-turn")
        worker.start()
        try:
            while not self.closed:
                frame = stream.readline(MAX_FRAME + 1)
                if not frame:
                    break
                if len(frame) > MAX_FRAME or not frame.endswith(b"\n"):
                    self.reply(None, error={"code": "invalid_frame"})
                    break
                self.receive(frame)
        finally:
            with self.state_lock:
                self.closed = True
                if self.active:
                    self.active.cancelled.set()
            self.pending.put(None)
            worker.join()


def main():
    input_fd = sys.stdin.fileno()
    output_fd = sys.stdout.fileno()
    if not all(stat.S_ISFIFO(os.fstat(fd).st_mode) for fd in (input_fd, output_fd)):
        raise SystemExit("SOVEREIGN IPC requires inherited input and output pipes.")
    with (
        os.fdopen(os.dup(input_fd), "rb") as source,
        os.fdopen(os.dup(output_fd), "wb") as output,
        open(os.devnull, encoding="utf-8") as no_input,
    ):
        # Libraries see an inert stdin and send diagnostics to stderr.
        os.dup2(no_input.fileno(), input_fd)
        os.dup2(sys.stderr.fileno(), output_fd)
        sys.stdin = no_input
        sys.stdout = sys.stderr
        try:
            PipeRuntime(output).serve(source)
        except BrokenPipeError:
            return


if __name__ == "__main__":
    main()
