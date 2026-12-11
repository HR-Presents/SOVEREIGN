import json
import urllib.request
from sovereign.intelligence.transport import build_local_opener
from sovereign.intelligence.response import (
    read_object, completed_content,
)

from sovereign.config import settings
from sovereign.intelligence.client_policy import apply_client_policy


class DocumentIntelligence:

    def __init__(self):
        self.opener = build_local_opener()

    def generate(self, instruction):

        if not isinstance(instruction, str):
            raise ValueError("Invalid document instruction.")

        instruction = instruction.strip()

        if not instruction or len(instruction) > 2000:
            raise ValueError("Invalid instruction length.")

        payload = {
            "model": settings.llm_model,
            "stream": False,
            "think": False,
            "keep_alive": "10m",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are SOVEREIGN's document writer. "
                        "Produce the requested document itself. "
                        "Use clear, professional plain text. "
                        "Do not introduce yourself. "
                        "Do not claim to have performed actions. "
                        "Do not invent factual system information. "
                        "Keep the document concise and complete. ""Aim for 250 to 450 words unless otherwise requested."
                    )
                },
                {
                    "role": "user",
                    "content": instruction
                }
            ],
            "options": {
                "temperature": 0.4,
                "num_ctx": 4096,
                "num_predict": 1536
            }
        }

        payload = apply_client_policy(payload, 'documents')

        request = urllib.request.Request(
            f"{settings.ollama_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        with self.opener.open(
            request,
            timeout=settings.llm_timeout
        ) as response:
            result = read_object(response)

        if result.get("error"):
            raise RuntimeError(result["error"])

        if result.get("done") is not True:
            raise RuntimeError("Incomplete document generation.")

        if result.get("done_reason") == "length":
            raise RuntimeError("Document generation exceeded token limit.")

        text = completed_content(result).strip()

        if not text or len(text) > 20000:
            raise RuntimeError("Invalid generated document.")

        return text
