"""Opt-in local natural-language workflow planning; no execution authority."""
import re
import time
from sovereign.intelligence.orchestration import plan
from sovereign.intelligence.capabilities import CATALOG, validate


def natural_plan(text, turn, model=None):
    if not isinstance(text, str) or len(text)>2000:
        return None
    # Explicit natural-language task prefix avoids hijacking ordinary conversation.
    if not text.casefold().startswith("task: "):
        return None
    request=text[6:].strip()
    if not request or turn.stop_reason():
        return []
    # Exact bounded grammar, not a general natural-language interpreter.
    direct=re.fullmatch(r"calculate ([0-9. +*/()\-]+) and write (?:the )?result in notepad[.!]?",request,re.I)
    if direct:
        return plan("workflow: calculate "+direct.group(1).strip()+" then write previous result in notepad") or []
    if model is None:
        from sovereign.intelligence.structured import ask
        model=ask
    schema={"type":"object","properties":{"steps":{"type":"array","items":{"type":"string"},"maxItems":8}},"required":["steps"],"additionalProperties":False}
    try:
        answer=model("planning", "Translate the request into 1 to 8 ordered commands matching the supplied capability patterns. Do not invent actions or URLs. Return empty steps for unsupported requests. Transfer only immediately after calculation or research. No shell. JSON only.", {"request":request,"capabilities":[{"name":n,"pattern":p} for n,p,_ in CATALOG]}, schema, deadline=time.monotonic()+60, should_stop=lambda:bool(turn.stop_reason()))
    except Exception:
        return []
    if turn.stop_reason() or type(answer) is not dict or set(answer)!={"steps"}:
        return []
    steps=answer["steps"]
    if type(steps) is not list or not 1<=len(steps)<=8:
        return []
    if any(type(s) is not str or not s.strip() or len(s)>1000 or " then " in s or "\n" in s or "\r" in s for s in steps):
        return []
    # Never let the planner introduce a network destination.
    urls=set(re.findall(r"https://[^\s]+",request))
    if any(url not in urls for s in steps for url in re.findall(r"https://[^\s]+",s)):
        return []
    validated=validate(steps)
    return validated or []
