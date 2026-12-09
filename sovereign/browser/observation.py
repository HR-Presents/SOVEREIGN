"""Bounded, observation-only browser snapshots."""

from datetime import datetime, timezone
from time import monotonic
from uuid import uuid4

from sovereign.browser.policy import BrowserPolicy


ELEMENT_SCRIPT = """
() => Array.from(
    document.querySelectorAll(
        'a[href],button,input,textarea,select,[role="button"]'
    )
).filter(node => {
    const style = getComputedStyle(node);
    const rect = node.getBoundingClientRect();

    return (
        node.getClientRects().length > 0 &&
        rect.width > 0 &&
        rect.height > 0 &&
        style.visibility === "visible" &&
        style.display !== "none" &&
        !node.closest('[hidden],[inert],[aria-hidden="true"]')
    );
}).slice(0, 100).map(node => {
    const tag = node.tagName.toLowerCase();
    const type = (node.type || "").toLowerCase();

    const sensitive = (
        tag === "input" ||
        tag === "textarea" ||
        tag === "select" ||
        node.isContentEditable
    );

    return {
        tag: tag,
        type: type,
        label: sensitive
            ? ""
            : (
                node.getAttribute("aria-label") ||
                node.innerText ||
                ""
            ).trim().slice(0, 200),
        href: tag === "a" ? node.href : null,
        disabled: Boolean(
            node.disabled ||
            node.getAttribute("aria-disabled") === "true"
        ),
        sensitive: sensitive
    };
})
"""


class BrowserObservation:

    MAX_ELEMENTS = 100
    TTL_SECONDS = 30

    def __init__(self, engine):
        self.engine = engine
        self.snapshot = None
        self._page = None
        self._created = None

    def invalidate(self):
        self.snapshot = None
        self._page = None
        self._created = None

    def authorized_page(self):
        page = self.engine.page

        if page is None or page.is_closed():
            raise RuntimeError("No active browser page.")

        parsed = BrowserPolicy.validate(page.url)

        if parsed.hostname not in self.engine.allowed_hosts:
            raise PermissionError("Page outside authorized scope.")

        return page

    def capture(self):
        self.invalidate()

        page = self.authorized_page()
        url = page.url
        title = page.title()[:300]

        raw = page.evaluate(ELEMENT_SCRIPT)

        if not isinstance(raw, list):
            raise RuntimeError("Invalid browser observation.")

        elements = []

        for item in raw[:self.MAX_ELEMENTS]:
            if not isinstance(item, dict):
                continue

            tag = item.get("tag", "")
            label = item.get("label", "")
            kind = item.get("type", "")

            if tag not in {
                "a", "button", "input",
                "textarea", "select", "div", "span"
            }:
                continue

            if not isinstance(label, str):
                continue

            if not isinstance(kind, str):
                continue

            sensitive = (
                item.get("sensitive") is not False
                or tag in {"input", "textarea", "select"}
            )

            href = item.get("href")
            eligible = False

            if tag == "a" and isinstance(href, str):
                try:
                    destination = BrowserPolicy.validate(href)

                    eligible = (
                        destination.hostname
                        in self.engine.allowed_hosts
                        and item.get("disabled") is False
                        and not sensitive
                    )
                except (ValueError, PermissionError):
                    href = None
            else:
                href = None

            elements.append({
                "id": f"E{len(elements) + 1:03d}",
                "tag": tag,
                "type": kind[:40],
                "label": "" if sensitive else label[:200],
                "href": href,
                "disabled": item.get("disabled") is not False,
                "sensitive": sensitive,
                "navigation_candidate": eligible,
            })

        if self.authorized_page() is not page or page.url != url:
            raise RuntimeError("Page changed during observation.")

        self._page = page
        self._created = monotonic()

        self.snapshot = {
            "snapshot_id": uuid4().hex,
            "url": url,
            "title": title,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "elements": elements,
            "observation_only": True,
            "element_limit": self.MAX_ELEMENTS,
            "may_be_truncated": len(raw) >= self.MAX_ELEMENTS,
        }

        from copy import deepcopy
        return deepcopy(self.snapshot)

    def resolve_reference(self, snapshot_id, element_id):
        """Resolve a reference, never grant execution permission."""

        if self.snapshot is None:
            raise RuntimeError("No browser snapshot.")

        if self.snapshot["snapshot_id"] != snapshot_id:
            raise PermissionError("Unknown snapshot.")

        if monotonic() - self._created > self.TTL_SECONDS:
            self.invalidate()
            raise PermissionError("Snapshot expired.")

        page = self.authorized_page()

        if page is not self._page or page.url != self.snapshot["url"]:
            self.invalidate()
            raise PermissionError("Snapshot is stale.")

        for element in self.snapshot["elements"]:
            if element["id"] == element_id:
                return dict(element)

        raise PermissionError("Unknown element reference.")
