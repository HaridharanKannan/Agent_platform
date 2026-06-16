"""Session lifecycle management backed by SQLite."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from loguru import logger

from config import settings
from database.init_db import get_connection
from auth.jwt_manager import jwt_manager
from auth.permissions import permission_manager


class SessionManager:

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create_session(
        self, user: dict, ip: str = "", user_agent: str = ""
    ) -> dict:
        session_id = str(uuid.uuid4())
        role = user["role"]
        workspace = f"workspace_{user['username']}"
        permissions = permission_manager.get_role_permissions(role)

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=settings.auth.access_token_expire_minutes)

        token = jwt_manager.create_token(
            user_id=user["id"],
            username=user["username"],
            role=role,
            session_id=session_id,
        )

        async with get_connection() as db:
            # expire any existing active sessions for this user
            await db.execute(
                "UPDATE sessions SET is_active = 0 WHERE user_id = ? AND is_active = 1",
                (user["id"],),
            )
            await db.execute(
                """INSERT INTO sessions
                   (session_id, user_id, role, workspace, permissions, expires_at,
                    ip_address, user_agent)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session_id,
                    user["id"],
                    role,
                    workspace,
                    json.dumps(permissions),
                    expires_at.isoformat(),
                    ip,
                    user_agent[:500] if user_agent else "",
                ),
            )
            await db.commit()

        logger.info(f"Session created for user '{user['username']}': {session_id}")
        return {
            "session_id": session_id,
            "token": token,
            "user_id": user["id"],
            "username": user["username"],
            "role": role,
            "workspace": workspace,
            "permissions": permissions,
            "expires_at": expires_at.isoformat(),
        }

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_session(self, session_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT s.*, u.username, u.email
                   FROM sessions s
                   JOIN users u ON u.id = s.user_id
                   WHERE s.session_id = ? AND s.is_active = 1""",
                (session_id,),
            )
            row = await cur.fetchone()

        if not row:
            return None

        data = dict(row)
        # check expiry
        expires = datetime.fromisoformat(data["expires_at"])
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires:
            await self.terminate_session(session_id)
            return None

        data["permissions"] = json.loads(data.get("permissions", "[]"))
        return data

    async def get_session_from_token(self, token: str) -> Optional[dict]:
        payload = jwt_manager.verify_token(token)
        if not payload:
            return None
        session_id = payload.get("session_id")
        if not session_id:
            return None
        return await self.get_session(session_id)

    async def list_active_sessions(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT s.session_id, s.role, s.workspace, s.created_at,
                          s.expires_at, s.last_seen, u.username
                   FROM sessions s
                   JOIN users u ON u.id = s.user_id
                   WHERE s.is_active = 1
                   ORDER BY s.last_seen DESC"""
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    async def touch_session(self, session_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE sessions SET last_seen = datetime('now') WHERE session_id = ?",
                (session_id,),
            )
            await db.commit()

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    async def terminate_session(self, session_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE sessions SET is_active = 0 WHERE session_id = ?",
                (session_id,),
            )
            await db.commit()
        logger.info(f"Session terminated: {session_id}")

    async def terminate_user_sessions(self, user_id: int) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE sessions SET is_active = 0 WHERE user_id = ?", (user_id,)
            )
            await db.commit()

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    async def count_active_sessions(self) -> int:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT COUNT(*) as cnt FROM sessions WHERE is_active = 1"
            )
            row = await cur.fetchone()
        return row["cnt"] if row else 0


session_manager = SessionManager()
