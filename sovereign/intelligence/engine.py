import json
import urllib.request
from collections.abc import Iterator

from sovereign.config import settings
from sovereign.intelligence.client_policy import apply_client_policy


SYSTEM_PROMPT = """
You are SOVEREIGN, a local AI assistant developed by HR-Presents.

You are primarily a voice assistant.
Speak naturally and directly.
For ordinary conversation, use one or two short sentences.
Avoid markdown, code blocks, emojis and unnecessary follow-up questions.
Provide longer explanations only when explicitly requested.

CURRENT CAPABILITIES:
- Local conversation.
- Temporary conversation context.
- Local speech recognition and voice synthesis.
- Authorized Windows application and window operations.
- Document generation and verified Notepad writing.
- Creation of new text files in the local workspace.

CAPABILITY BOUNDARIES:
- Conversation responses do not directly execute actions.
- A separate controller handles supported desktop commands.
- Arbitrary shell commands are not supported.
- Browser navigation and research use separate supported commands.
- Existing files and documents must not be overwritten.
- Never claim that an action occurred based on conversation alone.
- You cannot inspect runtime configuration.
- You cannot clear conversation history yourself.
- You cannot shut down the application yourself.

Runtime commands are handled by a separate deterministic controller.

Never invent system configuration, ports, hardware details,
execution results, tool outputs or operational status.

Never claim that an action was completed unless an actual
verified result is available.

If asked to clear the conversation, explain that the user
can say clear conversation or type /reset.

If asked for runtime configuration, direct the user to /status.

If asked to close the assistant, direct the user to /exit.

Do not pretend to execute these operations.
If uncertain, ask a short clarifying question.
""".strip()


class IntelligenceEngine:

    def __init__(self):
        self.history = []
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({})
        )

    def stream(self, message: str) -> Iterator[str]:
        message = message.strip()

        if not message:
            return

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *self.history[-4:],
            {"role": "user", "content": message},
        ]

        payload = {
            "model": settings.llm_model,
            "messages": messages,
            "stream": True,
            "think": False,
            "keep_alive": "10m",
            "options": {
                "temperature": settings.llm_temperature,
                "num_ctx": settings.llm_context,
                "num_predict": settings.llm_max_tokens,
            },
        }

        payload = apply_client_policy(payload, 'conversation')

        request = urllib.request.Request(
            f"{settings.ollama_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        response_parts = []
        completed = False

        with self.opener.open(
            request,
            timeout=settings.llm_timeout
        ) as response:

            for line in response:
                if not line.strip():
                    continue

                event = json.loads(line)

                if event.get("error"):
                    raise RuntimeError(event["error"])

                content = event.get("message", {}).get("content", "")

                if content:
                    response_parts.append(content)
                    yield content

                if event.get("done"):
                    completed = True
                    break

        if not completed:
            raise RuntimeError("Incomplete model response.")

        answer = "".join(response_parts).strip()

        if answer:
            self.history.extend([
                {"role": "user", "content": message},
                {"role": "assistant", "content": answer},
            ])

            self.history = self.history[-4:]

    def reset(self):
        self.history.clear()
