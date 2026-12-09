import json

from datetime import datetime
from uuid import uuid4

from sovereign.config import settings
from sovereign.agent.tools import create_registry
from sovereign.agent.planner import TaskPlanner


class AutonomousAgent:

    def __init__(self):

        self.registry = create_registry()
        self.planner = TaskPlanner(self.registry)

        self.audit_file = (
            settings.log_directory / "agent_audit.jsonl"
        )

        self.audit_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

    def audit(self, event):

        event = {
            "timestamp": datetime.now().astimezone().isoformat(),
            **event,
        }

        with self.audit_file.open(
            "a", encoding="utf-8"
        ) as file:

            file.write(json.dumps(event) + "\n")

    def run(self, instruction, approve_plan=None, approve=None):

        task_id = uuid4().hex

        self.audit({
            "task_id": task_id,
            "event": "task_started",
        })

        try:

            plan = self.planner.plan(instruction)

            self.planner.validate(plan)

            if not plan["steps"]:

                self.audit({
                    "task_id": task_id,
                    "event": "unsupported",
                })

                return {
                    "task_id": task_id,
                    "status": "unsupported",
                    "results": [],
                }

            # Initial prototype requires approval of the
            # complete plan, including read-only actions.

            if (
                approve_plan is None
                or approve_plan(plan) is not True
            ):

                self.audit({
                    "task_id": task_id,
                    "event": "plan_denied",
                })

                return {
                    "task_id": task_id,
                    "status": "denied",
                    "results": [],
                }

        except Exception as error:

            self.audit({
                "task_id": task_id,
                "event": "planning_failed",
                "error": str(error),
            })

            return {
                "task_id": task_id,
                "status": "failed",
                "error": str(error),
                "results": [],
            }

        results = []

        for index, step in enumerate(plan["steps"]):

            name = step["tool"]
            arguments = step["arguments"]

            try:

                self.audit({
                    "task_id": task_id,
                    "event": "step_started",
                    "step": index + 1,
                    "tool": name,
                    "arguments": arguments,
                })

                result = self.registry.execute(
                    name,
                    arguments,
                    approve=approve,
                )

                record = {
                    "step": index + 1,
                    "tool": name,
                    "status": (
                        "unverified"
                        if any(
                            result.get(key) is False
                            for key in (
                                "window_verified",
                                "content_verified",
                                "file_verified",
                                "verified"
                            )
                        )
                        else "completed"
                    ),
                    "evidence": result,
                }

                results.append(record)

                self.audit({
                    "task_id": task_id,
                    "event": "step_result",
                    **record,
                })

                if record["status"] == "unverified":

                    self.audit({
                        "task_id": task_id,
                        "event": "task_finished",
                        "status": "unverified"
                    })

                    return {
                        "task_id": task_id,
                        "status": "unverified",
                        "results": results
                    }

            except Exception as error:

                status = (
                    "denied"
                    if isinstance(error, PermissionError)
                    else "failed"
                )

                record = {
                    "step": index + 1,
                    "tool": name,
                    "status": status,
                    "error": str(error),
                }

                results.append(record)

                self.audit({
                    "task_id": task_id,
                    "event": "step_failed",
                    **record,
                })

                return {
                    "task_id": task_id,
                    "status": status,
                    "results": results,
                }

        status = (
            "unverified"
            if any(
                result["status"] == "unverified"
                for result in results
            )
            else "completed"
        )

        self.audit({
            "task_id": task_id,
            "event": "task_finished",
            "status": status,
        })

        return {
            "task_id": task_id,
            "status": status,
            "results": results,
        }
