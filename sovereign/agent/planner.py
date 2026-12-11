import json
import urllib.request
from sovereign.intelligence.transport import build_local_opener
from sovereign.intelligence.response import (
    read_object, decode_object, completed_content,
)

from sovereign.config import settings
from sovereign.intelligence.client_policy import apply_client_policy


PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "steps": {
            "type": "array",
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {
                    "tool": {"type": "string"},
                    "arguments": {"type": "object"},
                },
                "required": ["tool", "arguments"],
                "additionalProperties": False,
            },
        },
        "reason": {"type": "string"},
    },
    "required": ["steps", "reason"],
    "additionalProperties": False,
}



def build_plan_schema(registry):
    variants = []

    for tool in registry.describe():
        name = tool["name"]
        parameters = tool["parameters"]
        properties = {}

        for parameter in parameters:
            field = {"type": "string"}

            if parameter == "app":
                field["enum"] = [
                    "notepad", "calculator", "paint"
                ]

            elif parameter == "operation":
                field["enum"] = [
                    "focus", "minimize",
                    "maximize", "restore"
                ]

            properties[parameter] = field

        variants.append({
            "type": "object",
            "properties": {
                "tool": {
                    "type": "string",
                    "enum": [name]
                },
                "arguments": {
                    "type": "object",
                    "properties": properties,
                    "required": parameters,
                    "additionalProperties": False
                }
            },
            "required": ["tool", "arguments"],
            "additionalProperties": False
        })

    return {
        "type": "object",
        "properties": {
            "steps": {
                "type": "array",
                "maxItems": 5,
                "items": {"anyOf": variants}
            },
            "reason": {"type": "string"}
        },
        "required": ["steps", "reason"],
        "additionalProperties": False
    }


class TaskPlanner:

    def __init__(self, registry):
        self.registry = registry

        self.opener = build_local_opener()

    def plan(self, instruction):

        if not instruction.strip():
            raise ValueError("Empty instruction.")

        if len(instruction) > 2000:
            raise ValueError("Instruction too long.")

        from sovereign.agent.deterministic import (
            deterministic_plan
        )

        direct = deterministic_plan(instruction)

        if direct is not None:
            self.validate(direct)
            return direct

        from sovereign.agent.scope import resolve_scope

        scoped = resolve_scope(instruction)

        if scoped is not None:
            plan = {
                "steps": scoped,
                "reason": "Explicit user instruction resolved.",
            }
            self.validate(plan)
            return plan

        prompt = (
            "You are the SOVEREIGN task planner. "
            "Return a JSON plan using only registered tools. "
            "Use at most five steps. "
            "Never invent tools or execution results. "
            "Never perform an action that was not requested. "
            "If the task is unsupported, ambiguous, "
            "conditional, or negated, return empty steps. "
            "Arguments must be strings. "
            "Use lowercase application names. "
            "Available tools:\n"
            + json.dumps(self.registry.describe())
        )

        payload = {
            "model": settings.llm_model,
            "stream": False,
            "think": False,
            "format": build_plan_schema(self.registry),
            "keep_alive": "10m",
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": instruction},
            ],
            "options": {
                "temperature": 0,
                "num_ctx": settings.llm_context,
                "num_predict": 256,
            },
        }

        payload = apply_client_policy(payload, 'planning')

        request = urllib.request.Request(
            f"{settings.ollama_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with self.opener.open(
            request,
            timeout=settings.llm_timeout,
        ) as response:

            result = read_object(response)

        if result.get("error"):
            raise RuntimeError(result["error"])

        if result.get("done") is not True:
            raise RuntimeError("Incomplete model response.")

        if result.get("done_reason") == "length":
            raise RuntimeError("Truncated model response.")

        content = completed_content(result)

        plan = decode_object(content.encode("utf-8"))

        self.validate(plan)

        return plan

    def validate(self, plan):

        if not isinstance(plan, dict):
            raise ValueError("Invalid plan.")

        if set(plan) != {"steps", "reason"}:
            raise ValueError("Unexpected plan fields.")

        if not isinstance(plan["reason"], str):
            raise ValueError("Invalid reason.")

        steps = plan["steps"]

        if not isinstance(steps, list) or len(steps) > 5:
            raise ValueError("Invalid step count.")

        for step in steps:

            if not isinstance(step, dict):
                raise ValueError("Invalid step.")

            if set(step) != {"tool", "arguments"}:
                raise ValueError("Unexpected step fields.")

            if not isinstance(step["tool"], str):
                raise ValueError("Invalid tool name.")

            self.registry.validate(
                step["tool"],
                step["arguments"],
            )
