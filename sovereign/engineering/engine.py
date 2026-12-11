import ast
import hashlib
import json
import os
import re
import urllib.request
from sovereign.intelligence.transport import build_local_opener
from sovereign.intelligence.response import (
    read_object, decode_object, completed_content,
)

from sovereign.config import settings
from sovereign.intelligence.client_policy import apply_client_policy


class EngineeringEngine:

    MAX_CODE_LENGTH = 30000

    def __init__(self):

        self.opener = build_local_opener()

    @staticmethod
    def validate_filename(filename):

        if not isinstance(filename, str):
            raise ValueError("Invalid filename.")

        if not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_]{0,79}\.py",
            filename
        ):
            raise PermissionError("Invalid Python filename.")

        reserved = {
            "CON", "PRN", "AUX", "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10))
        }

        if filename[:-3].upper() in reserved:
            raise PermissionError("Reserved filename.")

        return filename

    @staticmethod
    def workspace():

        root = (
            settings.data_directory / "engineering"
        ).absolute()

        for parent in [root, *root.parents]:

            if parent.is_symlink() or parent.is_junction():
                raise PermissionError(
                    "Redirected workspace denied."
                )

        root.mkdir(parents=True, exist_ok=True)

        if root.resolve() != root:
            raise PermissionError("Unsafe workspace.")

        return root

    @classmethod
    def inspect_code(cls, code):

        if not isinstance(code, str):
            raise ValueError("Invalid source code.")

        if not code.strip():
            raise ValueError("Empty source code.")

        if len(code) > cls.MAX_CODE_LENGTH:
            raise ValueError("Source code exceeds limit.")

        tree = ast.parse(code)

        compile(
            tree,
            "<sovereign-generated>",
            "exec"
        )

        functions = []
        classes = []
        imports = set()

        for node in ast.walk(tree):

            if isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                functions.append(node.name)

            elif isinstance(node, ast.ClassDef):
                classes.append(node.name)

            elif isinstance(node, ast.Import):

                imports.update(
                    alias.name for alias in node.names
                )

            elif isinstance(node, ast.ImportFrom):

                if node.module:
                    imports.add(node.module)

        return {
            "syntax_valid": True,
            "lines": len(code.splitlines()),
            "functions": functions,
            "classes": classes,
            "imports": sorted(imports),
            "executed": False,
            "security_verified": False
        }

    def generate(self, instruction):

        if not isinstance(instruction, str):
            raise ValueError("Invalid instruction.")

        instruction = instruction.strip()

        if not instruction or len(instruction) > 16000:
            raise ValueError("Invalid instruction length.")

        payload = {
            "model": settings.llm_model,
            "stream": False,
            "think": False,
            "keep_alive": "10m",
            "format": {
                "type": "object",
                "properties": {
                    "code": {"type": "string"}
                },
                "required": ["code"]
            },
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are SOVEREIGN's Python engineer. "
                        "Generate complete, readable Python 3.12 code. "
                        "Prefer the standard library. "
                        "Use clear functions and meaningful names. "
                        "Include error handling where appropriate. "
                        "Do not use markdown fences. "
                        "Do not claim the code has been tested. "
                        "Return only the requested JSON object."
                    )
                },
                {
                    "role": "user",
                    "content": instruction
                }
            ],
            "options": {
                "temperature": 0.2,
                "num_ctx": 8192,
                "num_predict": 3072
            }
        }

        payload = apply_client_policy(payload, 'engineering')

        request = urllib.request.Request(
            f"{settings.ollama_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        print(
            "[ENGINEERING] Generating Python locally...",
            flush=True
        )

        with self.opener.open(
            request,
            timeout=settings.llm_timeout
        ) as response:

            result = read_object(response)

        if result.get("error"):
            raise RuntimeError(result["error"])

        if result.get("done") is not True:
            raise RuntimeError("Incomplete generation.")

        if result.get("done_reason") == "length":
            raise RuntimeError("Generation limit reached.")

        output = decode_object(
            completed_content(result).encode("utf-8")
        )

        code = output["code"]

        if not isinstance(code, str):
            raise ValueError("Invalid generated code.")

        return code.strip() + "\n"

    def create(self, instruction, filename):

        filename = self.validate_filename(filename)

        target = self.workspace() / filename

        if target.exists() or target.is_symlink():
            raise FileExistsError(
                "Source file already exists."
            )

        code = self.generate(instruction)

        print(
            "[ENGINEERING] Validating syntax...",
            flush=True
        )

        inspection = self.inspect_code(code)

        payload = code.encode("utf-8")

        with target.open("xb") as file:

            file.write(payload)
            file.flush()
            os.fsync(file.fileno())

        observed = target.read_bytes()

        return {
            "operation": "create_python_source",
            "path": str(target),
            "file_verified": observed == payload,
            "sha256": hashlib.sha256(observed).hexdigest(),
            "bytes_written": len(payload),
            **inspection
        }


def parse_engineering_command(message):

    match = re.fullmatch(
        r"(?:create|generate|write) "
        r"(?:a )?python (?:script|program) "
        r"(.+?) (?:and )?save (?:it )?as "
        r"([A-Za-z][A-Za-z0-9_]*\.py)[.!]?",
        message.strip(),
        re.IGNORECASE
    )

    if not match:
        return None

    return match.group(1), match.group(2)
