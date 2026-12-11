
from sovereign.memory.context import ContextMemory


def record_outcome(runtime, category, outcome, verified=False):

    try:

        if getattr(runtime, "context_memory", None) is None:
            runtime.context_memory = ContextMemory()

        runtime.context_memory.record_task(
            category, outcome, verified
        )

    except Exception as error:

        print(
            f"[MEMORY] Task history unavailable: "
            f"{type(error).__name__}"
        )


def spoken_memory_response(result):

    if result.get("operation") not in {"list", "recall"}:
        return result["message"]

    memories = result.get("memories", [])

    if not memories:
        return "I could not find any matching memories."

    parts = []

    for item in memories[:3]:

        content = item["content"]

        if len(content) > 180:
            content = content[:180] + "..."

        parts.append(
            f"Memory {item['id']}: {content}"
        )

    answer = " ".join(parts)

    if len(memories) > 3:
        answer += " More memories are displayed on screen."

    return answer
