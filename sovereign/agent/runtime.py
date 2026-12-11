"""Shared scoped execution bridge for the primary runtime."""

from sovereign.agent.executor import AutonomousAgent
from sovereign.agent.scope import resolve_scope
from sovereign.agent.cli import scoped_callbacks


def execute_scoped(runtime, instruction, **execution_controls):
    """Execute only independently resolved user instructions."""

    scope = resolve_scope(instruction)

    if scope is None:
        return None

    if not hasattr(runtime, "autonomous_agent"):
        runtime.autonomous_agent = AutonomousAgent()

    approve_plan, approve_action = scoped_callbacks(instruction)

    return runtime.autonomous_agent.run(
        instruction,
        approve_plan=approve_plan,
        approve=approve_action,
        **execution_controls,
    )


def summarize_information(record):
    """Summarize verified informational evidence."""

    tool = record.get("tool")
    evidence = record.get("evidence", {})

    if tool == "system_info":
        return (
            f"You are running {evidence['system']} "
            f"{evidence.get('release', '')}, "
            f"with {evidence['logical_processors']} "
            "logical processors."
        )

    if tool == "current_time":
        from datetime import datetime

        current = datetime.fromisoformat(
            evidence["local_time"]
        )

        return (
            "The local time is "
            + current.strftime("%I:%M %p").lstrip("0")
            + "."
        )

    if tool == "workspace_list":
        entries = evidence["entries"]
        count = len(entries)

        if not entries:
            return "Your local workspace is empty."

        noun = "entry" if count == 1 else "entries"
        names = []

        for entry in entries[:5]:
            name = entry[:100]

            if len(entry) > 100:
                name += "..."

            names.append(name)

        response = (
            f"I found {count} {noun} in your local workspace: "
            + ", ".join(names)
            + "."
        )

        if count > 5:
            response += " More entries are displayed on screen."

        if count >= evidence.get("maximum_entries", 100):
            response += " The listing may be limited."

        return response

    return None


def summarize_result(result):
    """Produce responses grounded in verified execution evidence."""

    status = result.get("status", "failed")
    records = result.get("results", [])

    completed = sum(
        item.get("status") == "completed"
        for item in records
    )

    if status != "completed":
        noun = "step" if completed == 1 else "steps"

        return (
            f"Task stopped. {completed} {noun} verified. "
            f"Status: {status}."
        )

    if not records or completed != len(records):
        return "The task result could not be verified."

    information = []

    for record in records:
        summary = summarize_information(record)

        if summary is not None:
            information.append(summary)

    if len(records) > 1:
        response = f"Task complete. All {completed} steps verified."

        if information:
            response += " " + " ".join(information)

        return response

    if information:
        return information[0]

    record = records[0]
    tool = record.get("tool")
    evidence = record.get("evidence", {})

    if tool == "browser_navigate":
        return (
            f"Opened {evidence['title'] or evidence['url']}. "
            "Navigation and page content verified."
        )

    if tool == "browser_observe":
        return (
            f"Read {evidence['title'] or evidence['url']}. "
            "Page content is available in the task evidence."
        )

    if tool == "browser_close":
        return "The managed browser session is closed."

    if tool == "open_app":
        return f"{evidence['application']} is open and verified."

    if tool == "control_window":
        return (
            f"The requested window state for "
            f"{evidence['application']} is verified."
        )

    if tool == "write_notepad":
        return "The requested text is written in Notepad and verified."

    if tool == "save_document":
        return "Your document is saved locally and verified."

    return "Task completed and verified."
