import sqlite3
import threading
from pathlib import Path
from typing import Iterable


class SessionMemory:
    def __init__(self, database: str | Path = "hcm1.db") -> None:
        self.database = str(database)
        self.lock = threading.RLock()
        with sqlite3.connect(self.database) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id)"
            )
            columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "owner_id" not in columns:
                connection.execute(
                    "ALTER TABLE sessions ADD COLUMN owner_id TEXT NOT NULL DEFAULT ''"
                )

    def save_user_and_assistant(
        self,
        session_id: str,
        user_message: str,
        assistant_message: str,
        owner_id: str = "",
    ) -> None:
        with self.lock, sqlite3.connect(self.database) as connection:
            connection.execute(
                "INSERT OR IGNORE INTO sessions(id, owner_id) VALUES (?, ?)",
                (session_id, owner_id),
            )
            connection.execute(
                "INSERT INTO messages(session_id, role, content) VALUES (?, 'user', ?)",
                (session_id, user_message),
            )
            connection.execute(
                "INSERT INTO messages(session_id, role, content) VALUES (?, 'assistant', ?)",
                (session_id, assistant_message),
            )
            title = user_message.strip().replace("\n", " ")[:80]
            connection.execute(
                "UPDATE sessions SET title = CASE WHEN title = '' THEN ? ELSE title END, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (title, session_id),
            )

    def replace_history(
        self,
        session_id: str,
        messages: Iterable[dict[str, str]],
        owner_id: str = "",
    ) -> None:
        with self.lock, sqlite3.connect(self.database) as connection:
            connection.execute(
                "INSERT OR IGNORE INTO sessions(id, owner_id) VALUES (?, ?)",
                (session_id, owner_id),
            )
            connection.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            rows = [
                (session_id, item["role"], item["content"])
                for item in messages
                if item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str)
            ]
            connection.executemany(
                "INSERT INTO messages(session_id, role, content) VALUES (?, ?, ?)",
                rows,
            )
            first_user = next((item["content"] for item in messages if item.get("role") == "user"), "")
            title = first_user.strip().replace("\n", " ")[:80]
            connection.execute(
                "UPDATE sessions SET title = CASE WHEN title = '' THEN ? ELSE title END, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (title, session_id),
            )

    def history(self, session_id: str, owner_id: str = "") -> list[dict[str, str]]:
        with self.lock, sqlite3.connect(self.database) as connection:
            if owner_id:
                owner = connection.execute(
                    "SELECT 1 FROM sessions WHERE id = ? AND owner_id = ?",
                    (session_id, owner_id),
                ).fetchone()
                if owner is None:
                    return []
            rows = connection.execute(
                "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        return [{"role": role, "content": content} for role, content in rows]

    def list_sessions(self, owner_id: str = "") -> list[dict]:
        with self.lock, sqlite3.connect(self.database) as connection:
            if owner_id:
                rows = connection.execute(
                    "SELECT id, title, created_at, updated_at FROM sessions WHERE owner_id = ? ORDER BY updated_at DESC",
                    (owner_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT id, title, created_at, updated_at FROM sessions ORDER BY updated_at DESC"
                ).fetchall()
        return [
            {"id": session_id, "title": title, "created_at": created, "updated_at": updated}
            for session_id, title, created, updated in rows
        ]

    def delete_session(self, session_id: str, owner_id: str = "") -> None:
        with self.lock, sqlite3.connect(self.database) as connection:
            if owner_id:
                connection.execute(
                    "DELETE FROM messages WHERE session_id = ? AND session_id IN (SELECT id FROM sessions WHERE id = ? AND owner_id = ?)",
                    (session_id, session_id, owner_id),
                )
                connection.execute(
                    "DELETE FROM sessions WHERE id = ? AND owner_id = ?",
                    (session_id, owner_id),
                )
                return
            connection.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
