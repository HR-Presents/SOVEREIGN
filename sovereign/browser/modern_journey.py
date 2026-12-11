"""Bounded observed-link navigation; not a network isolation boundary."""
from time import monotonic
from sovereign.browser.policy import BrowserPolicy

def eligible(url, host):
    try:
        return BrowserPolicy.validate(url).hostname == host and '?' not in url and '#' not in url
    except Exception:
        return False

def journey(engine, payload, authorize, stop):
    destinations = tuple(x.strip() for x in payload.split(' then '))
    page = engine.page
    source = page.url
    if not 1 <= len(destinations) <= 4 or len(set(destinations)) != len(destinations) or source in destinations or not all(eligible(x, engine.host) for x in (source, *destinations)):
        raise PermissionError('Invalid journey')
    result = {'status':'incomplete','steps':[]}
    if stop() or authorize(['Authorize observed GET navigation only; GET can change server state', *destinations]) is not True:
        result['status']='denied'; return result
    deadline=monotonic()+90
    def stopped():
        return bool(stop() or monotonic() >= deadline or not engine.broker.active() or page.is_closed())
    if stopped() or page.url != source: return result
    engine.autonomous=True
    engine.stop=stopped
    try:
        for dest in destinations:
            if stopped() or page.url != source: return result
            links=page.locator('a[href]').evaluate_all("nodes => nodes.slice(0,4096).filter(n => n.getClientRects().length && getComputedStyle(n).visibility === 'visible' && !n.closest('[hidden],[inert],[aria-hidden=true]') && !n.hasAttribute('download') && (!n.target || n.target === '_self')).map(n => n.href)")
            if dest not in links or stopped() or page.url != source: return result
            response=page.goto(dest,wait_until='domcontentloaded',timeout=10000)
            if stopped() or not response or not 200 <= response.status < 300 or page.url != dest: return result
            result['steps'].append({'verified':True})
            source=dest
        result['status']='completed'
        return result
    finally:
        # Close rather than silently restoring write-capable manual mode.
        engine.close()
