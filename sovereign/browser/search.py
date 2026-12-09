from urllib.parse import (
    urlencode,
    urlsplit,
    parse_qs
)

from sovereign.browser.policy import BrowserPolicy


class SearchEngine:

    SEARCH_URL = "https://html.duckduckgo.com/html/"

    def __init__(self, browser):
        self.browser = browser

    @staticmethod
    def extract_destination(url):

        parsed = urlsplit(url)

        if parsed.hostname in {
            "duckduckgo.com",
            "html.duckduckgo.com",
            "www.duckduckgo.com"
        }:

            values = parse_qs(parsed.query).get("uddg", [])

            if len(values) != 1:
                return None

            url = values[0]

        try:
            parsed = BrowserPolicy.validate(url)
        except (ValueError, PermissionError):
            return None

        if parsed.hostname in {
            "duckduckgo.com",
            "html.duckduckgo.com",
            "www.duckduckgo.com"
        }:
            return None

        return url

    @staticmethod
    def select_sources(results, limit=4):

        selected = []
        seen_urls = set()
        seen_hosts = set()

        for result in results:

            url = result["url"]
            host = urlsplit(url).hostname

            if url in seen_urls:
                continue

            if host in seen_hosts:
                continue

            seen_urls.add(url)
            seen_hosts.add(host)

            selected.append(result)

            if len(selected) >= limit:
                break

        return selected

    def search(self, query):

        query = query.strip()

        if not query or len(query) > 500:
            raise ValueError("Invalid search query.")

        url = self.SEARCH_URL + "?" + urlencode({
            "q": query
        })

        print("[SEARCH] Discovering public sources...", flush=True)

        self.browser.navigate(url)

        page = self.browser.page

        raw = page.locator("a.result__a").evaluate_all("""
            nodes => nodes.slice(0, 30).map(node => ({
                title: node.innerText.trim(),
                url: node.href
            }))
        """)

        results = []

        for item in raw:

            destination = self.extract_destination(
                item["url"]
            )

            if not destination:
                continue

            if not item["title"].strip():
                continue

            results.append({
                "title": item["title"][:300],
                "url": destination
            })

        if not results:
            raise RuntimeError(
                "No usable search results. "
                "The provider may be unavailable or blocking automation."
            )

        return self.select_sources(results)
