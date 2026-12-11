"""Opt-in React smoke test against a real IPC worker via a test transport."""

import mimetypes
from pathlib import Path
from queue import Empty
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.test_ipc import PipeContractTests


DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
ORIGIN = "http://sovereign.test"

BRIDGE = """
(() => {
  let callback;
  let sequence = 0;
  window.__TAURI_INTERNALS__ = {
    transformCallback(handler) { callback = handler; return 1; },
    unregisterCallback() { callback = undefined; },
    async invoke(command, args) {
      if (command === "runtime_connect") return;
      if (command !== "runtime_request") throw new Error("Unexpected request " + command);
      const reply = await window.pipeRequest(args.method, args.params);
      if (reply.error) throw reply.error.code;
      return reply.result;
    },
  };
  async function poll() {
    for (const message of await window.pipeEvents()) {
      callback?.({ index: sequence++, message });
    }
    setTimeout(poll, 30);
  }
  window.addEventListener("load", poll);
})();
"""


def poll_events(client):
    while True:
        try:
            client.receive_nowait()
        except Empty:
            break
    events, client.events = client.events, []
    return events


def serve_asset(route):
    relative = urlsplit(route.request.url).path.lstrip("/") or "index.html"
    asset = (DIST / relative).resolve()
    if not asset.is_relative_to(DIST) or not asset.is_file():
        route.fulfill(status=404)
        return
    mime, _ = mimetypes.guess_type(asset)
    if asset.suffix == ".js":
        mime = "text/javascript"
    route.fulfill(path=asset, content_type=mime)


def main():
    if not (DIST / "index.html").is_file():
        raise SystemExit("Run npm run build from frontend/ before running the smoke test.")
    fixture = PipeContractTests()
    fixture.setUp()
    try:
        with fixture.worker() as client, sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 768}, reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.expose_function("pipeRequest", client.request)
            page.expose_function("pipeEvents", lambda: poll_events(client))
            page.add_init_script(BRIDGE)
            page.route(f"{ORIGIN}/**", serve_asset)
            page.goto(ORIGIN)
            expect(page.get_by_text("Local runtime", exact=True)).to_be_visible()
            expect(page.get_by_role("button", name="Speak")).to_be_enabled()
            expect(page.locator("canvas")).to_be_visible()
            page.get_by_role("button", name="Mute mic").click()
            expect(page.get_by_role("button", name="Speak")).to_be_disabled()
            page.get_by_role("button", name="Unmute mic").click()
            expect(page.get_by_role("button", name="Speak")).to_be_enabled()

            page.get_by_role("button", name="Operations").click()
            page.get_by_role("textbox", name="Operations command").fill("What is the local time?")
            page.get_by_role("button", name="Run task").click()
            expect(page.get_by_text("current time Â· completed")).to_be_visible()
            page.get_by_role("button", name="Refresh").click()
            expect(page.get_by_text("autonomous task", exact=True)).to_be_visible()

            page.get_by_role("button", name="Memory", exact=True).click()
            page.get_by_role("textbox", name="Memory command").fill("Remember that I prefer jasmine tea")
            page.get_by_role("button", name="Send").click()
            expect(page.get_by_text("Memory saved locally.")).to_be_visible()
            expect(page.get_by_text("I prefer jasmine tea")).to_be_visible()
            page.set_viewport_size({"width": 800, "height": 540})
            expect(page.get_by_role("button", name="System")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            assert not errors, errors
            browser.close()
    finally:
        fixture.doCleanups()
    print("React + real IPC smoke passed at 1366 x 768 and 800 x 540.")


if __name__ == "__main__":
    main()
