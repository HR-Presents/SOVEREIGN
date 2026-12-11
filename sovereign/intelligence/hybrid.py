"""Explicit local arithmetic and authorized research routing."""
import re
from sovereign.intelligence.calculation import calculate
from sovereign.browser.policy import BrowserPolicy
from sovereign.agent.evidence import validate_question


def route(text):
    if not isinstance(text, str) or len(text)>2000 or any(c in text for c in "\r\n\x00"):
        return None
    match=re.fullmatch(r"(?:calculate|what is) ([0-9. +*/()\-]+)\??", text.strip(), re.I)
    if match:
        try:
            return ("calculation", calculate(match[1]))
        except (ValueError, SyntaxError, ArithmeticError):
            return ("calculation_error", None)
    match=re.fullmatch(r"(Analyze|Deep analyze) (https://[^\s]+) and answer: (.+)", text.strip(), re.I)
    if match:
        try:
            BrowserPolicy.validate(match[2])
            question=validate_question(match[3])
        except (ValueError, PermissionError, TypeError):
            return ("research_error", None)
        return ("research", (match[2], question, match[1].lower().startswith("deep")))
    return None
