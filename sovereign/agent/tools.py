import os
import platform
import subprocess

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from sovereign.config import settings


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: tuple
    approval_required: bool
    handler: Callable


class ToolRegistry:

    def __init__(self):
        self.tools = {}

    def register(self, tool):
        if tool.name in self.tools:
            raise ValueError("Duplicate tool name.")

        self.tools[tool.name] = tool

    def describe(self):
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": list(tool.parameters),
                "approval_required": tool.approval_required,
            }
            for tool in self.tools.values()
        ]

    def validate(self, name, arguments):
        if name not in self.tools:
            raise ValueError("Unknown tool.")

        if not isinstance(arguments, dict):
            raise ValueError("Arguments must be an object.")

        tool = self.tools[name]

        if set(arguments) != set(tool.parameters):
            raise ValueError("Invalid tool arguments.")

        for key, value in arguments.items():
            if not isinstance(value, str):
                raise ValueError("Arguments must be strings.")

            limit = (
                20000
                if key == "text" and name in {
                    "save_document", "write_notepad"
                }
                else 4096
                if key == "url" and name == "browser_navigate"
                else 200
            )

            if len(value) > limit:
                raise ValueError("Argument too long.")

        return tool

    def execute(self, name, arguments, approve=None):
        tool = self.validate(name, arguments)

        if tool.approval_required:
            if approve is None:
                raise PermissionError("Approval required.")

            if approve(name, dict(arguments)) is not True:
                raise PermissionError("Action denied.")

        return tool.handler(**arguments)


def system_info():
    return {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_processors": os.cpu_count(),
    }


def current_time():
    return {
        "local_time": datetime.now().astimezone().isoformat()
    }


def workspace_list():
    root = settings.data_directory / "workspace"

    if root.is_symlink():
        raise PermissionError("Symbolic workspace denied.")

    root.mkdir(parents=True, exist_ok=True)

    if root.resolve() != root.absolute():
        raise PermissionError("Redirected workspace denied.")

    entries = []

    for item in root.iterdir():
        if len(entries) >= 100:
            break

        entries.append(item.name)

    return {
        "workspace": str(root),
        "entries": sorted(entries),
        "maximum_entries": 100,
    }


def open_app(app):
    if platform.system() != "Windows":
        raise RuntimeError("Windows required.")

    from sovereign.desktop.applications import ApplicationLauncher

    return ApplicationLauncher().launch(app)



def control_window(app, operation):
    from sovereign.agent.policy import authorize_action
    from sovereign.desktop.service import DesktopService

    if not authorize_action(
        "control_window",
        {"app": app, "operation": operation}
    ):
        raise PermissionError("Window operation denied.")

    return DesktopService().execute(f"{operation} {app}")


def save_document(filename, text):
    from sovereign.agent.workspace import Workspace
    return Workspace().save(filename, text)


def write_notepad(text):
    from sovereign.desktop.documents import DocumentController

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Empty document.")

    if len(text) > 20000:
        raise ValueError("Document too long.")

    return DocumentController().write(text)


def verify_result(name, result):
    """Require positive, capability-specific execution evidence."""

    if not isinstance(result, dict):
        return False

    flags = (
        "verified", "window_verified",
        "file_verified", "content_verified"
    )

    if any(result.get(key) is False for key in flags):
        return False

    if name == "system_info":
        return (
            isinstance(result.get("system"), str)
            and bool(result["system"])
            and type(result.get("logical_processors")) is int
            and result["logical_processors"] > 0
        )

    if name == "current_time":
        try:
            stamp = datetime.fromisoformat(result["local_time"])
            return stamp.utcoffset() is not None
        except (KeyError, TypeError, ValueError):
            return False

    if name == "workspace_list":
        entries = result.get("entries")
        return (
            isinstance(result.get("workspace"), str)
            and isinstance(entries, list)
            and len(entries) <= 100
            and all(isinstance(item, str) for item in entries)
        )

    if name in {"open_app", "control_window"}:
        return result.get("window_verified") is True

    if name == "save_document":
        import re
        digest = result.get("sha256")
        return (
            result.get("file_verified") is True
            and isinstance(digest, str)
            and re.fullmatch(r"[a-f0-9]{64}", digest) is not None
        )

    if name == "write_notepad":
        return result.get("content_verified") is True

    if name in {"browser_navigate", "browser_observe"}:
        from sovereign.browser.policy import BrowserPolicy

        try:
            BrowserPolicy.validate(result.get("url"))
        except (ValueError, PermissionError, TypeError):
            return False

        if not (
            result.get("content_available") is True
            and isinstance(result.get("text"), str)
            and bool(result["text"].strip())
            and isinstance(result.get("title"), str)
        ):
            return False

        if name == "browser_navigate":
            return (
                result.get("navigation_verified") is True
                and type(result.get("http_status")) is int
                and 200 <= result["http_status"] < 300
            )

        return True

    if name == "browser_close":
        return result.get("closed") is True

    return False


def create_registry():

    # One lazy browser service per registry.
    browser_service = None

    def browser():
        nonlocal browser_service

        if browser_service is None:
            from sovereign.browser.service import BrowserService
            browser_service = BrowserService()

        return browser_service

    def navigate(url):
        from sovereign.browser.policy import BrowserPolicy

        BrowserPolicy.validate(url)

        return browser().execute(("navigate", url))

    def observe():
        return browser().execute(("observe", None))

    def close():
        return browser().execute(("close", None))

    registry = ToolRegistry()

    registry.register(Tool(
        "system_info",
        "Read actual operating system and CPU information.",
        (),
        False,
        system_info,
    ))

    registry.register(Tool(
        "current_time",
        "Retrieve actual local date and time.",
        (),
        False,
        current_time,
    ))

    registry.register(Tool(
        "workspace_list",
        "List names in the dedicated local workspace.",
        (),
        False,
        workspace_list,
    ))

    registry.register(Tool(
        "open_app",
        "Launch notepad, calculator or paint.",
        ("app",),
        True,
        open_app,
    ))


    registry.register(Tool(
        "control_window",
        "Focus, minimize, maximize or restore an allowed app.",
        ("app", "operation"),
        True,
        control_window,
    ))

    registry.register(Tool(
        "save_document",
        "Create a new text file in the local workspace.",
        ("filename", "text"),
        True,
        save_document,
    ))

    registry.register(Tool(
        "write_notepad",
        "Write text into Notepad and verify the content.",
        ("text",),
        True,
        write_notepad,
    ))

    registry.register(Tool(
        "browser_navigate",
        "Navigate to an explicitly authorized public HTTPS URL.",
        ("url",),
        True,
        navigate,
    ))

    registry.register(Tool(
        "browser_observe",
        "Read the current authorized browser page.",
        (),
        True,
        observe,
    ))

    registry.register(Tool(
        "browser_close",
        "Close the managed browser session.",
        (),
        True,
        close,
    ))

    return registry
