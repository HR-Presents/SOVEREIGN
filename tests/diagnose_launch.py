import os
import json
import subprocess

from pathlib import Path
from time import perf_counter, sleep

from sovereign.desktop.discovery import DesktopDiscovery


def main():

    desktop = DesktopDiscovery()

    executable = (
        Path(os.environ["SystemRoot"])
        / "System32"
        / "mspaint.exe"
    )

    if not executable.is_file():
        raise FileNotFoundError(executable)

    before = desktop.snapshot()

    print("=== INITIAL DESKTOP STATE ===")
    print(f"Windows detected: {len(before)}")

    existing = [
        window for window in before.values()
        if window.process.casefold() == "mspaint.exe"
    ]

    print(f"Existing Paint windows: {len(existing)}")

    if input("\nType APPROVE to launch Paint: ") != "APPROVE":
        print("Launch denied.")
        return

    print("\n[EXECUTION] Launching Paint...")

    process = subprocess.Popen(
        [str(executable)],
        shell=False
    )

    print(f"Launch PID: {process.pid}")

    start = perf_counter()
    verified = False

    while perf_counter() - start < 10:

        after = desktop.snapshot()

        changes = desktop.compare(before, after)

        for window in changes["opened"]:

            if window["process"].casefold() == "mspaint.exe":

                print("\n=== NEW PAINT WINDOW DETECTED ===")

                print(json.dumps({
                    "status": "observed",
                    "launch_pid": process.pid,
                    "window_pid": window["pid"],
                    "handle": window["handle"],
                    "title": window["title"],
                    "active": window["active"],
                    "minimized": window["minimized"],
                    "elapsed": round(
                        perf_counter() - start, 3
                    )
                }, indent=2))

                verified = True
                break

        if verified:
            break

        sleep(0.25)

    if not verified:

        print("\n=== VERIFICATION INCONCLUSIVE ===")

        candidates = [
            window.to_dict()
            for window in desktop.windows()
            if window.process.casefold() == "mspaint.exe"
        ]

        print(json.dumps({
            "status": "unverified",
            "launch_pid": process.pid,
            "paint_windows": candidates
        }, indent=2))

    print("\nDiagnostic finished.")


if __name__ == "__main__":
    main()
