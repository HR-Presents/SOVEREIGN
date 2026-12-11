"""Conservative question-aware extractive answers, without execution authority."""
import re
from sovereign.agent.evidence import EvidenceReasoner, select_passages


def definition_subject(question):
    match = re.fullmatch(r"(?:what is|what are|define)\s+(.+?)[?.!]*", question.strip(), re.I)
    return match.group(1).strip() if match else None


def definition_candidate(subject, passage):
    # A grammatical cue, not proof of semantic correctness.
    pattern = r"(?<!\w)" + re.escape(subject) + r"\s+(?:(?:is|are)\s+(?:a|an|the)\s+|refers?\s+to\s+|means\s+)\w"
    return re.search(pattern, passage, re.I) is not None


class GroundedAnswerReasoner(EvidenceReasoner):
    def candidates(self, question, original):
        subject = definition_subject(question)
        if subject is None:
            return super().candidates(question, original)
        return select_passages(question, original, quality_only=True,
                               predicate=lambda passage: definition_candidate(subject, passage))

    def analyze(self, question, record):
        result = super().analyze(question, record)
        if result.get("status") == "evidence_selected":
            result["answer"] = result["quotation"]
            result["answer_mode"] = "extractive"
        return result
