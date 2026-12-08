import json
import urllib.request
from collections.abc import Iterator

from sovereign.config import settings


SYSTEM_PROMPT = """
You are SOVEREIGN, a local AI assistant developed by HR-Presents.

You communicate naturally, clearly, and concisely.
Your responses are intended primarily for spoken conversation.
Avoid unnecessary markdown, formatting, and long explanations.

Be truthful about your capabilities.
Never claim to have performed an action unless it was verified.
Do not claim access to tools that are not available.
Ask for clarification when necessary.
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
