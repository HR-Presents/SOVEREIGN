"""Explicit, bounded Notepad workflow; no automatic action retries."""
from time import monotonic, sleep
from uuid import uuid4

PLAN = (("notepad", "ensure_open"), ("notepad", "create_tab"), ("notepad", "maximize"))

GOALS = {
    "open notepad": PLAN[:1],
    "maximize notepad": (PLAN[0], PLAN[2]),
    "create a new notepad tab": PLAN[:2],
    "create a new notepad tab and maximize notepad": PLAN,
}

class AdaptiveNotepadWorkflow:
    def __init__(self, controller=None, launcher=None, interaction=None, clock=monotonic):
        if controller is None:
            from sovereign.desktop.controller import WindowController
            controller = WindowController()
        if launcher is None:
            from sovereign.desktop.applications import ApplicationLauncher
            launcher = ApplicationLauncher()
        if interaction is None:
            from sovereign.desktop.notepad_interaction import NotepadInteraction
            interaction = NotepadInteraction(controller=controller)
        self.controller, self.launcher, self.interaction = controller, launcher, interaction
        self.clock = clock

    def run(self, instruction, *, authorize, should_stop=lambda: False):
        result = {"task_id":uuid4().hex, "status":"denied", "steps":[]}
        deadline = self.clock()+60
        def stopped():
            return should_stop() or self.clock() >= deadline
        def finish(status):
            result["status"] = status
            return result
        plan = GOALS.get(instruction.strip().lower()) if isinstance(instruction, str) else None
        if plan is None: return finish("unsupported")
        result["plan"] = plan
        if stopped(): return finish("cancelled")
        if authorize(plan) is not True: return result
        if stopped(): return finish("cancelled")
        try:
            try:
                target = self.controller.resolve("notepad")
            except RuntimeError as exc:
                if str(exc) != "No matching application window found.": raise
                if stopped(): return finish("cancelled")
                result["steps"].append({"operation":"launch", "verified":False})
                launched = self.launcher.launch("notepad")
                if launched.get("window_verified") is not True: return finish("outcome_unknown")
                target = self.controller.resolve("notepad")
                if (target.handle, target.pid) != (launched.get("window_handle"), launched.get("window_pid")):
                    return finish("outcome_unknown")
                result["steps"][-1]["verified"] = True
            def same():
                return self.controller.same_identity(target, self.controller.resolve("notepad"))
            result["steps"].append({"operation":"ensure_open", "verified":True})
            if stopped(): return finish("cancelled")
            if PLAN[1] in plan:
                snapshot = self.interaction.observe()
                if not self.controller.same_identity(target, self.interaction.target) or not same():
                    return finish("identity_changed")
                if stopped(): return finish("cancelled")
                result["steps"].append({"operation":"create_tab", "verified":False})
                evidence = self.interaction.create_tab(snapshot.token, authorize=lambda a,o: (a,o)==PLAN[1] and not stopped() and same(), should_stop=stopped)
                result["steps"][-1]["verified"] = evidence.get("status")=="completed" and evidence.get("action_verified") is True
                if not result["steps"][-1]["verified"]: return finish("outcome_unknown")
            if stopped(): return finish("cancelled")
            if not same(): return finish("identity_changed")
            if PLAN[2] not in plan: return finish("completed")
            # Bind the existing controller's resolution to the original window.
            # Do not redirect a maximize operation to a newly selected window.
            import win32gui, win32con
            current = self.controller.desktop.inspect(target.handle)
            if not self.controller.same_identity(target,current): return finish("identity_changed")
            if stopped(): return finish("cancelled")
            result["steps"].append({"operation":"maximize", "verified":False})
            if current.maximized and not current.minimized:
                result["steps"][-1].update(verified=True, skipped=True)
                return finish("completed")
            win32gui.ShowWindow(target.handle, win32con.SW_MAXIMIZE)
            for _ in range(30):
                if stopped(): return finish("outcome_unknown")
                current = self.controller.desktop.inspect(target.handle)
                if not self.controller.same_identity(target,current): return finish("outcome_unknown")
                if current.maximized and not current.minimized:
                    result["steps"][-1]["verified"] = True
                    return finish("completed")
                sleep(.1)
            return finish("outcome_unknown")
        except Exception as exc:
            result["error_type"] = type(exc).__name__
            return finish("outcome_unknown" if any(not s["verified"] for s in result["steps"]) else "failed")
