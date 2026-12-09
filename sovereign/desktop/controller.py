from time import perf_counter, sleep

import win32gui
import win32con

from sovereign.desktop.discovery import DesktopDiscovery
from sovereign.desktop.applications import (
    APPLICATIONS,
    ApplicationLauncher
)


class WindowController:

    def __init__(self):
        self.desktop = DesktopDiscovery()

    @staticmethod
    def same_identity(first, second):

        return (
            second is not None
            and first.process_created is not None
            and first.handle == second.handle
            and first.pid == second.pid
            and first.process_created
            == second.process_created
        )

    def resolve(self, app):

        if app not in APPLICATIONS:
            raise PermissionError(
                "Application not authorized."
            )

        candidates = [
            window for window in self.desktop.windows()
            if ApplicationLauncher.matches(
                APPLICATIONS[app], window
            )
            and window.process_created is not None
        ]

        if not candidates:
            raise RuntimeError(
                "No matching application window found."
            )

        if len(candidates) == 1:
            return candidates[0]

        active = [
            window for window in candidates
            if window.active
        ]

        if len(active) == 1:
            return active[0]

        raise RuntimeError(
            "Multiple matching windows. "
            "Select the intended window first."
        )

    @staticmethod
    def satisfied(window, operation, previous=None):

        if operation == "focus":
            return window.active and not window.minimized

        if operation == "minimize":
            return window.minimized

        if operation == "maximize":
            return window.maximized and not window.minimized

        if operation == "restore":
            if previous is not None and previous.minimized:
                return not window.minimized

            return (
                not window.minimized
                and not window.maximized
            )

        return False

    def execute(self, app, operation):

        allowed = {
            "focus", "minimize",
            "maximize", "restore"
        }

        if operation not in allowed:
            raise PermissionError(
                "Window operation not authorized."
            )

        target = self.resolve(app)

        current = self.desktop.inspect(target.handle)

        if not self.same_identity(target, current):
            raise RuntimeError("Window identity changed.")

        evidence = {
            "application": app,
            "operation": operation,
            "window_handle": target.handle,
            "window_pid": target.pid,
            "window_verified": False
        }

        if self.satisfied(current, operation):

            evidence.update({
                "window_verified": True,
                "verification": "Requested state already present."
            })

            return evidence

        if operation == "focus":

            if current.minimized:
                win32gui.ShowWindow(
                    target.handle,
                    win32con.SW_RESTORE
                )

            try:
                win32gui.SetForegroundWindow(target.handle)
            except Exception:
                # Windows may restrict foreground activation.
                pass

        else:

            command = {
                "minimize": win32con.SW_MINIMIZE,
                "maximize": win32con.SW_MAXIMIZE,
                "restore": win32con.SW_RESTORE
            }[operation]

            win32gui.ShowWindow(
                target.handle,
                command
            )

        deadline = perf_counter() + 3

        while perf_counter() < deadline:

            observed = self.desktop.inspect(target.handle)

            if not self.same_identity(target, observed):
                raise RuntimeError(
                    "Target window disappeared or changed."
                )

            if self.satisfied(observed, operation, current):

                evidence.update({
                    "window_verified": True,
                    "verification": "Requested window state observed.",
                    "active": observed.active,
                    "minimized": observed.minimized,
                    "maximized": observed.maximized
                })

                return evidence

            sleep(0.1)

        evidence["verification"] = (
            "Requested state could not be verified."
        )

        return evidence
