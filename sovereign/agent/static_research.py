"""Explicitly authorized static research; no browser or model execution authority."""
from uuid import uuid4
from sovereign.agent.evidence import EvidenceReasoner, extract_evidence, informative_passage
from sovereign.agent.grounded_answer import GroundedAnswerReasoner
from sovereign.agent.evidence_workflow import parse_evidence_objective
from sovereign.browser.document_reader import read_document


class StaticResearch:
    def __init__(self, reasoner=None):
        self.reasoner = reasoner if reasoner is not None else GroundedAnswerReasoner()

    def run(self, instruction, approve_plan, approve, should_stop=None):
        task_id = uuid4().hex
        def stopped():
            return should_stop is not None and bool(should_stop())
        def failure(status, **details):
            return {"status": status, "task_id": task_id, **details}
        parsed = parse_evidence_objective(instruction)
        if parsed is None:
            return failure("unsupported")
        if stopped():
            return failure("cancelled")
        url = parsed["url"]
        plan = {"steps": [{"tool": "read_public_document", "arguments": {"url": url}}],
                "reason": "Retrieve explicitly requested public HTML without browser interaction."}
        if approve_plan(plan) is not True or stopped():
            return failure("cancelled" if stopped() else "denied")
        if approve("read_public_document", {"url": url}) is not True:
            return failure("denied")
        try:
            fetched = read_document(url, should_stop=should_stop)
            if stopped():
                return failure("cancelled")
            if fetched.get("status") != "completed":
                return failure(fetched.get("status", "failed"), failed_tool="read_public_document",
                               error_type=fetched.get("error_type"))
            record = {"tool": "read_public_document", "status": "completed", "evidence": fetched["evidence"]}
            source, text = extract_evidence(record)
            if source != url:
                return failure("invalid_execution_evidence")
            analysis = self.reasoner.analyze(parsed["question"], record)
            if stopped():
                return failure("cancelled")
            if analysis.get("source_url") != url:
                return failure("invalid_analysis")
            status = analysis.get("status")
            quote = analysis.get("quotation")
            if status == "evidence_selected":
                start, end = analysis.get("start"), analysis.get("end")
                if not (informative_passage(quote) and type(start) is int and type(end) is int
                        and 0 <= start < end <= len(text) and text[start:end] == quote
                        and analysis.get("quotation_verified") is True):
                    return failure("invalid_analysis")
            elif status != "insufficient_evidence" or quote != "":
                return failure("invalid_analysis")
            extra = {}
            if status == "evidence_selected" and "answer" in analysis:
                if analysis["answer"] != quote or analysis.get("answer_mode") != "extractive":
                    return failure("invalid_analysis")
                extra = {"answer": quote, "answer_mode": "extractive"}
            return failure(status, **extra, question=parsed["question"], source_url=url, quotation=quote,
                           quotation_verified=status == "evidence_selected", semantic_verified=False,
                           analysis_performed=True, retrieval_mode="static_html")
        except Exception as error:
            return failure("failed", error_type=type(error).__name__)
