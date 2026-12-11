"""Public static HTML retrieval, isolated from browser sessions."""
import json
import subprocess
import sys
from html.parser import HTMLParser
from time import monotonic
from urllib.parse import urljoin, urldefrag
from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.transport import SecureTransport


class DocumentParser(HTMLParser):
    BLOCKS = {"p", "div", "section", "article", "main", "li", "br", "h1", "h2", "h3", "h4", "td"}
    SKIP = {"script", "style", "head", "nav", "footer", "header", "aside", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = []
        self.links = []
        self.anchor = None
        self.main_parts = []
        self.main_depth = 0

    def emit(self, value):
        self.parts.append(value)
        if self.main_depth: self.main_parts.append(value)

    def handle_starttag(self, tag, attrs):
        if tag in {"main", "article"} and not self.hidden: self.main_depth += 1
        if tag == "a" and not self.hidden:
            href = dict(attrs).get("href")
            self.anchor = [href, []] if isinstance(href, str) and len(href) <= 4096 else None
        if tag in self.SKIP:
            self.hidden.append(tag)
        if not self.hidden and tag in self.BLOCKS:
            self.emit("\n")

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            if len(self.links) < 100:
                self.links.append((self.anchor[0], " ".join("".join(self.anchor[1]).split())[:200]))
            self.anchor = None
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag in self.BLOCKS:
            self.emit("\n")

        if tag in {"main", "article"} and self.main_depth: self.main_depth -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.emit(data)
            if self.anchor is not None:
                self.anchor[1].append(data)

    def text(self):
        return "\n".join(line for raw in "".join(self.main_parts if len("".join(self.main_parts).strip()) >= 80 else self.parts).splitlines()
                         if (line := " ".join(raw.split())))[:16000]


def redirect_target(seed, current, location):
    if not isinstance(location,str) or not location or any(ord(c)<=32 or ord(c)==127 or c=="\\" for c in location):
        raise PermissionError("Unsafe redirect location.")
    target = urldefrag(urljoin(current, location)).url
    if BrowserPolicy.validate(target).hostname != BrowserPolicy.validate(seed).hostname:
        raise PermissionError("Cross-origin redirect denied.")
    return target


def retrieve(url, *, follow_redirects=False):
    BrowserPolicy.validate(url)
    seed = url
    chain = [url]
    deadline = monotonic()+15
    transport = SecureTransport()
    while True:
        response = transport.fetch(url, deadline=deadline, **({"redirect_metadata": True} if follow_redirects else {}))
        if not 300 <= response.status < 400: break
        if not follow_redirects or len(chain)>=4:
            raise PermissionError("Redirect limit exceeded.")
        locations = [v for k,v in response.headers if k.lower()=="location"]
        if response.status not in {301,302,303,307,308} or len(locations)!=1:
            raise PermissionError("Invalid redirect.")
        url = redirect_target(seed,url,locations[0])
        if url in chain: raise PermissionError("Redirect loop.")
        chain.append(url)
    if response.status != 200:
        raise ValueError("HTTP status not accepted.")
    types = [v for k,v in response.headers if k.lower() == "content-type"]
    if len(types) != 1 or types[0].split(";")[0].strip().lower() != "text/html":
        raise ValueError("HTML content required.")
    # Deliberately support UTF-8 only; reject invalid encoding.
    parser = DocumentParser()
    parser.feed(response.body.decode("utf-8-sig", errors="strict"))
    parser.close()
    text = parser.text()
    if not text.strip() or "\x00" in text:
        raise ValueError("No usable document text.")
    return {"url": url, "text": text, "http_status": 200,
            "content_available": True, "retrieval_mode": "static_html",
            "redirect_chain": chain, "links": [{"url": urljoin(url, href), "text": label} for href, label in parser.links]}


def read_document(url, should_stop=None, timeout=22, *, follow_redirects=False):
    BrowserPolicy.validate(url)
    if should_stop is not None and should_stop():
        return {"status": "cancelled"}
    deadline = monotonic() + timeout
    with subprocess.Popen([sys.executable, "-m", "sovereign.browser.document_reader", url] + (["--same-origin-redirects"] if follow_redirects else []),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            while True:
                if should_stop is not None and should_stop():
                    return {"status": "cancelled"}
                remaining = deadline - monotonic()
                if remaining <= 0:
                    return {"status": "failed", "error_type": "DeadlineExceeded"}
                try:
                    output, _ = process.communicate(timeout=min(.2, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
            if process.returncode != 0 or len(output) > 200000:
                return {"status": "failed", "error_type": "WorkerFailure"}
            result = json.loads(output)
            if not isinstance(result, dict):
                raise ValueError("Invalid worker result.")
            return result
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


def main():
    try:
        result = {"status": "completed", "evidence": retrieve(sys.argv[1], follow_redirects=sys.argv[2:]==["--same-origin-redirects"])}
    except Exception as error:
        result = {"status": "failed", "error_type": type(error).__name__}
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
