"""Exercise a built Tauri executable and its real Python worker through WebView2."""

import argparse
import os
import re
import socket
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from time import monotonic, sleep

import psutil
from playwright.sync_api import Error, expect, sync_playwright


@contextmanager
def native_window(playwright, executable, workspace, profile, log_file):
    with socket.socket() as address:
        address.bind(("127.0.0.1", 0))
        port = address.getsockname()[1]
    endpoint = f"http://127.0.0.1:{port}"
    env = {
        **os.environ,
        "SOVEREIGN_DEV_PYTHON": sys.executable,
        "SOVEREIGN_DEV_STATE_DIR": str(profile.parent / "state"),
        "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": f"--remote-debugging-address=127.0.0.1 --remote-debugging-port={port}",
        "WEBVIEW2_USER_DATA_FOLDER": str(profile),
    }
    with log_file.open("wb") as output, subprocess.Popen(
        [str(executable)], cwd=workspace, env=env, stdout=output, stderr=output,
    ) as process:
        try:
            until = monotonic() + 35
            while monotonic() < until:
                if process.poll() is not None:
                    raise RuntimeError(f"Tauri exited with {process.returncode}. See {log_file}.")
                try:
                    browser = playwright.chromium.connect_over_cdp(endpoint, timeout=1500)
                    break
                except Error:
                    sleep(0.2)
            else:
                raise RuntimeError(f"WebView2 did not expose the test endpoint. See {log_file}.")
            context = browser.contexts[0]
            page = context.pages[0] if context.pages else context.wait_for_event("page", timeout=10000)
            expect(page.get_by_text("Local runtime", exact=True)).to_be_visible(timeout=12000)
            yield page, psutil.Process(process.pid)
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)


def enter(page, workspace, text, button="Send"):
    navigation = page.get_by_role("button", name=workspace, exact=True)
    if navigation.get_attribute("aria-current") != "page":
        navigation.click()
    page.get_by_role("textbox", name=f"{workspace} command").fill(text)
    page.get_by_role("button", name=button, exact=True).click()


def owned_runtime(host):
    workers = []
    for child in host.children():
        try:
            if "sovereign.ipc" in child.cmdline():
                workers.append(child)
        except psutil.NoSuchProcess:
            continue
    if len(workers) != 1:
        raise RuntimeError(f"Expected one owned Python worker, found {len(workers)}.")
    return workers[0]


def verify_workflows(page, host, phrase):
    enter(page, "Intelligence", "What is 2 plus 2? Answer in one sentence.")
    response = page.locator(".utterance").nth(1)
    expect(response).to_contain_text(re.compile(r"\b(4|four)\b", re.IGNORECASE), timeout=55000)
    expect(page.get_by_role("button", name="Speak")).to_be_enabled(timeout=30000)
    print("PASS native local Ollama response", flush=True)

    enter(page, "Operations", "Open Notepad, then maximize Notepad.", "Run task")
    expect(page.locator("summary", has_text="open app Â· completed")).to_be_visible(timeout=30000)
    expect(page.locator("summary", has_text="control window Â· completed")).to_be_visible()
    print("PASS native Notepad launch and maximize verification", flush=True)

    enter(page, "Memory", f"Remember that {phrase}")
    expect(page.get_by_text("Memory saved locally.", exact=True)).to_be_visible()
    print("PASS native memory write", flush=True)

    enter(page, "Intelligence", "Describe photosynthesis in detail and include examples.")
    page.get_by_role("button", name="Stop", exact=True).click()
    expect(page.get_by_text("The runtime stopped the turn.", exact=True)).to_be_visible(timeout=30000)
    print("PASS native cooperative cancellation", flush=True)

    worker = owned_runtime(host)
    page.get_by_role("button", name="Mute mic", exact=True).click()
    expect(page.get_by_role("button", name="Speak", exact=True)).to_be_disabled()
    page.get_by_role("button", name="Unmute mic", exact=True).click()
    page.get_by_role("button", name="Speak", exact=True).click()
    expect(page.get_by_text("Listening", exact=True)).to_be_visible(timeout=12000)
    print("PASS native microphone mute and capture activation", flush=True)
    expect(page.get_by_role("button", name="Stop", exact=True)).to_be_enabled()
    page.get_by_role("button", name="System", exact=True).click()
    page.get_by_role("button", name="Emergency stop runtime").click()
    expect(page.locator("header").get_by_text("Offline", exact=True)).to_be_visible()
    expect(page.get_by_text("Runtime stopped.", exact=False)).to_be_visible()
    worker.wait(timeout=10)
    page.get_by_role("button", name="Start local runtime", exact=True).click()
    expect(page.locator("header").get_by_text("Local runtime", exact=True)).to_be_visible(timeout=12000)
    assert owned_runtime(host).pid != worker.pid, "Restart did not create a fresh Python worker."
    print("PASS native emergency stop and restart", flush=True)
    expect(page.get_by_text("Registered", exact=True)).to_be_visible(timeout=8000)
    print("PASS Windows Shell reports the SOVEREIGN tray icon", flush=True)
    page.get_by_role("button", name="Test speakers", exact=True).click()
    expect(page.get_by_text("Speaker playback completed.", exact=True)).to_be_visible(timeout=25000)
    print("PASS native speaker playback through the Windows audio endpoint", flush=True)


def verify_spoken_turn(page):
    page.get_by_role("button", name="Intelligence", exact=True).click()
    print('When the app shows Listening, say "What is two plus two?"', flush=True)
    page.get_by_role("button", name="Speak", exact=True).click()
    expect(page.locator(".utterance").first).to_contain_text(
        re.compile(r"(?:two|2)\s+plus\s+(?:two|2)", re.IGNORECASE), timeout=25000,
    )
    expect(page.locator(".utterance").nth(1)).to_contain_text(
        re.compile(r"\b(4|four)\b", re.IGNORECASE), timeout=55000,
    )
    expect(page.get_by_text("Speaking", exact=True)).to_be_visible(timeout=15000)
    expect(page.get_by_role("button", name="Speak", exact=True)).to_be_enabled(timeout=30000)
    expect(page.get_by_text("Speech output is unavailable.", exact=True)).to_have_count(0)
    print("PASS native spoken question, local response and speaker playback", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Debug Tauri executable built with --no-bundle")
    parser.add_argument("--voice", action="store_true", help="Ask a person at the microphone to speak a test prompt")
    args = parser.parse_args()
    executable = args.executable.resolve(strict=True)
    workspace = Path(__file__).resolve().parents[1]
    logs = workspace / "logs"
    logs.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="native-smoke-", dir=logs))
    phrase = f"my {work.name} tea is jasmine"
    print(f"Native diagnostics: {work}", flush=True)
    with sync_playwright() as playwright:
        with native_window(playwright, executable, workspace, work / "first", work / "first.log") as (page, host):
            if args.voice:
                verify_spoken_turn(page)
            verify_workflows(page, host, phrase)
            worker = owned_runtime(host)
        worker.wait(timeout=10)
        print("PASS worker cleanup after native process exit", flush=True)
        with native_window(playwright, executable, workspace, work / "restart", work / "restart.log") as (page, _):
            enter(page, "Memory", f"Recall {work.name}")
            expect(page.get_by_text(phrase, exact=True)).to_be_visible()
            print("PASS native persistent memory across application restart", flush=True)


if __name__ == "__main__":
    main()
