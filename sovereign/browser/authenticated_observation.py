"""Bounded DOM observation for the restricted authenticated engine."""
MAX_LINKS = 4096


def collect_links(page):
    return page.locator("a[href]").evaluate_all("""nodes => nodes.slice(0, 4096).map((node, index) => {
        const style = getComputedStyle(node);
        const rect = node.getBoundingClientRect();
        return {id: 'E' + String(index+1).padStart(4, '0'), href: node.href,
            label: (node.innerText || '').trim().slice(0,120),
            eligible: rect.width > 0 && rect.height > 0 &&
                style.visibility === 'visible' && style.display !== 'none' &&
                !node.hasAttribute('download') &&
                !node.closest('[inert],[hidden],[aria-hidden="true"],[aria-disabled="true"]') &&
                ['', '_self'].includes(node.getAttribute('target') || '')};
    })""")


def eligible_links(engine, page):
    source = page.url
    for item in collect_links(page):
        href = item.get("href")
        if item.get("eligible") is not True or not isinstance(href, str):
            continue
        if href == source or "?" in href or "#" in href:
            continue
        try:
            engine.scope.validate(href)
        except (ValueError, PermissionError, TypeError):
            continue
        yield item
