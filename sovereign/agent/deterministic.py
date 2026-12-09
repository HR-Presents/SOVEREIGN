
"""Deterministic planning for explicitly supported operations."""

import re

from sovereign.agent.policy import (
    parse_desktop_command,
    authorize_action,
)


def make_step(tool, **arguments):
    return {
        "tool": tool,
        "arguments": arguments,
    }


def desktop_step(instruction):
    parsed = parse_desktop_command(instruction)

    if parsed is None:
        return None

    operation, app = parsed

    if operation == "open":
        step = make_step("open_app", app=app)
    else:
        step = make_step(
            "control_window",
            app=app,
            operation=operation,
        )

    if not authorize_action(
        step["tool"], step["arguments"]
    ):
        return None

    return step


def deterministic_plan(instruction):
    """
    Return a validated plan for recognized instructions.

    None means the instruction is not covered by this
    deterministic planner. It is not execution permission.
    """

    if not isinstance(instruction, str):
        raise ValueError("Instruction must be text.")

    text = instruction.strip()

    if not text or len(text) > 2000:
        raise ValueError("Invalid instruction length.")

    # Quoted content belongs to a separate document parser.
    if '"' in text or "'" in text:
        return None

    single = desktop_step(text)

    if single is not None:
        return {
            "steps": [single],
            "reason": "Recognized desktop operation.",
        }

    parts = re.split(
        r"\s*,?\s+and then\s+|\s*,?\s+then\s+|\s*;\s*",
        text,
        flags=re.IGNORECASE,
    )

    if not 2 <= len(parts) <= 5:
        return None

    steps = []

    for part in parts:
        step = desktop_step(part)

        if step is None:
            return None

        steps.append(step)

    return {
        "steps": steps,
        "reason": "Recognized desktop operation sequence.",
    }
