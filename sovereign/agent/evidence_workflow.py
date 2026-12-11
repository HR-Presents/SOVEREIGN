"""Authorized browser evidence analysis workflow."""

import re
from time import perf_counter

from sovereign.agent.evidence import (
    EvidenceReasoner,
    validate_question,
    extract_evidence,
)
from sovereign.agent.scope import resolve_scope
from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.engine import evidence_reading


PATTERN = re.compile(
    r"Analyze (https://[^\s]+) and answer: (.+)",
    re.IGNORECASE
)


def parse_evidence_objective(instruction):

    if (
        not isinstance(instruction, str)
        or len(instruction) > 2000
        or any(c in instruction for c in "\r\n\x00")
    ):
        return None

    match = PATTERN.fullmatch(instruction.strip())

    if match is None:
        return None

    url, question = match.groups()

    try:
        BrowserPolicy.validate(url)
        question = validate_question(question)

    except (ValueError, PermissionError, TypeError):
        return None

    objective = (
        f"Open {url} then read the page "
        "then close the browser"
    )

    expected = [
        {
            "tool": "browser_navigate",
            "arguments": {"url": url},
        },
        {
            "tool": "browser_observe",
            "arguments": {},
        },
        {
            "tool": "browser_close",
            "arguments": {},
        },
    ]

    if resolve_scope(objective) != expected:
        return None

    return {
        "url": url,
        "question": question,
        "objective": objective,
    }


class EvidenceWorkflow:

    def __init__(self, agent, reasoner=None):
        self.agent = agent
        self.reasoner = (
            reasoner if reasoner is not None
            else EvidenceReasoner()
        )

    def run(
        self,
        instruction,
        approve_plan,
        approve,
        should_stop=None,
    ):

        started = perf_counter()

        def stopped():
            return (
                should_stop is not None
                and bool(should_stop())
            )

        parsed = parse_evidence_objective(instruction)

        if parsed is None:
            return {"status": "unsupported"}

        if stopped():
            return {"status": "cancelled"}

        navigation_attempted = False

        def guarded_approval(name, arguments):
            nonlocal navigation_attempted

            if stopped():
                return False

            allowed = approve(name, arguments) is True

            if allowed and name == "browser_navigate":
                navigation_attempted = True

            return allowed

        def guarded_plan(plan):
            if stopped():
                return False

            return approve_plan(plan) is True

        token = evidence_reading.set(True)
        cleanup_error = None
        try:
            result = self.agent.run(
                parsed["objective"],
                approve_plan=guarded_plan,
                approve=guarded_approval,
            )

        finally:
            evidence_reading.reset(token)
            if navigation_attempted:
                try:
                    self.agent.registry.execute(
                        "browser_close", {},
                        approve=lambda name, arguments: (
                            name == "browser_close" and arguments == {}
                        )
                    )
                except Exception as error:
                    cleanup_error = str(error)[:2000]

        if stopped():
            return {"status": "cancelled"}

        if result.get("status") != "completed" or cleanup_error is not None:
            failure = next((r for r in result.get("results", []) if r.get("status") != "completed"), {})
            return {
                "status": result.get("status", "failed") if result.get("status") != "completed" else "failed",
                "task_id": result.get("task_id"),
                "failed_tool": failure.get("tool"),
                "error": str(failure.get("error", result.get("error", result.get("reason", ""))))[:2000],
                "cleanup_error": cleanup_error,
                "analysis_performed": False,
            }

        records = result.get("results", [])

        expected = [
            "browser_navigate",
            "browser_observe",
            "browser_close",
        ]

        if (
            len(records) != 3
            or [r.get("tool") for r in records] != expected
            or any(
                r.get("status") != "completed"
                for r in records
            )
        ):
            return {
                "status": "invalid_execution_evidence"
            }

        try:
            navigation_url, _ = extract_evidence(records[0])
            observed_url, original = extract_evidence(records[1])

            if (
                navigation_url != parsed["url"]
                or observed_url != parsed["url"]
                or records[2]["evidence"].get("closed")
                is not True
            ):
                raise ValueError("Evidence mismatch.")

        except (
            ValueError, PermissionError, TypeError,
            KeyError
        ):
            return {
                "status": "invalid_execution_evidence"
            }

        if stopped():
            return {"status": "cancelled"}

        analysis = self.reasoner.analyze(
            parsed["question"], records[1]
        )

        if stopped():
            return {"status": "cancelled"}

        if (
            not isinstance(analysis, dict)
            or analysis.get("source_url") != observed_url
        ):
            return {"status": "invalid_analysis"}

        status = analysis.get("status")

        if status == "evidence_selected":

            quotation = analysis.get("quotation")
            start = analysis.get("start")
            end = analysis.get("end")

            if not (
                isinstance(quotation, str)
                and bool(quotation.strip())
                and type(start) is int
                and type(end) is int
                and 0 <= start < end <= len(original)
                and original[start:end] == quotation
                and analysis.get("quotation_verified")
                is True
            ):
                return {"status": "invalid_analysis"}

        elif status == "insufficient_evidence":

            if analysis.get("quotation") != "":
                return {"status": "invalid_analysis"}

            quotation = ""

        else:
            return {"status": "invalid_analysis"}

        return {
            "status": status,
            "task_id": result.get("task_id"),
            "question": parsed["question"],
            "source_url": observed_url,
            "quotation": quotation,
            "quotation_verified": (
                status == "evidence_selected"
            ),
            "semantic_verified": False,
            "analysis_performed": True,
            "elapsed_seconds": round(
                perf_counter() - started, 3
            ),
        }
