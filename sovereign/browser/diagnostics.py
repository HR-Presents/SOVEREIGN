"""Bounded, metadata-only browser diagnostics; no URLs or credentials."""
import ssl
from collections import deque, Counter

class RequestDiagnostics:
    def __init__(self):
        self.reset()
    def reset(self):
        self.rows = deque(maxlen=256)
    @staticmethod
    def classify(error):
        if isinstance(error, ssl.SSLCertVerificationError): return "tls_certificate_invalid"
        if isinstance(error, ssl.SSLError): return "tls_failure"
        if isinstance(error, TimeoutError): return "timeout"
        if isinstance(error, PermissionError): return "policy_denied"
        if isinstance(error, OSError): return "network_failure"
        return "request_failed"
    def record(self, kind, outcome, seconds):
        if kind not in ("document", "stylesheet", "image", "font", "script", "xhr", "fetch", "media", "other"): kind = "other"
        self.rows.append({"resource": kind, "outcome": outcome, "seconds": round(seconds, 3)})
    def report(self):
        rows = list(self.rows)
        return {"sample_count": len(rows), "outcomes": dict(Counter(r["outcome"] for r in rows)), "slowest": sorted(rows, key=lambda r: -r["seconds"])[:10]}
