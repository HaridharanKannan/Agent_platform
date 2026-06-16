"""Authentication manager: login, registration, user management."""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Optional

import bcrypt
from loguru import logger

from config import settings, BASE_DIR
from database.init_db import get_connection
from auth.jwt_manager import jwt_manager


class AuthManager:
    def __init__(self):
        self.users_file = BASE_DIR / "auth" / "users.json"

    # ------------------------------------------------------------------
    # Password helpers
    # ------------------------------------------------------------------

    def hash_password(self, plain: str) -> str:
        return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    def verify_password(self, plain: str, hashed: str) -> bool:
        try:
            return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Bootstrap seed users from users.json
    # ------------------------------------------------------------------

    async def seed_users(self) -> None:
        if not self.users_file.exists():
            logger.warning("users.json not found; skipping seed.")
            return

        with open(self.users_file, encoding="utf-8") as f:
            data = json.load(f)

        async with get_connection() as db:
            for u in data.get("users", []):
                existing = await db.execute(
                    "SELECT id FROM users WHERE username = ?", (u["username"],)
                )
                row = await existing.fetchone()
                if row:
                    continue
                hashed = self.hash_password(u["password"])
                api_key = jwt_manager.create_api_key_token(0, u["username"], u["role"])
                await db.execute(
                    """INSERT INTO users (username, email, password_hash, role, api_key)
                       VALUES (?, ?, ?, ?, ?)""",
                    (u["username"], u["email"], hashed, u["role"], api_key),
                )
            await db.commit()
        logger.info("Seed users loaded.")

    # ------------------------------------------------------------------
    # Login
    # ------------------------------------------------------------------

    async def authenticate(self, username: str, password: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT id, username, email, password_hash, role, is_active FROM users WHERE username = ?",
                (username,),
            )
            row = await cur.fetchone()

        if not row:
            return None
        if not row["is_active"]:
            return None
        if not self.verify_password(password, row["password_hash"]):
            return None

        return {
            "id": row["id"],
            "username": row["username"],
            "email": row["email"],
            "role": row["role"],
        }

    # ------------------------------------------------------------------
    # User CRUD
    # ------------------------------------------------------------------

    async def get_user_by_id(self, user_id: int) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT id, username, email, role, is_active, created_at FROM users WHERE id = ?",
                (user_id,),
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def get_user_by_username(self, username: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT id, username, email, role, is_active, created_at FROM users WHERE username = ?",
                (username,),
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def list_users(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT id, username, email, role, api_key, mcp_api_key, external_user_id, is_active, created_at FROM users ORDER BY id"
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def create_user(
        self, username: str, email: str, password: str, role: str = "viewer"
    ) -> dict:
        hashed = self.hash_password(password)
        async with get_connection() as db:
            await db.execute(
                "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
                (username, email, hashed, role),
            )
            await db.commit()
            cur = await db.execute("SELECT last_insert_rowid() as id")
            row = await cur.fetchone()
            user_id = row["id"]
            api_key = jwt_manager.create_api_key_token(user_id, username, role)
            await db.execute(
                "UPDATE users SET api_key = ? WHERE id = ?", (api_key, user_id)
            )
            await db.commit()
        return {"id": user_id, "username": username, "email": email, "role": role}

    async def update_role(self, user_id: int, role: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE users SET role = ?, updated_at = datetime('now') WHERE id = ?",
                (role, user_id),
            )
            await db.commit()

    async def update_user(
        self,
        user_id: int,
        email: Optional[str] = None,
        role: Optional[str] = None,
        external_user_id: Optional[str] = None,
        mcp_api_key: Optional[str] = None,
        is_active: Optional[int] = None,
    ) -> None:
        """Update any combination of user fields."""
        fields: dict = {}
        if email is not None:
            fields["email"] = email
        if role is not None:
            fields["role"] = role
        if external_user_id is not None:
            fields["external_user_id"] = external_user_id
        if mcp_api_key is not None:
            fields["mcp_api_key"] = mcp_api_key
        if is_active is not None:
            fields["is_active"] = is_active
        if not fields:
            return
        set_clause = ", ".join(f"{col} = ?" for col in fields)
        values = list(fields.values()) + [user_id]
        async with get_connection() as db:
            await db.execute(
                f"UPDATE users SET {set_clause}, updated_at = datetime('now') WHERE id = ?",
                values,
            )
            await db.commit()

    async def deactivate_user(self, user_id: int) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE users SET is_active = 0, updated_at = datetime('now') WHERE id = ?",
                (user_id,),
            )
            await db.commit()

    async def delete_user(self, user_id: int) -> None:
        """Hard-delete user and their FK-dependent records."""
        async with get_connection() as db:
            await db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            await db.execute("DELETE FROM memory WHERE user_id = ?", (user_id,))
            await db.execute("DELETE FROM documents WHERE user_id = ?", (user_id,))
            await db.execute(
                "UPDATE approval_requests SET resolver_id = NULL WHERE resolver_id = ?", (user_id,)
            )
            await db.execute(
                "UPDATE agent_definitions SET created_by = NULL WHERE created_by = ?", (user_id,)
            )
            await db.execute(
                "UPDATE workflows SET created_by = NULL WHERE created_by = ?", (user_id,)
            )
            await db.execute("DELETE FROM users WHERE id = ?", (user_id,))
            await db.commit()

    async def change_password(self, user_id: int, new_password: str) -> None:
        hashed = self.hash_password(new_password)
        async with get_connection() as db:
            await db.execute(
                "UPDATE users SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
                (hashed, user_id),
            )
            await db.commit()

    # ------------------------------------------------------------------
    # MCP credentials (per-user x-user-id / x-api-key)
    # ------------------------------------------------------------------

    async def get_mcp_credentials(self, user_id: int) -> dict:
        """Return the credentials this user should present to an MCP server.

        Resolution order:
          1. mcp_api_key  — explicitly set per-user MCP credential (admin → Settings)
          2. api_key      — platform JWT API key (auto-generated at user creation)
          3. empty string — caller gets no credential; static server config is used

        The x-user-id header uses external_user_id when set (for SSO/LDAP scenarios),
        otherwise the platform username.
        """
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT username, mcp_api_key, external_user_id, api_key FROM users WHERE id = ?",
                (user_id,),
            )
            row = await cur.fetchone()
        if not row:
            return {"user_id": "", "mcp_api_key": ""}
        effective_uid = row["external_user_id"] or row["username"]
        # Prefer dedicated MCP key; fall back to platform API key so users don't
        # need manual configuration when the MCP server is the same platform.
        effective_key = row["mcp_api_key"] or row["api_key"] or ""
        return {
            "user_id": effective_uid,
            "mcp_api_key": effective_key,
            "username": row["username"],
            "external_user_id": row["external_user_id"] or "",
        }

    async def set_mcp_api_key(self, user_id: int, mcp_api_key: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE users SET mcp_api_key = ?, updated_at = datetime('now') WHERE id = ?",
                (mcp_api_key, user_id),
            )
            await db.commit()

    # ------------------------------------------------------------------
    # API key verification
    # ------------------------------------------------------------------

    async def verify_api_key(self, api_key: str) -> Optional[dict]:
        payload = jwt_manager.verify_api_key(api_key)
        if not payload:
            return None
        username = payload.get("username")
        return await self.get_user_by_username(username) if username else None


auth_manager = AuthManager()
