"""Long-term persistent memory backed by SQLite."""

from __future__ import annotations

import json
from typing import Any, Optional

from loguru import logger

from database.init_db import get_connection


class LongTermMemory:

    async def save_memory(
        self,
        user_id: int,
        key: str,
        value: Any,
        session_id: Optional[str] = None,
        memory_type: str = "general",
    ) -> None:
        serialized = json.dumps(value) if not isinstance(value, str) else value
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO memory (user_id, session_id, key, value, memory_type)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, key) DO UPDATE SET
                     value = excluded.value,
                     session_id = excluded.session_id,
                     memory_type = excluded.memory_type,
                     updated_at = datetime('now')""",
                (user_id, session_id, key, serialized, memory_type),
            )
            await db.commit()
        logger.debug(f"Memory saved: user={user_id}, key={key}")

    async def load_memory(self, user_id: int, key: str) -> Optional[Any]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT value FROM memory WHERE user_id = ? AND key = ?",
                (user_id, key),
            )
            row = await cur.fetchone()
        if not row:
            return None
        try:
            return json.loads(row["value"])
        except (json.JSONDecodeError, TypeError):
            return row["value"]

    async def load_all_memory(self, user_id: int) -> dict[str, Any]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT key, value FROM memory WHERE user_id = ?", (user_id,)
            )
            rows = await cur.fetchall()
        result = {}
        for r in rows:
            try:
                result[r["key"]] = json.loads(r["value"])
            except (json.JSONDecodeError, TypeError):
                result[r["key"]] = r["value"]
        return result

    async def delete_memory(self, user_id: int, key: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM memory WHERE user_id = ? AND key = ?", (user_id, key)
            )
            await db.commit()

    async def save_chat_message(
        self,
        thread_id: str,
        session_id: str,
        user_id: int,
        role: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO chat_history
                   (thread_id, session_id, user_id, role, content, metadata)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    thread_id,
                    session_id,
                    user_id,
                    role,
                    content,
                    json.dumps(metadata or {}),
                ),
            )
            await db.commit()

    async def load_chat_history(
        self, thread_id: str, limit: int = 50
    ) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT role, content, metadata, created_at
                   FROM chat_history
                   WHERE thread_id = ?
                   ORDER BY created_at
                   LIMIT ?""",
                (thread_id, limit),
            )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            try:
                meta = json.loads(r["metadata"])
            except Exception:
                meta = {}
            result.append({
                "role": r["role"],
                "content": r["content"],
                "metadata": meta,
                "created_at": r["created_at"],
            })
        return result


long_term_memory = LongTermMemory()
