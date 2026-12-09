import re
from uuid import uuid4

from sovereign.agent.policy import (
    parse_desktop_command,
    authorize_action,
)
from sovereign.agent.executor import AutonomousAgent


class TaskOrchestrator:

    MAX_STEPS = 5

    def __init__(self, desktop=None, audit=None):
        if desktop is None:
            from sovereign.desktop.service import DesktopService
            desktop = DesktopService()

        self.desktop = desktop
        self.audit = audit if audit is not None else AutonomousAgent().audit

    @classmethod
    def plan(cls, instruction):
        if not isinstance(instruction, str):
            return None

        if len(instruction) > 2000:
            return None

        # Only explicit sequences are accepted at this stage.
        if '"' in instruction or "'" in instruction:
            return None

        parts = re.split(
            r"\s*,?\s+and then\s+|\s*,?\s+then\s+|\s*;\s*",
            instruction.strip(),
            flags=re.IGNORECASE,
        )

        if not 2 <= len(parts) <= cls.MAX_STEPS:
            return None

        steps = []

        for part in parts:
            parsed = parse_desktop_command(part)

            if parsed is None:
                return None

            operation, app = parsed

            if operation == "open":
                name = "open_app"
                arguments = {"app": app}
            else:
                name = "control_window"
                arguments = {
                    "app": app,
                    "operation": operation,
                }

            if not authorize_action(name, arguments):
                return None

            steps.append({
                "operation": operation,
                "application": app,
                "command": f"{operation} {app}",
            })

        return steps

    def run(self, instruction):
        task_id = uuid4().hex
        steps = self.plan(instruction)

        if steps is None:
            return {
                "task_id": task_id,
                "status": "unsupported",
                "results": [],
            }

        self.audit({
            "task_id": task_id,
            "event": "workflow_started",
            "steps": steps,
        })

        results = []
        status = "completed"

        for index, step in enumerate(steps, 1):
            print(
                f"[WORKFLOW] Step {index}/{len(steps)}: "
                f"{step['command']}",
                flush=True,
            )

            self.audit({
                "task_id": task_id,
                "event": "workflow_step_started",
                "step": index,
                "command": step["command"],
            })

            try:
                evidence = self.desktop.execute(
                    step["command"]
                )

                verified = (
                    isinstance(evidence, dict)
                    and evidence.get("window_verified") is True
                )

                record = {
                    "step": index,
                    "command": step["command"],
                    "status": (
                        "completed" if verified else "unverified"
                    ),
                    "evidence": evidence,
                }

            except KeyboardInterrupt:
                record = {
                    "step": index,
                    "command": step["command"],
                    "status": "interrupted",
                }

            except Exception as error:
                record = {
                    "step": index,
                    "command": step["command"],
                    "status": "failed",
                    "error_type": type(error).__name__,
                    "error_message": str(error)[:500],
                }

            results.append(record)

            self.audit({
                "task_id": task_id,
                "event": "workflow_step_result",
                **record,
            })

            if record["status"] != "completed":
                status = record["status"]
                break

        report = {
            "task_id": task_id,
            "status": status,
            "planned_steps": len(steps),
            "completed_steps": sum(
                result["status"] == "completed"
                for result in results
            ),
            "results": results,
        }

        self.audit({
            "task_id": task_id,
            "event": "workflow_finished",
            **report,
        })

        return report
