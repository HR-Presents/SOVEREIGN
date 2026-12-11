"""Bounded transfer of selected evidence into a local document."""

import hashlib
import re

from sovereign.agent.evidence import informative_passage
from sovereign.agent.evidence_workflow import (
    parse_evidence_objective,
)
from sovereign.browser.policy import BrowserPolicy


PATTERN = re.compile(
    r"(.+)\. Save the evidence as "
    r"([A-Za-z0-9][A-Za-z0-9_-]{0,79}\.txt)\.?",
    re.IGNORECASE
)

RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *("COM" + str(i) for i in range(1, 10)),
    *("LPT" + str(i) for i in range(1, 10)),
}


def parse_transfer(instruction):

    if (
        not isinstance(instruction, str)
        or len(instruction) > 2000
        or any(c in instruction for c in "\r\n\x00")
    ):
        return None

    match = PATTERN.fullmatch(instruction.strip())

    if match is None:
        return None

    objective, filename = match.groups()

    if filename[:-4].upper() in RESERVED:
        return None

    parsed = parse_evidence_objective(objective)

    if parsed is None:
        return None

    return {
        "objective": objective,
        "filename": filename,
        "url": parsed["url"],
        "question": parsed["question"],
    }


def build_document(parsed, result):

    if not isinstance(result, dict):
        raise ValueError("Invalid evidence result.")

    if (
        result.get("status") != "evidence_selected"
        or result.get("quotation_verified") is not True
        or result.get("analysis_performed") is not True
        or result.get("source_url") != parsed["url"]
        or result.get("question") != parsed["question"]
    ):
        raise ValueError("Evidence verification failed.")

    BrowserPolicy.validate(result["source_url"])

    quotation = result.get("quotation")
    task_id = result.get("task_id")

    if (
        not isinstance(quotation, str)
        or len(quotation) > 400
        or "\x00" in quotation
        or not informative_passage(quotation)
    ):
        raise ValueError("Insufficient evidence quality.")

    if (
        not isinstance(task_id, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", task_id)
    ):
        raise ValueError("Invalid task identifier.")

    answer_lines = []
    if "answer" in result:
        if result["answer"] != quotation or result.get("answer_mode") != "extractive":
            raise ValueError("Unsupported answer provenance.")
        answer_lines = ["Extractive answer:", quotation, ""]

    return "\n".join([
        "SOVEREIGN | SOURCE EVIDENCE",
        "",
        "Question: " + parsed["question"],
        "Source: " + parsed["url"],
        "Task ID: " + task_id,
        "",
        *answer_lines,
        "Selected source quotation:",
        quotation,
        "",
        "Verification:",
        "Quotation integrity verified.",
        "Semantic correctness not independently verified.",
        "Source claims are not independently fact-checked.",
        "",
    ])


class EvidenceTransfer:

    def __init__(self, workflow, registry):
        self.workflow = workflow
        self.registry = registry

    def run(
        self,
        instruction,
        approve_plan,
        approve,
        approve_destination,
        should_stop=None,
    ):

        def stopped():
            return (
                should_stop is not None
                and bool(should_stop())
            )

        parsed = parse_transfer(instruction)

        if parsed is None:
            return {"status": "unsupported"}

        if stopped():
            return {"status": "cancelled"}

        filename = parsed["filename"]

        if approve_destination(filename) is not True:
            return {"status": "denied"}

        if stopped():
            return {"status": "cancelled"}

        result = self.workflow.run(
            parsed["objective"],
            approve_plan=approve_plan,
            approve=approve,
            should_stop=should_stop,
        )

        if stopped():
            return {"status": "cancelled"}

        if result.get("status") != "evidence_selected":
            return {
                "status": result.get("status", "failed"),
                "document_created": False,
                **{key: result[key] for key in ("task_id", "failed_tool", "error_type", "error", "cleanup_error") if key in result},
            }

        try:
            content = build_document(parsed, result)

        except (ValueError, TypeError, PermissionError):
            return {
                "status": "invalid_evidence",
                "document_created": False,
            }

        arguments = {
            "filename": filename,
            "text": content,
        }

        def authorize_write(name, proposed):
            return (
                not stopped()
                and name == "save_document"
                and proposed == arguments
            )

        if stopped():
            return {"status": "cancelled"}

        try:
            saved = self.registry.execute(
                "save_document",
                dict(arguments),
                approve=authorize_write,
            )

        except Exception as error:
            return {
                "status": "save_failed",
                "error_type": type(error).__name__,
                "document_created": None,
            }

        expected_hash = hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

        verified = (
            isinstance(saved, dict)
            and saved.get("file_verified") is True
            and saved.get("sha256") == expected_hash
        )

        return {
            "status": (
                "completed" if verified
                else "unverified_document"
            ),
            "filename": filename,
            "source_url": parsed["url"],
            "task_id": result["task_id"],
            "file_verified": verified,
            "sha256": expected_hash,
            "semantic_verified": False,
        }
