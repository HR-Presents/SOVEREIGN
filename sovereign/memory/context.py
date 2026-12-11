
import re

from contextlib import closing
from datetime import datetime, timezone

from sovereign.memory.store import MemoryStore


class ContextMemory(MemoryStore):

    MAX_TURNS = 100
    MAX_TASKS = 500

    def __init__(self, path=None):

        super().__init__(path)

        with closing(self.connect()) as db:
            with db:

                db.executescript("""
                    CREATE TABLE IF NOT EXISTS memory_settings (
                        name TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS conversation_turns (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_text TEXT NOT NULL,
                        assistant_text TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS task_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        category TEXT NOT NULL,
                        outcome TEXT NOT NULL,
                        verified INTEGER NOT NULL,
                        created_at TEXT NOT NULL
                    );
                """)

    @staticmethod
    def timestamp():
        return datetime.now(timezone.utc).isoformat()

    def history_enabled(self):

        with closing(self.connect()) as db:

            row = db.execute(
                """
                SELECT value FROM memory_settings
                WHERE name = 'conversation_history'
                """
            ).fetchone()

            return bool(row and row["value"] == "enabled")

    def set_history_enabled(self, enabled):

        if type(enabled) is not bool:
            raise ValueError("Expected a boolean setting.")

        with closing(self.connect()) as db:
            with db:

                db.execute(
                    """
                    INSERT INTO memory_settings(name, value)
                    VALUES ('conversation_history', ?)
                    ON CONFLICT(name)
                    DO UPDATE SET value = excluded.value
                    """,
                    ("enabled" if enabled else "disabled",)
                )

                if not enabled:
                    db.execute("DELETE FROM conversation_turns")

    @staticmethod
    def potentially_sensitive(text):

        return bool(re.search(
            r"\b(password|passphrase|secret|credential|"
            r"api[_ -]?key|private[_ -]?key|"
            r"access[_ -]?token|seed[_ -]?phrase|"
            r"recovery[_ -]?phrase)\b",
            text,
            re.IGNORECASE
        ))

    def save_turn(self, user, assistant):

        if not self.history_enabled():
            return False

        if not all(
            isinstance(value, str) and value.strip()
            for value in (user, assistant)
        ):
            return False

        if self.potentially_sensitive(user + " " + assistant):
            return False

        if len(user) > 2000 or len(assistant) > 4000:
            return False

        with closing(self.connect()) as db:
            with db:

                db.execute(
                    """
                    INSERT INTO conversation_turns
                    (user_text, assistant_text, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (user, assistant, self.timestamp())
                )

                db.execute(
                    """
                    DELETE FROM conversation_turns
                    WHERE id NOT IN (
                        SELECT id FROM conversation_turns
                        ORDER BY id DESC LIMIT ?
                    )
                    """,
                    (self.MAX_TURNS,)
                )

        return True

    def recent_messages(self, turns=2):

        if not self.history_enabled():
            return []

        turns = max(1, min(int(turns), 10))

        with closing(self.connect()) as db:

            rows = db.execute(
                """
                SELECT user_text, assistant_text
                FROM conversation_turns
                ORDER BY id DESC LIMIT ?
                """,
                (turns,)
            ).fetchall()

        messages = []

        for row in reversed(rows):

            messages.extend([
                {
                    "role": "user",
                    "content": row["user_text"]
                },
                {
                    "role": "assistant",
                    "content": row["assistant_text"]
                }
            ])

        return messages

    def clear_conversation(self):

        with closing(self.connect()) as db:
            with db:
                db.execute("DELETE FROM conversation_turns")

    def relevant_context(self, query):

        if not isinstance(query, str):
            return []

        if len(query) > 1000:
            return []

        memories = self.recall(query, limit=3)

        selected = []
        remaining = 400

        for memory in memories:

            content = memory["content"]

            if len(content) > remaining:
                continue

            selected.append({
                "id": memory["id"],
                "content": content
            })

            remaining -= len(content)

        return selected

    def record_task(self, category, outcome, verified=False):

        allowed_categories = {
            "desktop", "desktop_workflow", "research",
            "research_workflow", "browser",
            "document", "engineering", "autonomous_task"
        }

        allowed_outcomes = {
            "completed", "failed", "unverified",
            "interrupted", "denied", "unsupported",
            "insufficient_evidence", "evidence_available",
            "cancelled", "timed_out",
        }

        if category not in allowed_categories:
            raise ValueError("Unknown task category.")

        if outcome not in allowed_outcomes:
            outcome = "unverified"

        if type(verified) is not bool:
            raise ValueError("Invalid verification state.")

        with closing(self.connect()) as db:
            with db:

                db.execute(
                    """
                    INSERT INTO task_history
                    (category, outcome, verified, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        category, outcome,
                        int(verified), self.timestamp()
                    )
                )

                db.execute(
                    """
                    DELETE FROM task_history
                    WHERE id NOT IN (
                        SELECT id FROM task_history
                        ORDER BY id DESC LIMIT ?
                    )
                    """,
                    (self.MAX_TASKS,)
                )

    def recent_tasks(self, limit=10):

        limit = max(1, min(int(limit), 50))

        with closing(self.connect()) as db:

            rows = db.execute(
                """
                SELECT * FROM task_history
                ORDER BY id DESC LIMIT ?
                """,
                (limit,)
            ).fetchall()

        return [dict(row) for row in rows]

    def clear_tasks(self):

        with closing(self.connect()) as db:
            with db:
                db.execute("DELETE FROM task_history")
