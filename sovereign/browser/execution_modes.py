"""Explicit workload modes; no implicit expansion of network authority."""
from sovereign.browser.engine import evidence_reading
from sovereign.browser.document_reader import read_document
from sovereign.browser.policy import BrowserPolicy

class BrowserExecution:
    def __init__(self, engine, reader=read_document):
        self.engine = engine
        self.reader = reader

    def run(self, url, *, mode, authorize, should_stop=lambda: False):
        host = BrowserPolicy.validate(url).hostname
        if mode not in ("research", "preview", "interactive"):
            raise PermissionError("Unsupported browser mode.")
        if should_stop():
            return {"status": "cancelled"}
        if authorize(host, mode) is not True:
            return {"status": "denied"}
        if should_stop():
            return {"status": "cancelled"}
        if mode == "research":
            return self.reader(url, should_stop=should_stop, follow_redirects=True)
        token = evidence_reading.set(mode == "preview")
        try:
            result = self.engine.navigate(url)
            if should_stop():
                self.engine.close()
                return {"status": "cancelled"}
            if result.get("navigation_verified") is not True:
                return {"status": "unverified"}
            return {"status": "completed", "mode": mode, "evidence": result}
        finally:
            evidence_reading.reset(token)
