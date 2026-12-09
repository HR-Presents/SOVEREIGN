import json
import os
import subprocess

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter, sleep

from sovereign.desktop.discovery import DesktopDiscovery


@dataclass(frozen=True, slots=True)
class Application:
    name: str
    app_id: str
    processes: tuple


APPLICATIONS = {
    "notepad": Application(
        "Notepad",
        "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App",
        ("notepad.exe",)
    ),
    "calculator": Application(
        "Calculator",
        "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
        ("calculatorapp.exe", "calculator.exe")
    ),
    "paint": Application(
        "Paint",
        "Microsoft.Paint_8wekyb3d8bbwe!App",
        ("mspaint.exe", "paint.exe")
    )
}


class ApplicationResolver:

    @staticmethod
    def registered():

        executable = (
            Path(os.environ["SystemRoot"])
            / "System32"
            / "WindowsPowerShell"
            / "v1.0"
            / "powershell.exe"
        )

        command = (
            "$ErrorActionPreference = 'Stop'; "
            "[Console]::OutputEncoding = "
            "[System.Text.UTF8Encoding]::new(); "
            "Get-StartApps | "
            "Select-Object Name, AppID | "
            "ConvertTo-Json -Compress"
        )

        result = subprocess.run(
            [
                str(executable),
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                command
            ],
            capture_output=True,
            encoding="utf-8",
            timeout=20,
            check=True,
            shell=False
        )

        entries = json.loads(result.stdout)

        if isinstance(entries, dict):
            entries = [entries]

        return entries

    def resolve(self, name):

        name = name.strip().casefold()

        if name not in APPLICATIONS:
            raise PermissionError(
                "Application not allowlisted."
            )

        application = APPLICATIONS[name]

        registered = {
            entry["AppID"].casefold()
            for entry in self.registered()
        }

        if application.app_id.casefold() not in registered:
            raise RuntimeError(
                "Expected application identity is not registered."
            )

        return application


class ApplicationLauncher:

    def __init__(self):

        self.resolver = ApplicationResolver()
        self.desktop = DesktopDiscovery()

    @staticmethod
    def matches(application, window):

        return (
            window.process.casefold()
            in application.processes
        )

    def launch(self, name, timeout=10):

        application = self.resolver.resolve(name)

        explorer = (
            Path(os.environ["SystemRoot"])
            / "explorer.exe"
        )

        before = self.desktop.snapshot()

        start = perf_counter()

        process = subprocess.Popen(
            [
                str(explorer),
                "shell:AppsFolder\\" + application.app_id
            ],
            shell=False
        )

        evidence = {
            "application": application.name,
            "app_id": application.app_id,
            "pid": process.pid,
            "launch_requested": True,
            "window_verified": False,
            "verification": "No matching window transition observed."
        }

        while perf_counter() - start < timeout:

            after = self.desktop.snapshot()

            for handle, window in after.items():

                if not self.matches(application, window):
                    continue

                if window.minimized:
                    continue

                previous = before.get(handle)

                new_window = (
                    previous is None
                    or previous.pid != window.pid
                    or previous.process_created
                    != window.process_created
                )

                activated = (
                    previous is not None
                    and not previous.active
                    and window.active
                )

                restored = (
                    previous is not None
                    and previous.minimized
                    and not window.minimized
                )

                if new_window or activated or restored:

                    evidence.update({
                        "window_verified": True,
                        "window_handle": window.handle,
                        "window_pid": window.pid,
                        "window_process": window.process,
                        "verification": (
                            "Matching application window "
                            "transition observed."
                        ),
                        "transition": (
                            "new_window" if new_window
                            else "activated" if activated
                            else "restored"
                        ),
                        "elapsed_seconds": round(
                            perf_counter() - start, 3
                        )
                    })

                    return evidence

            sleep(0.25)

        evidence["elapsed_seconds"] = round(
            perf_counter() - start, 3
        )

        evidence["matching_windows"] = [
            {
                "handle": window.handle,
                "pid": window.pid,
                "process": window.process,
                "active": window.active,
                "minimized": window.minimized
            }
            for window in self.desktop.windows()
            if self.matches(application, window)
        ]

        return evidence
