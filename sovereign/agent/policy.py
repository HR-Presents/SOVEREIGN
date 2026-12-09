import re

APPLICATIONS = frozenset({
    "notepad", "calculator", "paint"
})

OPERATIONS = frozenset({
    "open", "focus", "minimize",
    "maximize", "restore"
})


def parse_desktop_command(message):

    text = message.strip().casefold()
    text = re.sub(r"[.!?]+$", "", text)
    text = re.sub(r"\s+", " ", text)

    text = re.sub(
        r"^(please |can you |could you )",
        "",
        text
    )

    text = re.sub(r" please$", "", text)

    match = re.fullmatch(
        r"(open|launch|focus|switch to|minimize|maximize|restore)"
        r" (?:the )?(notepad|calculator|paint)",
        text
    )

    if not match:
        return None

    operation, app = match.groups()

    operation = {
        "launch": "open",
        "switch to": "focus"
    }.get(operation, operation)

    return operation, app


def authorize_action(name, arguments):

    if not isinstance(arguments, dict):
        return False

    if name in {
        "system_info",
        "current_time",
        "workspace_list"
    }:
        return arguments == {}

    if name == "open_app":
        return (
            set(arguments) == {"app"}
            and isinstance(arguments["app"], str)
            and arguments["app"] in APPLICATIONS
        )

    if name == "control_window":
        return (
            set(arguments) == {"app", "operation"}
            and isinstance(arguments["app"], str)
            and isinstance(arguments["operation"], str)
            and arguments["app"] in APPLICATIONS
            and arguments["operation"] in {
                "focus", "minimize",
                "maximize", "restore"
            }
        )

    return False


def authorize_plan(plan):

    steps = plan.get("steps", [])

    return (
        isinstance(steps, list)
        and 0 < len(steps) <= 5
        and all(
            authorize_action(
                step.get("tool"),
                step.get("arguments")
            )
            for step in steps
        )
    )
