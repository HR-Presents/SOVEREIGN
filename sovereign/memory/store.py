
import re
import sqlite3

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from sovereign.config import settings


class MemoryStore:

    MAX_MEMORY_LENGTH = 1000
    MAX_MEMORIES = 10000

    def __init__(self, path=None):

        self.path = Path(
            path or settings.data_directory / "memory.sqlite3"
        ).absolute()

        for item in (self.path, *self.path.parents):
            if item.is_symlink() or (
                hasattr(item, "is_junction")
                and item.is_junction()
            ):
                raise PermissionError("Unsafe memory database path.")

        self.path.parent.mkdir(parents=True, exist_ok=True)

        with closing(self.connect()) as db:
            with db:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS memories (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        content TEXT NOT NULL,
                        normalized TEXT NOT NULL UNIQUE,
                        created_at TEXT NOT NULL,
                        origin TEXT NOT NULL
                            CHECK(origin = 'explicit_user')
                    )
                """)

    def connect(self):

        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout = 5000")
        db.execute("PRAGMA secure_delete = ON")
        return db

    @staticmethod
    def normalize(text):
        return " ".join(text.casefold().split())

    def remember(self, content):

        if not isinstance(content, str):
            raise ValueError("Memory must be text.")

        content = " ".join(content.split())

        if not content or len(content) > self.MAX_MEMORY_LENGTH:
            raise ValueError("Invalid memory length.")

        if re.search(
            r"\b(password|passphrase|api[_ -]?key|"
            r"private[_ -]?key|access[_ -]?token|"
            r"recovery[_ -]?phrase|seed[_ -]?phrase)\b",
            content,
            re.IGNORECASE
        ):
            raise ValueError(
                "Credentials must not be stored in memory."
            )

        normalized = self.normalize(content)

        with closing(self.connect()) as db:
            with db:

                db.execute("BEGIN IMMEDIATE")

                existing = db.execute(
                    "SELECT * FROM memories WHERE normalized = ?",
                    (normalized,)
                ).fetchone()

                if existing:
                    return dict(existing)

                count = db.execute(
                    "SELECT COUNT(*) FROM memories"
                ).fetchone()[0]

                if count >= self.MAX_MEMORIES:
                    raise RuntimeError("Memory capacity reached.")

                cursor = db.execute(
                    """
                    INSERT INTO memories
                    (content, normalized, created_at, origin)
                    VALUES (?, ?, ?, 'explicit_user')
                    """,
                    (
                        content,
                        normalized,
                        datetime.now(timezone.utc).isoformat()
                    )
                )

                result = db.execute(
                    "SELECT * FROM memories WHERE id = ?",
                    (cursor.lastrowid,)
                ).fetchone()

                return dict(result)

    def list_memories(self, limit=20):

        limit = max(1, min(int(limit), 100))

        with closing(self.connect()) as db:

            rows = db.execute(
                """
                SELECT id, content, created_at, origin
                FROM memories
                ORDER BY id DESC LIMIT ?
                """,
                (limit,)
            ).fetchall()

            return [dict(row) for row in rows]

    def recall(self, query, limit=5):

        if not isinstance(query, str):
            raise ValueError("Invalid memory query.")

        if len(query) > 1000:
            raise ValueError("Memory query too long.")

        ignored = {
            "what", "which", "about", "remember",
            "recall", "tell", "with", "that",
            "this", "have", "your", "from",
            "the", "my", "is", "a", "an"
        }

        words = {
            word for word in re.findall(
                r"\w+", query.casefold()
            )
            if len(word) >= 3 and word not in ignored
        }

        if not words:
            return []

        with closing(self.connect()) as db:
            rows = db.execute(
                """
                SELECT id, content, created_at, origin
                FROM memories
                """
            ).fetchall()

        matches = []

        for row in rows:

            content_words = set(re.findall(
                r"\w+", row["content"].casefold()
            ))

            score = len(words & content_words)

            if score:
                matches.append((score, row["id"], dict(row)))

        matches.sort(
            key=lambda item: (item[0], item[1]),
            reverse=True
        )

        limit = max(1, min(int(limit), 10))

        return [item[2] for item in matches[:limit]]

    def forget(self, memory_id):

        if type(memory_id) is not int or memory_id < 1:
            raise ValueError("Invalid memory ID.")

        with closing(self.connect()) as db:
            with db:

                cursor = db.execute(
                    "DELETE FROM memories WHERE id = ?",
                    (memory_id,)
                )

                return cursor.rowcount == 1

    def count(self):

        with closing(self.connect()) as db:

            return db.execute(
                "SELECT COUNT(*) FROM memories"
            ).fetchone()[0]
