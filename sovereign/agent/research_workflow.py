import hashlib
import re
from uuid import uuid4
from datetime import datetime

from sovereign.agent.workspace import Workspace
from sovereign.agent.executor import AutonomousAgent


def parse_research_workflow(message):
    if not isinstance(message, str):
        return None

    if len(message) > 2000:
        return None

    match = re.fullmatch(
        r"(?:please\s+)?research\s+(.+?),?\s+"
        r"(?:and\s+)?(?:create|write|prepare)\s+"
        r"(?:a\s+)?(?:professional\s+)?report,?\s+"
        r"(?:and\s+)?save\s+(?:it\s+)?as\s+"
        r"([A-Za-z0-9_-]+\.txt),?\s+"
        r"(?:and\s+)?(?:display|show|write)\s+"
        r"(?:it|the report)\s+in\s+notepad[.!]?",
        message.strip(),
        re.IGNORECASE,
    )

    if not match:
        return None

    question, filename = match.groups()
    question = question.strip().rstrip(",")

    if not question or len(question) > 1000:
        return None

    if any(char in question for char in ('"', ";", "\n", "\r")):
        return None

    return {
        "question": question,
        "filename": filename,
    }


class ResearchWorkflow:

    def __init__(
        self,
        research,
        workspace=None,
        writer=None,
        audit=None,
    ):
        self.research = research
        self.workspace = workspace if workspace is not None else Workspace()
        self.writer = writer
        self.audit = audit if audit is not None else AutonomousAgent().audit

    @staticmethod
    def assemble_report(question, result):
        if result.get("status") != "evidence_available":
            raise RuntimeError("Insufficient research evidence.")

        findings = result.get("findings", [])

        if not findings:
            raise RuntimeError("No evidence-backed findings.")

        if not all(
            item.get("quotation_verified") is True
            for item in findings
        ):
            raise RuntimeError("Unverified quotation detected.")

        lines = [
            "SOVEREIGN | RESEARCH REPORT",
            "=" * 55,
            "",
            f"Topic: {question}",
            f"Generated: {datetime.now().astimezone().isoformat()}",
            "Method: Browser research and local AI analysis",
            "",
            "RESEARCH FINDINGS",
            "-" * 55,
            "",
        ]

        for index, finding in enumerate(findings, 1):
            lines.extend([
                f"{index}. {finding['claim']}",
                "",
                f"Evidence: {finding['evidence']}",
                f"Source: {finding['source_url']}",
                "Quotation matched against collected source text.",
                "",
            ])

        lines.extend([
            "SOURCE REGISTER",
            "-" * 55,
        ])

        for source in result.get("sources", []):
            lines.extend([
                "",
                f"[{source['id']}] {source['title']}",
                source["url"],
                f"Observed: {source['observed_at']}",
                f"Content truncated: {source.get('truncated', False)}",
            ])

        lines.extend([
            "",
            "LIMITATIONS",
            "-" * 55,
            str(result.get("limitations", "")),
            "",
            "Source quotations were checked against collected text.",
            "Claims were not independently verified for factual accuracy.",
            "Source reliability and relevance require human review.",
            f"Rejected findings: {result.get('rejected_findings', 0)}",
            f"Unavailable sources: {len(result.get('failures', []))}",
        ])

        for failure in result.get("failures", []):
            lines.append(
                f"- {failure.get('url', '')}: "
                f"{failure.get('error', 'Unavailable')}"
            )

        lines.extend([
            "",
            "=" * 55,
            "Generated locally by SOVEREIGN",
            "Developed by HR-Presents",
            "",
        ])

        text = "\n".join(lines)

        if len(text) > 20000:
            raise RuntimeError("Report exceeds document size limit.")

        return text

    def run(self, task):
        task_id = uuid4().hex

        report = {
            "task_id": task_id,
            "status": "running",
            "completed_steps": 0,
            "planned_steps": 4,
            "results": [],
        }

        stage = "preflight"

        def record(name, evidence):
            entry = {
                "stage": name,
                "status": "completed",
                "evidence": evidence,
            }

            report["results"].append(entry)
            report["completed_steps"] += 1

            self.audit({
                "task_id": task_id,
                "event": "research_workflow_step",
                **entry,
            })

        try:
            question = task["question"]
            filename = self.workspace.validate_name(
                task["filename"]
            )

            if not isinstance(question, str):
                raise ValueError("Invalid research question.")

            if not question.strip() or len(question) > 1000:
                raise ValueError("Invalid research question.")

            target = self.workspace.root() / filename

            if target.exists() or target.is_symlink():
                raise FileExistsError(
                    f"{filename} already exists."
                )

            self.audit({
                "task_id": task_id,
                "event": "research_workflow_started",
                "question": question,
                "filename": filename,
            })

            stage = "research"
            print("[WORKFLOW] 1/4 Researching...", flush=True)

            result = self.research.run(question, [])

            if result.get("status") != "evidence_available":
                raise RuntimeError("Insufficient research evidence.")

            findings = result.get("findings", [])

            if not findings or not all(
                item.get("quotation_verified") is True
                for item in findings
            ):
                raise RuntimeError("Research evidence not verified.")

            record("research", {
                "findings": len(findings),
                "sources": len(result.get("sources", [])),
                "claim_accuracy_independently_verified": False,
            })

            stage = "assemble"
            print("[WORKFLOW] 2/4 Assembling report...", flush=True)

            text = self.assemble_report(question, result)
            digest = hashlib.sha256(
                text.encode("utf-8")
            ).hexdigest()

            record("assemble", {
                "characters": len(text),
                "sha256": digest,
            })

            stage = "save"
            print("[WORKFLOW] 3/4 Saving report...", flush=True)

            saved = self.workspace.save(filename, text)

            if (
                saved.get("file_verified") is not True
                or saved.get("sha256") != digest
            ):
                raise RuntimeError("Saved report verification failed.")

            report["saved_path"] = saved["path"]
            record("save", saved)

            stage = "display"
            print("[WORKFLOW] 4/4 Displaying in Notepad...", flush=True)

            if self.writer is None:
                from sovereign.desktop.documents import DocumentController
                self.writer = DocumentController()

            displayed = self.writer.write(text)

            if displayed.get("content_verified") is not True:
                raise RuntimeError("Notepad content verification failed.")

            record("display", displayed)

            report["status"] = "completed"

        except KeyboardInterrupt:
            report["status"] = "interrupted"
            report["failed_stage"] = stage

        except Exception as error:
            report["status"] = "failed"
            report["failed_stage"] = stage
            report["error_type"] = type(error).__name__
            report["error_message"] = str(error)[:500]

        self.audit({
            "event": "research_workflow_finished",
            **report,
        })

        return report
