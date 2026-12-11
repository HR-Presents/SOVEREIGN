import json
from copy import deepcopy

from sovereign.agent.scope import authorize_scope

from datetime import datetime
from uuid import uuid4

from sovereign.config import settings
from sovereign.agent.tools import create_registry, verify_result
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

    def run(
        self, instruction, approve_plan=None, approve=None, *,
        stop_reason=None, progress=None,
    ):

        task_id = uuid4().hex
        results = []

        def report(state, **payload):
            if progress is not None:
                progress(state, payload)

        def stopped():
            status = stop_reason() if stop_reason is not None else None
            if status is None:
                return None
            self.audit({
                "task_id": task_id, "event": "task_finished", "status": status,
            })
            return {"task_id": task_id, "status": status, "results": results}

        self.audit({
            "task_id": task_id,
            "event": "task_started",
        })

        try:

            report("planning")
            if interruption := stopped():
                return interruption

            plan = self.planner.plan(instruction)

            self.planner.validate(plan)

            if interruption := stopped():
                return interruption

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

            if not authorize_scope(instruction, plan):
                self.audit({
                    "task_id": task_id,
                    "event": "scope_denied",
                })

                return {
                    "task_id": task_id,
                    "status": "denied",
                    "reason": "Plan does not match explicit user scope.",
                    "results": [],
                }

            # Isolate execution from mutable approval callbacks.
            authorized_plan = deepcopy(plan)

            # Require approval of the complete scoped plan.

            if (
                approve_plan is None
                or approve_plan(deepcopy(authorized_plan)) is not True
            ):
                if interruption := stopped():
                    return interruption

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
                "error_type": type(error).__name__,
            })

            return {
                "task_id": task_id,
                "status": "failed",
                "error": str(error),
                "results": [],
            }

        plan = authorized_plan

        for index, step in enumerate(plan["steps"]):

            name = step["tool"]
            arguments = deepcopy(step["arguments"])

            def scoped_approval(requested_name, requested_arguments):
                if stop_reason is not None and stop_reason() is not None:
                    return False

                if requested_name != name:
                    return False

                if requested_arguments != arguments:
                    return False

                if approve is None:
                    return False

                return approve(
                    requested_name,
                    deepcopy(requested_arguments),
                ) is True

            try:

                report("executing", step=index + 1, tool=name, total=len(plan["steps"]))
                if interruption := stopped():
                    return interruption

                self.audit({
                    "task_id": task_id,
                    "event": "step_started",
                    "step": index + 1,
                    "tool": name,
                })

                if interruption := stopped():
                    return interruption

                result = self.registry.execute(
                    name,
                    arguments,
                    approve=scoped_approval,
                )

                report("verifying", step=index + 1, tool=name, total=len(plan["steps"]))
                record = {
                    "step": index + 1,
                    "tool": name,
                    "status": (
                        "completed"
                        if verify_result(name, result)
                        else "unverified"
                    ),
                    "evidence": result,
                }

                results.append(record)

                self.audit({
                    "task_id": task_id,
                    "event": "step_result",
                    "step": record["step"],
                    "tool": name,
                    "status": record["status"],
                })
                report("step_result", step=index + 1, tool=name, status=record["status"])

                if interruption := stopped():
                    return interruption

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
                    "step": record["step"],
                    "tool": name,
                    "status": status,
                    "error_type": type(error).__name__,
                })
                report("step_result", step=index + 1, tool=name, status=status)
                if interruption := stopped():
                    return interruption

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
