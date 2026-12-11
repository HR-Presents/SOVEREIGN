"""Bounded, single-use Notepad UI action; no coordinate fallback."""
from dataclasses import dataclass
from time import monotonic, sleep
from uuid import uuid4

@dataclass(frozen=True)
class Snapshot:
    token: str
    expires: float
    tabs: int
    control_id: str

class NotepadInteraction:
    def __init__(self, controller=None, desktop=None, clock=monotonic, pause=sleep):
        if controller is None:
            from sovereign.desktop.controller import WindowController
            controller = WindowController()
        if desktop is None:
            from pywinauto import Desktop
            desktop = Desktop(backend="uia")
        self.controller, self.desktop = controller, desktop
        self.clock, self.pause = clock, pause
        self.pending = None
        self.target = None

    def _check(self):
        current = self.controller.desktop.inspect(self.target.handle)
        if not self.controller.same_identity(self.target, current):
            raise RuntimeError("Window identity changed")

    def _observe(self):
        self._check()
        controls = self.desktop.window(handle=self.target.handle).descendants()
        if len(controls) > 256:
            raise RuntimeError("Control budget exceeded")
        tabs, buttons = 0, []
        for c in controls:
            i = c.element_info
            if i.process_id != self.target.pid or not c.is_visible():
                continue
            if i.control_type == "TabItem":
                tabs += 1
            if (i.control_type == "Button" and i.automation_id == "AddButton"
                    and i.name == "Add New Tab" and c.is_enabled()):
                buttons.append(c)
        self._check()
        if len(buttons) != 1 or tabs < 1:
            raise RuntimeError("Unique control or tab state unavailable")
        return tabs, buttons[0]

    def observe(self):
        self.pending = None
        self.target = self.controller.resolve("notepad")
        tabs, _ = self._observe()
        self.pending = Snapshot(uuid4().hex, self.clock()+15, tabs, "AddButton")
        return self.pending

    def create_tab(self, token, *, authorize, should_stop=lambda: False):
        snapshot, self.pending = self.pending, None
        if snapshot is None or token != snapshot.token or self.clock() >= snapshot.expires:
            raise PermissionError("Invalid or expired observation")
        if should_stop() or authorize("notepad", "create_tab") is not True:
            raise PermissionError("Action denied or cancelled")
        tabs, button = self._observe()
        if tabs != snapshot.tabs:
            raise RuntimeError("Tab state changed")
        self._check()
        if should_stop() or self.clock() >= snapshot.expires:
            raise PermissionError("Action cancelled or expired")
        result = {"application":"notepad", "operation":"create_tab", "tabs_before":tabs,
                  "action_verified":False, "status":"outcome_unknown"}
        try:
            button.invoke()
            deadline = self.clock()+5
            for _ in range(26):
                if should_stop() or self.clock() >= deadline:
                    break
                after, _ = self._observe()
                result["tabs_after"] = after
                if after != tabs:
                    if after == tabs+1:
                        result.update(status="completed", action_verified=True)
                    break
                self.pause(.2)
        except Exception as exc:
            result["error_type"] = type(exc).__name__
        return result
