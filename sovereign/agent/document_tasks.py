import re

from sovereign.intelligence.documents import DocumentIntelligence
from sovereign.agent.workspace import Workspace


def parse_document_task(message):

    if not isinstance(message, str):
        return None

    text = message.strip()

    text = re.sub(
        r"^(?:please |can you |could you )",
        "",
        text,
        flags=re.IGNORECASE
    )

    # Explicit literal text.
    match = re.fullmatch(
        r'write exactly "([^"]+)" (?:in|on) (?:the )?notepad[.!]?',
        text,
        re.IGNORECASE
    )

    if match:
        return {
            "mode": "literal",
            "content": match.group(1),
            "destination": "notepad"
        }

    # Generated document saved directly to the workspace.
    match = re.fullmatch(
        r"(?:write|create|draft) (.+?) and save (?:it )?as "
        r"([A-Za-z0-9_-]+\.txt)[.!]?",
        text,
        re.IGNORECASE
    )

    if match:
        return {
            "mode": "generate",
            "content": match.group(1),
            "destination": "workspace",
            "filename": match.group(2)
        }

    # Generated document displayed in Notepad.
    match = re.fullmatch(
        r"(?:write|create|draft) (.+?) "
        r"(?:in|on) (?:the )?notepad[.!]?",
        text,
        re.IGNORECASE
    )

    if match:
        return {
            "mode": "generate",
            "content": match.group(1),
            "destination": "notepad"
        }

    return None


class DocumentTaskService:

    def execute(self, task):

        destination = task["destination"]

        if destination not in {"workspace", "notepad"}:
            raise PermissionError("Invalid destination.")

        if destination == "workspace":
            filename = Workspace.validate_name(task["filename"])
            target = Workspace.root() / filename

            if target.exists() or target.is_symlink():
                raise FileExistsError(
                    f"{filename} already exists. "
                    "Choose a different filename."
                )

        if task["mode"] == "literal":
            text = task["content"]

        elif task["mode"] == "generate":
            print("[DOCUMENT] Generating locally...", flush=True)
            text = DocumentIntelligence().generate(task["content"])

        else:
            raise PermissionError("Invalid document mode.")

        if destination == "workspace":
            return Workspace().save(task["filename"], text)

        from sovereign.desktop.documents import DocumentController

        print("[DOCUMENT] Writing to Notepad...", flush=True)

        return DocumentController().write(text)
