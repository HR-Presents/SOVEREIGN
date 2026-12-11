from dataclasses import dataclass, asdict

import logging

import psutil
import pywintypes
import win32con
import win32gui
import win32process
from winerror import ERROR_NO_MORE_FILES


@dataclass(frozen=True, slots=True)
class Window:
    handle: int
    title: str
    process: str
    pid: int
    process_created: float | None
    active: bool
    minimized: bool
    maximized: bool
    bounds: tuple

    def to_dict(self):
        return asdict(self)


class DesktopDiscovery:

    @staticmethod
    def inspect(handle):

        if not win32gui.IsWindow(handle):
            return None

        if not win32gui.IsWindowVisible(handle):
            return None

        title = win32gui.GetWindowText(handle).strip()

        if not title:
            return None

        _, pid = win32process.GetWindowThreadProcessId(
            handle
        )

        process_name = "Unknown"
        created = None

        try:
            process = psutil.Process(pid)
            process_name = process.name()
            created = process.create_time()
        except psutil.Error:
            pass

        return Window(
            handle=handle,
            title=title,
            process=process_name,
            pid=pid,
            process_created=created,
            active=(
                handle == win32gui.GetForegroundWindow()
            ),
            minimized=bool(
                win32gui.IsIconic(handle)
            ),
            maximized=bool(
                win32gui.GetWindowPlacement(handle)[1]
                == win32con.SW_SHOWMAXIMIZED
            ),
            bounds=tuple(
                win32gui.GetWindowRect(handle)
            )
        )

    def windows(self):

        results = []

        def callback(handle, _):
            try:
                window = self.inspect(handle)

                if window is not None:
                    results.append(window)

            except Exception:
                logging.getLogger(__name__).exception(
                    'Window inspection failed: %s', handle
                )

            return True

        try:
            win32gui.EnumWindows(callback, None)
        except pywintypes.error as error:
            if error.winerror != ERROR_NO_MORE_FILES or results:
                raise

        return results

    def active_window(self):

        handle = win32gui.GetForegroundWindow()

        if not handle:
            return None

        return self.inspect(handle)

    def snapshot(self):

        return {
            window.handle: window
            for window in self.windows()
        }

    @staticmethod
    def compare(before, after):

        opened = []
        closed = []
        changed = []

        for handle, window in after.items():

            previous = before.get(handle)

            if previous is None:
                opened.append(window.to_dict())
                continue

            if (
                previous.pid != window.pid
                or previous.process_created
                != window.process_created
            ):
                closed.append(previous.to_dict())
                opened.append(window.to_dict())

            elif previous != window:
                changed.append({
                    "before": previous.to_dict(),
                    "after": window.to_dict()
                })

        for handle, window in before.items():

            if handle not in after:
                closed.append(window.to_dict())

        return {
            "opened": opened,
            "closed": closed,
            "changed": changed
        }
