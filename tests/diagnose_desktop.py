import json

from sovereign.desktop.discovery import DesktopDiscovery

desktop = DesktopDiscovery()

print("=== INITIAL DESKTOP STATE ===")

before = desktop.snapshot()

print(f"Detected windows: {len(before)}")

active = desktop.active_window()

if active:
    print(f"Active application: {active.process}")

input(
    "\nManually open Paint, return here, "
    "then press Enter..."
)

after = desktop.snapshot()

result = desktop.compare(before, after)

print("\n=== DESKTOP STATE CHANGES ===")

print(json.dumps(result, indent=2))

