import re
from enum import Enum


class Command(str, Enum):

    EXIT = "exit"
    RESET = "reset"
    STATUS = "status"
    CONVERSATION = "conversation"


class CommandRouter:

    EXIT_COMMANDS = frozenset({
        "exit",
        "quit",
        "exit sovereign",
        "quit sovereign",
        "close sovereign",
        "close the assistant",
        "exit the assistant",
        "shut down the assistant",
        "sovereign exit",
        "sovereign quit",
        "shut down sovereign",
        "shutdown sovereign",
        "sovereign shut down",
        "sovereign shutdown",
        "stop sovereign",
        "terminate sovereign",
    })

    RESET_COMMANDS = frozenset({
        "reset",
        "reset conversation",
        "clear conversation",
        "clear the conversation",
        "reset the conversation",
        "clear the chat",
        "clear our conversation",
        "reset our conversation",
        "clear chat",
        "start a new conversation",
    })

    STATUS_COMMANDS = frozenset({
        "status",
        "system status",
        "sovereign status",
        "runtime status",
        "show runtime status",
        "show me the runtime status",
        "show system status",
        "show runtime configuration",
        "show the runtime configuration",
        "display runtime configuration",
        "display the runtime configuration",
        "display runtime configuration without the llm interface",
        "display runtime configuration without llm inference",
        "what is your runtime status",
        "what is your configuration",
    })

    @staticmethod
    def normalize(message):

        message = message.casefold().strip()

        message = re.sub(
            r"[^\w\s]", " ", message
        )

        message = " ".join(message.split())

        return message

    def classify(self, message):

        normalized = self.normalize(message)

        normalized = re.sub(
            r"^(can you|could you|would you|please)\s+",
            "",
            normalized,
        )

        normalized = re.sub(
            r"\s+please$",
            "",
            normalized,
        )

        if normalized in self.EXIT_COMMANDS:
            return Command.EXIT

        if normalized in self.RESET_COMMANDS:
            return Command.RESET

        if normalized in self.STATUS_COMMANDS:
            return Command.STATUS

        return Command.CONVERSATION
