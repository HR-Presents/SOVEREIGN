import re

from sovereign.browser.engine import BrowserEngine


def parse_browser_command(message):

    text = message.strip()

    match = re.fullmatch(
        r"(?:open|visit|browse to) (https://\S+)",
        text,
        re.IGNORECASE
    )

    if match:
        return "navigate", match.group(1)

    normalized = text.casefold().rstrip(".!?")

    if normalized in {
        "read the page",
        "read this page",
        "observe browser",
        "show browser links"
    }:
        return "observe", None

    if normalized in {
        "close browser",
        "close the browser"
    }:
        return "close", None

    return None


class BrowserService:

    def __init__(self):
        self.engine = BrowserEngine()

    def execute(self, command):

        operation, argument = command

        if operation == "navigate":
            return self.engine.navigate(argument)

        if operation == "observe":
            return self.engine.observe()

        if operation == "close":
            self.engine.close()
            return {"closed": True}

        raise PermissionError("Unsupported browser operation.")
