
"""Resolve explicit user scope without trusting model output."""

import re

from sovereign.agent.deterministic import (
    deterministic_plan,
    make_step,
    desktop_step,
)
from sovereign.agent.workspace import Workspace


def valid_text(text):
    return (
        isinstance(text, str)
        and bool(text.strip())
        and len(text) <= 20000
        and "\x00" not in text
    )


def _resolve_single_scope(instruction):
    """Return exact permitted steps, or None for unknown scope."""

    if not isinstance(instruction, str):
        return None

    text = instruction.strip()

    if not text or len(text) > 2000:
        return None

    # Resolve browser commands independently of model output.
    from sovereign.browser.service import parse_browser_command
    from sovereign.browser.policy import BrowserPolicy

    browser_command = parse_browser_command(text)

    if browser_command is not None:
        operation, argument = browser_command

        if operation == "navigate":
            try:
                BrowserPolicy.validate(argument)
            except (ValueError, PermissionError, TypeError):
                return None

            return [
                make_step("browser_navigate", url=argument)
            ]

        if operation == "observe":
            return [make_step("browser_observe")]

        if operation == "close":
            return [make_step("browser_close")]

    direct = deterministic_plan(text)

    if direct is not None:
        return direct["steps"]

    # Resolve literal document instructions without
    # changing capitalization or whitespace in the content.
    match = re.fullmatch(
        r'(?:please )?write exactly "([^"]+)" '
        r'(?:in|on|into) (?:the )?notepad[.!]?',
        text,
        re.IGNORECASE,
    )

    if match:
        content = match.group(1)

        if not valid_text(content):
            return None

        return [make_step("write_notepad", text=content)]

    # Explicit workspace creation with optional display
    # and subsequent Notepad window control.
    match = re.fullmatch(
        r'(?:please )?create a workspace file named '
        r'([A-Za-z0-9_-]+\.txt) containing exactly '
        r'"([^"]+)"'
        r'(?:\.\s+then write the same text '
        r'(?:in|on|into) (?:the )?notepad'
        r'(?: and (maximize|minimize|restore|focus) notepad)?)?'
        r'[.!]?',
        text,
        re.IGNORECASE,
    )

    if match:
        filename, content, operation = match.groups()

        try:
            Workspace.validate_name(filename)
        except ValueError:
            return None

        if not valid_text(content):
            return None

        steps = [
            make_step(
                "save_document",
                filename=filename,
                text=content,
            )
        ]

        if re.search(
            r'"\.\s+then write the same text ',
            text,
            re.IGNORECASE,
        ):
            steps.append(
                make_step("write_notepad", text=content)
            )

        if operation:
            steps.append(make_step(
                "control_window",
                app="notepad",
                operation=operation.casefold(),
            ))

        return steps

    if '"' in text or "'" in text:
        return None

    normalized = re.sub(
        r"\s+", " ", text.casefold()
    ).rstrip(".!?")

    # Strict full-string matching: never authorize
    # based on a keyword appearing somewhere in a sentence.
    normalized = re.sub(
        r"^(?:please |can you |could you )",
        "",
        normalized,
    )

    patterns = [
        (
            r"(?:tell me|show me|retrieve|get) "
            r"(?:my |the )?(?:operating system|os)"
            r"(?: and (?:my |the )?"
            r"logical processor count)?",
            "system_info",
        ),
        (
            r"(?:what is|show me|tell me|find|get) "
            r"(?:the )?(?:current )?(?:local )?time",
            "current_time",
        ),
        (
            r"(?:list|show me) "
            r"(?:the )?(?:files in )?"
            r"(?:my |the )?workspace(?: files)?",
            "workspace_list",
        ),
    ]

    def resolve_clause(clause):
        desktop = desktop_step(clause)

        if desktop is not None:
            return desktop

        for pattern, tool in patterns:
            if re.fullmatch(pattern, clause):
                return make_step(tool)

        return None

    single = resolve_clause(normalized)

    if single is not None:
        return [single]

    clauses = re.split(
        r"\s+(?:and then|then|and)\s+|\s*;\s*",
        normalized,
    )

    if not 2 <= len(clauses) <= 5:
        return None

    steps = []

    for clause in clauses:
        step = resolve_clause(clause)

        if step is None:
            return None

        steps.append(step)

    return steps


def resolve_scope(instruction):
    """Resolve bounded cross-capability objectives.

    Model output never grants execution permission.
    Every clause must independently match an existing
    authorized capability.
    """

    if not isinstance(instruction, str):
        return None

    text = instruction.strip()

    if not text or len(text) > 2000:
        return None

    # Preserve existing exact instruction semantics.
    direct = _resolve_single_scope(text)

    if direct is not None:
        return direct

    # Do not split quoted document content or multiline input.
    if any(char in text for char in ('"', "'", "\r", "\n", "\x00")):
        return None

    # Only explicit sequencing is accepted.
    clauses = re.split(
        r"\s*,?\s+and then\s+|\s*,?\s+then\s+|\s*;\s*",
        text,
        flags=re.IGNORECASE,
    )

    if not 2 <= len(clauses) <= 5:
        return None

    steps = []

    for clause in clauses:
        clause = clause.strip()

        if not clause:
            return None

        resolved = _resolve_single_scope(clause)

        # Each clause must resolve to exactly one operation.
        if resolved is None or len(resolved) != 1:
            return None

        steps.append(resolved[0])

    if len(steps) > 5:
        return None

    # Track explicit browser lifecycle within this objective.
    # An observation following an explicit close is invalid
    # unless another navigation occurs first.
    browser_state = None

    for step in steps:
        name = step["tool"]

        if name == "browser_navigate":
            browser_state = "open"

        elif name == "browser_close":
            browser_state = "closed"

        elif name == "browser_observe":
            if browser_state == "closed":
                return None

    return steps


def authorize_scope(instruction, plan):
    """Fail closed unless the proposed plan matches exact scope."""

    if not isinstance(plan, dict):
        return False

    if set(plan) != {"steps", "reason"}:
        return False

    if not isinstance(plan["reason"], str):
        return False

    steps = plan["steps"]

    if not isinstance(steps, list):
        return False

    expected = resolve_scope(instruction)

    return (
        expected is not None
        and bool(expected)
        and steps == expected
    )
