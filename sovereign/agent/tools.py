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

        for value in arguments.values():
            if not isinstance(value, str):
                raise ValueError("Arguments must be strings.")

            if len(value) > 200:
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

    system32 = Path(os.environ["SystemRoot"]) / "System32"

    allowed = {
        "notepad": system32 / "notepad.exe",
        "calculator": system32 / "calc.exe",
        "paint": system32 / "mspaint.exe",
    }

    app = app.strip().casefold()

    if app not in allowed:
        raise PermissionError("Application not allowlisted.")

    executable = allowed[app]

    if not executable.is_file():
        raise FileNotFoundError(str(executable))

    process = subprocess.Popen(
        [str(executable)],
        shell=False,
    )

    return {
        "application": app,
        "pid": process.pid,
        "launch_requested": True,
        "window_verified": False,
        "verification": (
            "Process creation succeeded. "
            "Visible window verification is pending."
        ),
    }


def create_registry():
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

    return registry
