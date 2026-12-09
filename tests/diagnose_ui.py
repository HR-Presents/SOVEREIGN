import json

from pywinauto import Desktop
from sovereign.desktop.discovery import DesktopDiscovery

desktop = DesktopDiscovery()

windows = [
    window for window in desktop.windows()
    if window.process.casefold() == "notepad.exe"
]

print("=== NOTEPAD WINDOWS ===")
print(f"Detected: {len(windows)}")

for window in windows:

    print(json.dumps({
        "handle": window.handle,
        "pid": window.pid,
        "active": window.active,
        "minimized": window.minimized,
        "maximized": window.maximized
    }, indent=2))

    try:

        root = Desktop(backend="uia").window(
            handle=window.handle
        )

        print("\n=== UI AUTOMATION ELEMENTS ===")

        elements = root.descendants(depth=5)

        print(f"Elements discovered: {len(elements)}")

        for index, element in enumerate(elements[:100]):

            try:

                info = element.element_info

                print(json.dumps({
                    "index": index,
                    "control_type": info.control_type,
                    "automation_id": info.automation_id,
                    "class_name": info.class_name,
                    "enabled": element.is_enabled(),
                    "visible": element.is_visible(),
                    "value_pattern": hasattr(
                        element, "iface_value"
                    ),
                    "text_pattern": hasattr(
                        element, "iface_text"
                    )
                }))

            except Exception as error:
                print(
                    f"Element inspection failed: {error}"
                )

    except Exception as error:
        print(f"UI inspection failed: {error}")

print("\nDiagnostic completed.")
