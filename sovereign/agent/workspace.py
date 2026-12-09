import hashlib
import os
import re

from sovereign.config import settings


class Workspace:

    @staticmethod
    def root():

        root = settings.data_directory / "workspace"

        root.mkdir(parents=True, exist_ok=True)

        if root.resolve() != root.absolute():
            raise PermissionError("Redirected workspace denied.")

        for parent in (root, *root.parents):
            if parent.is_symlink() or parent.is_junction():
                raise PermissionError("Redirected path denied.")

        return root

    @staticmethod
    def validate_name(filename):

        if not isinstance(filename, str):
            raise ValueError("Invalid filename.")

        if not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\.txt",
            filename,
            re.IGNORECASE
        ):
            raise ValueError("Use a simple .txt filename.")

        reserved = {
            "CON", "PRN", "AUX", "NUL",
            *{f"COM{i}" for i in range(1, 10)},
            *{f"LPT{i}" for i in range(1, 10)}
        }

        if filename.split(".")[0].upper() in reserved:
            raise ValueError("Reserved Windows filename.")

        return filename

    def save(self, filename, text):

        filename = self.validate_name(filename)

        if not isinstance(text, str) or not text.strip():
            raise ValueError("Empty document.")

        if len(text) > 20000:
            raise ValueError("Document exceeds size limit.")

        target = self.root() / filename
        payload = text.encode("utf-8")

        # Exclusive creation: never overwrite an existing file.
        with target.open("xb") as file:
            file.write(payload)
            file.flush()
            os.fsync(file.fileno())

        observed = target.read_bytes()

        return {
            "operation": "save_document",
            "path": str(target),
            "bytes_written": len(payload),
            "file_verified": observed == payload,
            "sha256": hashlib.sha256(observed).hexdigest()
        }
