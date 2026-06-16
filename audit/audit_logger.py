"""Dual-sink audit logger: SQLite for queries + Loguru for file logs."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from loguru import logger

from config import settings, BASE_DIR


def _configure_loguru() -> None:
    logger.remove()  # remove default handler

    # Console
    logger.add(
        sys.stderr,
        level=settings.logging.level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True,
    )

    # File
    log_file = BASE_DIR / settings.logging.file
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger.add(
        str(log_file),
        level=settings.logging.level,
        rotation=settings.logging.rotation,
        retention=settings.logging.retention,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{line} - {message}",
        encoding="utf-8",
    )


class AuditLogger:
    def __init__(self):
        _configure_loguru()

    async def log(
        self,
        action_type: str,
        action_data: Optional[dict] = None,
        user_id: Optional[int] = None,
        username: Optional[str] = None,
        session_id: Optional[str] = None,
        result: str = "success",
        ip_address: Optional[str] = None,
        metadata: Optional[dict] = None,
        resource_type: str = "",
        resource_id: str = "",
        before_value: str = "",
        after_value: str = "",
    ) -> None:
        data_str = json.dumps(action_data or {})
        meta_str = json.dumps(metadata or {})

        logger.info(
            f"AUDIT | {action_type} | user={username or user_id} | "
            f"session={session_id} | result={result}"
        )

        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO audit_log
                       (user_id, username, session_id, action_type, action_data, result,
                        ip_address, metadata, resource_type, resource_id, before_value, after_value)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, username, session_id, action_type, data_str, result,
                     ip_address, meta_str, resource_type, resource_id, before_value, after_value),
                )
                await db.commit()
        except Exception as e:
            logger.error(f"Audit DB write failed: {e}")

    async def log_login(self, username: str, user_id: int, success: bool, ip: Optional[str] = None) -> None:
        await self.log(
            action_type="auth.login",
            action_data={"username": username},
            user_id=user_id,
            username=username,
            result="success" if success else "failure",
            ip_address=ip,
        )

    async def log_agent_action(
        self,
        agent_name: str,
        task: str,
        session_id: str,
        user_id: int,
        result: str = "success",
    ) -> None:
        await self.log(
            action_type=f"agent.{agent_name}",
            action_data={"task": task[:500]},
            user_id=user_id,
            session_id=session_id,
            result=result,
        )

    async def log_tool_use(
        self,
        tool_name: str,
        arguments: dict,
        session_id: str,
        user_id: int,
        result: str = "success",
    ) -> None:
        await self.log(
            action_type=f"tool.{tool_name}",
            action_data={"arguments": {k: str(v)[:200] for k, v in arguments.items()}},
            user_id=user_id,
            session_id=session_id,
            result=result,
        )

    async def log_approval(
        self,
        request_id: str,
        decision: str,
        session_id: str,
        user_id: int,
    ) -> None:
        await self.log(
            action_type="approval.decision",
            action_data={"request_id": request_id, "decision": decision},
            user_id=user_id,
            session_id=session_id,
            result=decision,
        )

    async def get_logs(
        self,
        limit: int = 100,
        offset: int = 0,
        action_filter: Optional[str] = None,
        user_filter: Optional[str] = None,
        result_filter: Optional[str] = None,
        resource_type: Optional[str] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
    ) -> list[dict]:
        from database.init_db import get_connection

        conditions: list[str] = []
        params: list[Any] = []

        if action_filter:
            conditions.append("action_type LIKE ?")
            params.append(f"%{action_filter}%")
        if user_filter:
            conditions.append("username LIKE ?")
            params.append(f"%{user_filter}%")
        if result_filter:
            conditions.append("result = ?")
            params.append(result_filter)
        if resource_type:
            conditions.append("resource_type = ?")
            params.append(resource_type)
        if from_date:
            conditions.append("timestamp >= ?")
            params.append(from_date)
        if to_date:
            conditions.append("timestamp <= ?")
            params.append(to_date)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        params.extend([limit, offset])

        async with get_connection() as db:
            cur = await db.execute(
                f"""SELECT id, timestamp, username, action_type, action_data, result,
                           ip_address, resource_type, resource_id, before_value, after_value
                    FROM audit_log
                    {where}
                    ORDER BY timestamp DESC
                    LIMIT ? OFFSET ?""",
                params,
            )
            rows = await cur.fetchall()

        result = []
        for r in rows:
            try:
                data = json.loads(r["action_data"])
            except Exception:
                data = {}
            result.append({
                "id": r["id"],
                "timestamp": r["timestamp"],
                "username": r["username"] or "system",
                "action_type": r["action_type"],
                "action_data": data,
                "result": r["result"],
                "ip_address": r["ip_address"],
                "resource_type": r["resource_type"] or "",
                "resource_id": r["resource_id"] or "",
                "before_value": r["before_value"] or "",
                "after_value": r["after_value"] or "",
            })
        return result

    async def count_logs(self) -> int:
        from database.init_db import get_connection
        async with get_connection() as db:
            cur = await db.execute("SELECT COUNT(*) as cnt FROM audit_log")
            row = await cur.fetchone()
        return row["cnt"] if row else 0


audit_logger = AuditLogger()
