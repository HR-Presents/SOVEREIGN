"""Bounded native desktop workflow routing."""
from uuid import uuid4

COMMANDS = {
    "open notepad": (("notepad", "ensure_open"),),
    "maximize notepad": (("notepad", "ensure_open"), ("notepad", "maximize")),
    "create a new notepad tab": (("notepad", "ensure_open"), ("notepad", "create_tab")),
    "create a new notepad tab and maximize notepad": (("notepad", "ensure_open"), ("notepad", "create_tab"), ("notepad", "maximize")),
}

def route_desktop(text):
    if not isinstance(text, str): return None
    text = text.strip().casefold().removesuffix(".")
    explicit = text.startswith("desktop: ")
    if explicit: text = text[9:]
    if text in COMMANDS and (explicit or text.startswith("create a new notepad tab")):
        return text
    return None

def execute_desktop(turn, text, command, allow, factory=None):
    plan = COMMANDS[command]
    result = {"task_id": uuid4().hex, "status": "denied", "steps": []}
    def stop(): return turn.stop_reason()
    if stop(): return dict(result, status=stop())
    actions = ["Notepad: locate or launch"] + ["Notepad: " + op.replace("_", " ") for _, op in plan[1:]]
    if allow(turn, text, actions) is not True:
        return dict(result, status=stop() or "denied")
    if stop(): return dict(result, status=stop())
    turn.state("executing")
    try:
        if factory is None:
            from sovereign.desktop.adaptive_notepad import AdaptiveNotepadWorkflow
            factory = AdaptiveNotepadWorkflow
        raw = factory().run(command, authorize=lambda proposed: proposed == plan and not stop(), should_stop=stop)
        result["task_id"] = raw["task_id"]
        result["status"] = raw["status"]
        allowed = {op for _, op in plan} | {"launch"}
        for i, step in enumerate(raw["steps"], 1):
            op = step["operation"]
            if op not in allowed: raise ValueError("Unexpected operation")
            verified = step.get("verified") is True
            record = {"step": i, "tool": "notepad_" + op, "status": "completed" if verified else "unverified", "evidence": {"verified": verified, "skipped": step.get("skipped") is True}}
            result["steps"].append(record)
        observed = [s["tool"][8:] for s in result["steps"] if s["tool"] != "notepad_launch"]
        if result["status"] == "completed" and (observed != [op for _,op in plan] or any(s["status"] != "completed" for s in result["steps"])):
            result["status"] = "outcome_unknown"
    except Exception:
        result["status"] = "outcome_unknown"
    turn.state("verifying")
    for step in result["steps"]:
        turn.emit("task.step", step=step["step"], tool=step["tool"], status=step["status"])
    if stop(): result["status"] = stop()
    return result
