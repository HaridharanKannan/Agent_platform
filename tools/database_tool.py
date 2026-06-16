"""Database tool: safe SQLite read/write operations."""

from __future__ import annotations

import json
from typing import Any

from loguru import logger
from database.init_db import get_connection


BLOCKED_KEYWORDS = {"drop", "delete", "truncate", "alter", "attach", "detach"}


def _is_write_query(sql: str) -> bool:
    first = sql.strip().lower().split()[0] if sql.strip() else ""
    return first in {"insert", "update", "delete", "replace", "create", "drop", "alter"}


def _is_dangerous(sql: str) -> bool:
    lower = sql.lower()
    return any(kw in lower for kw in BLOCKED_KEYWORDS)


async def db_query(sql: str, params: list | None = None) -> str:
    """Execute a read-only SQL query and return results as JSON."""
    if _is_write_query(sql):
        return '[Error: Use db_execute for write operations.]'

    try:
        async with get_connection() as db:
            cur = await db.execute(sql, params or [])
            rows = await cur.fetchall()
            result = [dict(r) for r in rows]
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        logger.error(f"DB query error: {e}")
        return f"[Error: {e}]"


async def db_execute(sql: str, params: list | None = None) -> str:
    """Execute a write SQL statement (INSERT / UPDATE)."""
    if not _is_write_query(sql):
        return '[Error: Use db_query for read operations.]'
    if _is_dangerous(sql):
        return '[Error: Destructive SQL blocked. Use the admin interface.]'

    try:
        async with get_connection() as db:
            cur = await db.execute(sql, params or [])
            await db.commit()
            return f"OK. Rows affected: {cur.rowcount}"
    except Exception as e:
        logger.error(f"DB execute error: {e}")
        return f"[Error: {e}]"


async def db_schema() -> str:
    """Return the database schema."""
    sql = "SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name"
    try:
        async with get_connection() as db:
            cur = await db.execute(sql)
            rows = await cur.fetchall()
        lines = []
        for r in rows:
            lines.append(f"-- Table: {r['name']}\n{r['sql']}\n")
        return "\n".join(lines)
    except Exception as e:
        return f"[Error: {e}]"


def register_database_tools(registry) -> None:
<<<<<<< HEAD
    from tools.registry import ToolCategory, ToolType
    _kw = dict(tool_type=ToolType.PLATFORM, category=ToolCategory.DATA, source="tools.database_tool", tags=["database", "sql"])
=======
>>>>>>> origin/main
    registry.register(
        name="db_query",
        description="Execute a read-only SQL query on the platform database",
        permission="tools:database:read",
        handler=db_query,
<<<<<<< HEAD
        metadata={
            "param_sql":    "SELECT SQL statement to run (read-only; no INSERT/UPDATE/DROP allowed)",
            "param_params": "Optional list of positional bind parameters for the SQL query (e.g. ['value1', 2])",
        },
        **_kw,
=======
>>>>>>> origin/main
    )
    registry.register(
        name="db_execute",
        description="Execute an INSERT or UPDATE SQL statement (requires approval)",
        permission="tools:database:write",
        handler=db_execute,
        requires_approval=True,
<<<<<<< HEAD
        metadata={
            "param_sql":    "INSERT or UPDATE SQL statement to execute (destructive operations are blocked)",
            "param_params": "Optional list of positional bind parameters for the SQL statement",
        },
        **_kw,
=======
>>>>>>> origin/main
    )
    registry.register(
        name="db_schema",
        description="Retrieve the current database schema",
        permission="tools:database:read",
        handler=db_schema,
<<<<<<< HEAD
        **_kw,
=======
>>>>>>> origin/main
    )
