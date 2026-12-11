"""Explicitly authorized public-page controls, without form submission."""
from copy import deepcopy
from time import monotonic
from uuid import uuid4
from sovereign.browser.interaction import BrowserInteraction

# Conservative: only standalone controls, never controls associated with forms.
SELECTOR = 'input[type=search],input[type=text],input[type=checkbox],select'
DESCRIBE = '''n => {
 if (!n.isConnected || n.form || n.closest('form,[contenteditable],[inert],[hidden]') || n.disabled || n.readOnly || n.multiple || n.autocomplete && n.autocomplete !== 'off') return null;
 const label = (n.getAttribute('aria-label') || Array.from(n.labels || []).map(x=>x.innerText).join(' ') || '').trim().slice(0,200);
 const meta = [label,n.name,n.id,n.placeholder,n.getAttribute('autocomplete')].join(' ');
 if (!label || /pass|secret|token|credential|login|user.?name|email|phone|address|card|pin|otp|auth|account|payment|ssn|birth|security/i.test(meta)) return null;
 const op = n.tagName === 'SELECT' ? 'select' : n.type === 'checkbox' ? 'check' : ['text','search'].includes(n.type) ? 'fill' : null;
 if (!op) return null;
 return {operation:op,label:label,options:op==='select'?Array.from(n.options).slice(0,50).map(o=>({value:o.value,label:o.text.slice(0,120),disabled:o.disabled||!!o.closest('optgroup[disabled]')})):[]};
}'''

class AdvancedBrowserInteraction(BrowserInteraction):
    def observe(self):
        self.snapshot = None
        page = self.page()
        url, generation = page.url, self.engine._generation
        items = {}
        for node in page.query_selector_all(SELECTOR)[:50]:
            if not node.is_visible() or not node.is_enabled(): continue
            meta = node.evaluate(DESCRIBE)
            if isinstance(meta, dict) and meta.get('operation') in {'fill','check','select'}:
                items[uuid4().hex] = (node, meta)
        if self.page() is not page or page.url != url or self.engine._generation != generation:
            raise PermissionError('Page changed.')
        token = uuid4().hex
        self.snapshot = (token,page,url,generation,monotonic()+30,items)
        return {'snapshot_id':token,'elements':[dict(id=k,**deepcopy(v[1])) for k,v in items.items()]}

    def execute(self, snapshot_id, element_id, value, *, authorize, should_stop=lambda:False):
        snap, self.snapshot = self.snapshot, None
        if snap is None or snap[0] != snapshot_id: raise PermissionError('Unknown or consumed snapshot.')
        _,page,url,generation,expires,items = snap
        def check():
            if monotonic() >= expires or self.page() is not page or page.url != url or self.engine._generation != generation:
                raise PermissionError('Stale observation.')
        check()
        if element_id not in items: raise PermissionError('Unknown element.')
        node,meta = items[element_id]
        op = meta['operation']
        if op == 'check':
            if type(value) is not bool: raise ValueError('Boolean required.')
        elif not isinstance(value,str) or len(value)>200 or any(ord(c)<32 or ord(c)==127 for c in value):
            raise ValueError('Invalid public value.')
        if op == 'select' and sum(o['value']==value and not o['disabled'] for o in meta['options']) != 1:
            raise PermissionError('Option unavailable or ambiguous.')
        if should_stop(): return {'status':'cancelled'}
        if authorize(url,op,element_id,value) is not True: return {'status':'denied'}
        check()
        if should_stop(): return {'status':'cancelled'}
        if not node.is_visible() or not node.is_enabled() or node.evaluate(DESCRIBE)!=meta:
            raise PermissionError('Control changed.')
        try:
            if op=='fill': node.fill(value,timeout=3000)
            elif op=='check': node.set_checked(value,timeout=3000)
            else: node.select_option(value=value,timeout=3000)
            check()
            verified = node.evaluate(DESCRIBE)==meta and (node.is_checked() if op=='check' else node.input_value(timeout=3000))==value
            return {'status':'completed' if verified else 'unverified','action_verified':verified,'operation':op}
        except Exception:
            return {'status':'outcome_unknown','action_verified':False,'operation':op}

    def scroll(self, pixels, *, authorize, should_stop=lambda:False):
        self.snapshot = None
        if type(pixels) is not int or not 1<=abs(pixels)<=1000: raise ValueError('Invalid scroll distance.')
        page = self.page(); url=page.url; generation=self.engine._generation
        if should_stop(): return {'status':'cancelled'}
        if authorize(url,'scroll',None,pixels) is not True: return {'status':'denied'}
        if should_stop(): return {'status':'cancelled'}
        if self.page() is not page or page.url!=url or generation!=self.engine._generation: raise PermissionError('Stale page.')
        try:
            before=page.evaluate('() => window.scrollY')
            page.evaluate('dy => window.scrollBy({top:dy,behavior:"instant"})',pixels)
            after=page.evaluate('() => window.scrollY')
            verified=self.page() is page and page.url==url and generation==self.engine._generation and (after-before)*pixels>0
            return {'status':'completed' if verified else 'unverified','action_verified':verified}
        except Exception: return {'status':'outcome_unknown','action_verified':False}
