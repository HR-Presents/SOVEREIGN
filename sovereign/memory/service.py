
import re

from sovereign.memory.store import MemoryStore


def parse_memory_command(message):

    if not isinstance(message, str):
        return None

    message = message.strip()

    if not message or len(message) > 2000:
        return None

    match = re.fullmatch(
        r"(?:please\s+)?remember that\s+(.+)",
        message,
        re.IGNORECASE
    )

    if match:
        return "remember", match.group(1).strip()

    match = re.fullmatch(
        r"(?:please\s+)?recall\s+(.+)",
        message,
        re.IGNORECASE
    )

    if match:
        return "recall", match.group(1).strip()

    match = re.fullmatch(
        r"(?:please\s+)?forget memory\s+([0-9]{1,9})[.!]?",
        message,
        re.IGNORECASE
    )

    if match:
        return "forget", int(match.group(1))

    if message.casefold().rstrip(".!?") in {
        "what do you remember",
        "show memories",
        "list memories",
        "show memory"
    }:
        return "list", None

    return None


class MemoryService:

    def __init__(self, store=None):
        self.store = store or MemoryStore()

    def execute(self, command):

        operation, argument = command

        if operation == "remember":

            memory = self.store.remember(argument)

            return {
                "status": "completed",
                "operation": operation,
                "memory": memory,
                "message": "Memory saved locally."
            }

        if operation in {"list", "recall"}:

            memories = (
                self.store.list_memories()
                if operation == "list"
                else self.store.recall(argument)
            )

            return {
                "status": "completed",
                "operation": operation,
                "memories": memories,
                "total_stored": self.store.count(),
                "message": (
                    f"Found {len(memories)} memories."
                    if memories else
                    "No matching memories found."
                )
            }

        if operation == "forget":

            deleted = self.store.forget(argument)

            return {
                "status": (
                    "completed" if deleted else "not_found"
                ),
                "operation": operation,
                "deleted": deleted,
                "memory_id": argument,
                "message": (
                    "Memory deleted."
                    if deleted else
                    "Memory not found."
                )
            }

        raise ValueError("Unsupported memory operation.")
