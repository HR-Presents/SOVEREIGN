from time import perf_counter, sleep

from pywinauto import Desktop

from sovereign.desktop.controller import WindowController


class DocumentController:

    MAX_TEXT_LENGTH = 20000

    def __init__(self):
        self.windows = WindowController()

    @staticmethod
    def normalize(text):
        return text.replace("\r\n", "\n").replace("\r", "\n")

    @classmethod
    def is_blank(cls, value, text):

        value = cls.normalize(value)
        text = cls.normalize(text)

        return (
            value == text
            and value in {"", "\n"}
        )

    def resolve_editor(self, target):

        root = Desktop(backend="uia").window(
            handle=target.handle
        )

        candidates = []

        for element in root.descendants(
            control_type="Document",
            depth=5
        ):

            try:

                if (
                    element.element_info.class_name
                    != "RichEditD2DPT"
                ):
                    continue

                if not element.is_enabled():
                    continue

                if not element.is_visible():
                    continue

                value = element.iface_value

                if value.CurrentIsReadOnly:
                    continue

                candidates.append(element)

            except Exception:
                continue

        if len(candidates) != 1:
            raise RuntimeError(
                "Could not identify one writable editor."
            )

        return candidates[0]

    def wait_for_editor(self, target, timeout=8):

        deadline = perf_counter() + timeout
        last_error = None

        while perf_counter() < deadline:

            current = self.windows.desktop.inspect(
                target.handle
            )

            if not self.windows.same_identity(target, current):
                raise RuntimeError("Window identity changed.")

            if current.minimized:
                raise RuntimeError("Target window is minimized.")

            try:
                return self.resolve_editor(target)

            except RuntimeError as error:
                last_error = error

            sleep(0.2)

        raise RuntimeError(
            "A unique writable editor did not become ready."
        ) from last_error

    def tab_state(self, target):

        root = Desktop(backend="uia").window(
            handle=target.handle
        )

        containers = [
            element
            for element in root.descendants(
                control_type="Tab", depth=8
            )
            if element.element_info.automation_id == "Tabs"
        ]

        if len(containers) != 1:
            raise RuntimeError("Tab container is ambiguous.")

        container = containers[0]

        tabs = container.descendants(
            control_type="TabItem", depth=5
        )

        identities = set()
        selected = []

        for tab in tabs:
            identity = tuple(
                tab.element_info.element.GetRuntimeId()
            )

            identities.add(identity)

            if tab.iface_selection_item.CurrentIsSelected:
                selected.append(identity)

        if len(selected) != 1:
            raise RuntimeError("Selected tab is ambiguous.")

        return container, identities, selected[0]

    def create_blank_tab(self, target):

        current = self.windows.desktop.inspect(
            target.handle
        )

        if not self.windows.same_identity(target, current):
            raise RuntimeError("Window identity changed.")

        container, before, previous = self.tab_state(target)

        buttons = [
            element
            for element in container.descendants(
                control_type="Button", depth=5
            )
            if (
                element.element_info.automation_id
                == "AddButton"
                and element.is_enabled()
                and element.is_visible()
            )
        ]

        if len(buttons) != 1:
            raise RuntimeError("New Tab control is ambiguous.")

        current = self.windows.desktop.inspect(
            target.handle
        )

        if not self.windows.same_identity(target, current):
            raise RuntimeError("Window identity changed.")

        _, latest, selected = self.tab_state(target)

        if latest != before or selected != previous:
            raise RuntimeError("Tab state changed before invocation.")

        print("[DOCUMENT] Creating a new tab...", flush=True)

        buttons[0].iface_invoke.Invoke()

        deadline = perf_counter() + 5

        while perf_counter() < deadline:

            current = self.windows.desktop.inspect(
                target.handle
            )

            if not self.windows.same_identity(target, current):
                raise RuntimeError("Window identity changed.")

            try:
                _, after, selected = self.tab_state(target)
                added = after - before

                if (
                    before.issubset(after)
                    and len(added) == 1
                    and selected in added
                ):
                    editor = self.resolve_editor(target)

                    value = editor.iface_value.CurrentValue
                    text = editor.iface_text.DocumentRange.GetText(-1)

                    if self.is_blank(value, text):
                        print(
                            "[DOCUMENT] New blank tab verified.",
                            flush=True
                        )
                        return editor, selected

            except RuntimeError:
                pass

            sleep(0.1)

        raise RuntimeError(
            "New blank tab could not be verified."
        )

    def write(self, text):

        if not isinstance(text, str):
            raise ValueError("Text must be a string.")

        if not text.strip():
            raise ValueError("Text cannot be empty.")

        if len(text) > self.MAX_TEXT_LENGTH:
            raise ValueError("Text exceeds permitted length.")

        try:
            target = self.windows.resolve("notepad")

        except RuntimeError as error:

            if str(error) != "No matching application window found.":
                raise

            from sovereign.desktop.applications import ApplicationLauncher

            print("[RECOVERY] Launching Notepad...", flush=True)

            launched = ApplicationLauncher().launch("notepad")

            if not launched.get("window_verified"):
                raise RuntimeError(
                    "Automatic Notepad launch could not be verified."
                )

            target = self.windows.resolve("notepad")

            if (
                target.handle != launched.get("window_handle")
                or target.pid != launched.get("window_pid")
            ):
                raise RuntimeError(
                    "Recovered window identity does not match."
                )

            print("[RECOVERY] Application verified.", flush=True)

        if target.minimized:

            restored = self.windows.execute(
                "notepad", "restore"
            )

            if not restored["window_verified"]:
                raise RuntimeError(
                    "Could not verify window restoration."
                )

        current = self.windows.desktop.inspect(
            target.handle
        )

        if not self.windows.same_identity(
            target, current
        ):
            raise RuntimeError("Window identity changed.")

        editor = self.wait_for_editor(target)

        value = editor.iface_value

        before = value.CurrentValue

        before_text = (
            editor.iface_text.DocumentRange.GetText(-1)
        )

        created_tab = None

        if not self.is_blank(before, before_text):

            editor, created_tab = self.create_blank_tab(target)
            value = editor.iface_value

        current = self.windows.desktop.inspect(
            target.handle
        )

        if not self.windows.same_identity(
            target, current
        ):
            raise RuntimeError("Window identity changed.")

        if not self.is_blank(
            value.CurrentValue,
            editor.iface_text.DocumentRange.GetText(-1)
        ):
            raise PermissionError(
                "Editor content changed before writing."
            )

        if created_tab is not None:
            _, _, selected = self.tab_state(target)

            if selected != created_tab:
                raise RuntimeError(
                    "Selected tab changed before writing."
                )

        value.SetValue(text)

        deadline = perf_counter() + 3

        while perf_counter() < deadline:

            current = self.windows.desktop.inspect(
                target.handle
            )

            if not self.windows.same_identity(
                target, current
            ):
                raise RuntimeError(
                    "Window identity changed during writing."
                )

            observed = value.CurrentValue

            if (
                self.normalize(observed)
                == self.normalize(text)
            ):
                return {
                    "application": "Notepad",
                    "operation": "write",
                    "window_handle": target.handle,
                    "characters_written": len(text),
                    "content_verified": True,
                    "verification": "Editor content matches requested text."
                }

            sleep(0.1)

        return {
            "application": "Notepad",
            "operation": "write",
            "content_verified": False,
            "verification": "Requested content could not be verified."
        }
