"""Bounded cross-subsystem orchestration; never grants subsystem permissions."""
import re
from urllib.parse import urlsplit

RESEARCH = r"(?:Analyze|Deep analyze) https://[^\s]+ and answer: [^\r\n]+"

def research_text(previous):
    evidence=previous["result"].get("research_evidence")
    if type(evidence) is not dict or evidence.get("quotation_verified") is not True:
        raise ValueError("Missing verified quotation")
    quote, url = evidence.get("quotation"), evidence.get("source_url")
    if type(quote) is not str or not quote.strip() or len(quote)>2000 or any(ord(c)<32 and c not in "\n\t" for c in quote):
        raise ValueError("Invalid quotation")
    if type(url) is not str or len(url)>1000 or any(c.isspace() for c in url):
        raise ValueError("Invalid source")
    source=urlsplit(url); requested=urlsplit(re.search(r"https://[^\s]+",previous["command"],re.I).group())
    if source.scheme!="https" or not source.hostname or source.hostname!=requested.hostname or source.username or source.password or source.port not in (None,443):
        raise ValueError("Source outside authorized host")
    return quote+"\nSource: "+url+"\nQuotation verified; meaning not independently verified."


def plan(text):
    if not isinstance(text, str) or len(text)>2000:
        return None
    if not text.casefold().startswith("workflow: "):
        return None
    parts=text[10:].split(" then ")
    if len(parts)<2: return []
    from sovereign.intelligence.capabilities import validate
    return validate(parts)


def execute(turn,text,steps,allow,dispatch,writer=None):
    if not steps:
        return {"status":"unsupported","steps":[]}
    if turn.stop_reason():
        return {"status":turn.stop_reason(),"steps":[]}
    if allow(turn,text,["Review workflow; subsystem approvals remain required",*steps]) is not True:
        return {"status":turn.stop_reason() or "denied","steps":[]}
    records=[]
    for step in steps:
        if turn.stop_reason():
            return {"status":turn.stop_reason(),"steps":records}
        try:
            if step=="write previous result in notepad":
                if not records or writer is None:
                    raise ValueError("Missing result or writer")
                previous=records[-1]
                if re.fullmatch(RESEARCH,previous["command"],re.I):
                    value=research_text(previous)
                else:
                    value=previous["result"].get("summary")
                    if not re.fullmatch(r"(?:calculate|what is) [0-9. +*/()\-]+\??",previous["command"],re.I):
                        raise ValueError("Invalid result origin")
                    if type(value) is not str or len(value)>160 or not re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?",value):
                        raise ValueError("Invalid calculation result")
                    from sovereign.intelligence.calculation import calculate
                    expression=previous["command"].split(" ",1)[1] if previous["command"].lower().startswith("calculate ") else previous["command"][8:]
                    if calculate(expression.rstrip("?"))!=value:
                        raise ValueError("Result mismatch")
                if allow(turn,text,["Write exact result to Notepad: "+value]) is not True:
                    return {"status":turn.stop_reason() or "denied","steps":records}
                if turn.stop_reason():
                    return {"status":turn.stop_reason(),"steps":records}
                evidence=writer(value)
                result={"status":"completed" if evidence.get("content_verified") is True else "failed","evidence":evidence}
            else:
                result=dispatch(step)
            status=result.get("status","outcome_unknown")
        except Exception:
            return {"status":"failed","steps":records}
        records.append({"command":step,"status":status,"result":result})
        if turn.stop_reason() or status!="completed":
            return {"status":turn.stop_reason() or "incomplete","steps":records}
    return {"status":"completed","steps":records,"objective_semantically_verified":False}
