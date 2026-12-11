"""Bounded public-page interaction; no credential or form submission support."""
from time import monotonic
from uuid import uuid4
from sovereign.browser.policy import BrowserPolicy

# Restrict the first release to native disclosure controls and scrolling.
class BrowserInteraction:
    def __init__(self, engine):
        self.engine = engine
        self.snapshot = None

    def page(self):
        page = self.engine.page
        if page is None or page.is_closed() or self.engine._recovery_required:
            raise PermissionError("No healthy page.")
        if BrowserPolicy.validate(page.url).hostname not in self.engine.allowed_hosts:
            raise PermissionError("Page outside scope.")
        if self.engine._document_only:
            raise PermissionError("Interactive mode required.")
        return page

    def observe(self):
        self.snapshot = None
        page = self.page()
        url = page.url
        generation = self.engine._generation
        items = []
        for node in page.query_selector_all("details > summary:first-of-type")[:50]:
            if node.is_visible() and node.is_enabled():
                state = node.evaluate("n => n.parentElement.open")
                if type(state) is bool:
                    items.append((uuid4().hex, node, state))
        if self.page() is not page or page.url != url or generation != self.engine._generation:
            raise PermissionError("Page changed.")
        token = uuid4().hex
        self.snapshot = (token, page, url, generation, monotonic()+30, items)
        return {"snapshot_id":token,"elements":[{"id":i,"operation":"toggle_disclosure","open":s} for i,n,s in items]}

    def execute(self, snapshot_id, element_id, *, authorize, should_stop=lambda:False):
        snapshot = self.snapshot
        self.snapshot = None
        if snapshot is None or snapshot[0] != snapshot_id:
            raise PermissionError("Unknown or consumed snapshot.")
        _, page, url, generation, expires, items = snapshot
        def check():
            if monotonic() >= expires or self.page() is not page or page.url != url or self.engine._generation != generation:
                raise PermissionError("Stale observation.")
        check()
        matches = [(n,s) for i,n,s in items if i == element_id]
        if len(matches) != 1:
            raise PermissionError("Unknown element.")
        node, before = matches[0]
        if should_stop(): return {"status":"cancelled"}
        if authorize(url, "toggle_disclosure", element_id) is not True:
            return {"status":"denied"}
        check()
        if should_stop(): return {"status":"cancelled"}
        if not node.is_visible() or not node.is_enabled():
            raise PermissionError("Element unavailable.")
        if node.evaluate("n => n.isConnected && n.matches('details > summary:first-of-type') && n.parentElement.open === " + str(before).lower()) is not True:
            raise PermissionError("Element changed.")
        try:
            node.click(timeout=3000)
            check()
            after = node.evaluate("n => n.isConnected ? n.parentElement.open : null")
            verified = type(after) is bool and after != before
            return {"status":"completed" if verified else "unverified", "action_verified":verified,"before":before,"after":after}
        except Exception:
            return {"status":"outcome_unknown","action_verified":False}
