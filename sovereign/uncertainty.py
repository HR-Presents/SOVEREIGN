from dataclasses import dataclass
from difflib import SequenceMatcher

from sovereign.commands import Command, CommandRouter


@dataclass(frozen=True, slots=True)
class CommandCandidate:

    command: Command
    phrase: str
    similarity: float


class UncertaintyDetector:

    THRESHOLD = 0.82

    TARGETS = {
        Command.EXIT: (
            "shut down sovereign",
            "close sovereign",
            "exit sovereign",
        ),
        Command.RESET: (
            "clear the conversation",
            "reset the conversation",
        ),
        Command.STATUS: (
            "show runtime status",
            "display runtime configuration",
        ),
    }

    def __init__(self):

        self.router = CommandRouter()

    def detect(self, message):

        normalized = self.router.normalize(message)

        if not normalized:
            return None

        if self.router.classify(message) != Command.CONVERSATION:
            return None

        words = set(normalized.split())

        protected_words = {
            "not", "never", "dont", "don",
            "explain", "why", "what", "if",
            "computer", "windows", "laptop",
        }

        if words.intersection(protected_words):
            return None

        if len(normalized.split()) > 8:
            return None

        best = None

        for command, phrases in self.TARGETS.items():

            for phrase in phrases:

                score = SequenceMatcher(
                    None,
                    normalized,
                    phrase,
                    autojunk=False,
                ).ratio()

                if score < self.THRESHOLD:
                    continue

                if best is None or score > best.similarity:

                    best = CommandCandidate(
                        command=command,
                        phrase=phrase,
                        similarity=score,
                    )

        return best
