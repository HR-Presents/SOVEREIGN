"""Explicit capability catalog. Registration does not confer authority."""
import re
from urllib.parse import urlsplit

CATALOG = (
    ("calculate", r"(?:calculate|what is) [0-9. +*/()\-]+\??", ""),
    ("research", r"(?:Analyze|Deep analyze) https://[^\s]+ and answer: [^\r\n]+", ""),
    ("notepad", r"(?:open|maximize) notepad|create a new notepad tab(?: and maximize notepad)?", "desktop: "),
    ("browser_open", r"browser: open https://[^\s]+", ""),
    ("browser_read", r"browser: read", ""),
    ("browser_close", r"browser: close", ""),
    ("extension_inventory", r"engineering: list", ""),
    ("transfer", r"write previous result in notepad", ""),
)

def resolve(command):
    if type(command) is not str or not command or len(command)>1000 or any(ord(c)<32 for c in command):
        return None
    for name, pattern, prefix in CATALOG:
        if re.fullmatch(pattern, command, re.I):
            if name in ("research", "browser_open"):
                try:
                    url=urlsplit(re.search(r"https://[^\s]+",command,re.I).group())
                    if not url.hostname or url.username or url.password or url.port not in (None,443) or "\\" in url.geturl():
                        return None
                except ValueError:
                    return None
            return name, prefix+ (command.lower() if name in ("notepad","transfer","browser_read","browser_close","extension_inventory") else command)
    return None

def validate(parts):
    if not 1<=len(parts)<=8: return []
    result=[]; previous=None
    for part in parts:
        match=resolve(part.strip())
        if match is None: return []
        name, command=match
        if name=="transfer" and previous not in ("calculate","research"): return []
        result.append(command); previous=name
    return result
