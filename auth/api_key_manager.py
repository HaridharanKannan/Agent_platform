"""
API Key Management
==================
Create, rotate, revoke, and validate scoped API keys.
Keys are stored as bcrypt hashes; the plaintext is shown only once at creation.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta
from typing import Optional

import bcrypt
from loguru import logger

from database.init_db import get_connection

# Supported scopes (subset of ALL_PERMISSIONS from rbac.py)
VALID_SCOPES = [
    "read",           # Read-only access
    "agent:execute",  # Run agents
    "workflow:run",   # Execute workflows
    "tool:execute",   # Call tools
    "admin",          # Full admin access (super_admin only)
]


def _generate_key() -> tuple[str, str, str]:
    """Returns (plain_key, prefix, hash)."""
    plain = "apk_" + secrets.token_urlsafe(32)
    prefix = plain[:12]
    hashed = bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()
    return plain, prefix, hashed


class APIKeyManager:

    async def create_key(
        self,
        user_id: int,
        name: str,
        scopes: list[str] | None = None,
        expires_days: int | None = None,
        rate_limit: int = 1000,
        created_by: int = 0,
    ) -> dict:
        """Create a new API key. Returns dict with 'plain_key' (show once) and metadata."""
        plain, prefix, hashed = _generate_key()
        key_id = str(uuid.uuid4())
        scopes = scopes or ["read"]
        expires_at = None
        if expires_days:
            expires_at = (datetime.utcnow() + timedelta(days=expires_days)).isoformat()

        import json
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO api_keys
                       (key_id, user_id, name, key_hash, key_prefix, scopes, expires_at, rate_limit)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (key_id, user_id, name, hashed, prefix, json.dumps(scopes), expires_at, rate_limit),
            )
            await db.commit()

        logger.info(f"API key created: {name} (prefix={prefix}) for user_id={user_id}")
        return {
            "key_id": key_id,
            "plain_key": plain,   # SHOW ONCE
            "prefix": prefix,
            "name": name,
            "scopes": scopes,
            "expires_at": expires_at,
            "rate_limit": rate_limit,
        }

    async def list_keys(self, user_id: int) -> list[dict]:
        import json
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT key_id, name, key_prefix, scopes, is_active,
                          last_used, usage_count, expires_at, rate_limit, created_at, revoked_at
                   FROM api_keys WHERE user_id = ?
                   ORDER BY created_at DESC""",
                (user_id,),
            )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["scopes"] = json.loads(d.get("scopes", "[]"))
            except Exception:
                d["scopes"] = []
            result.append(d)
        return result

    async def list_all_keys(self) -> list[dict]:
        import json
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT ak.key_id, ak.name, ak.key_prefix, ak.scopes, ak.is_active,
                          ak.last_used, ak.usage_count, ak.expires_at, ak.rate_limit,
                          ak.created_at, ak.revoked_at, u.username, u.email
                   FROM api_keys ak
                   JOIN users u ON u.id = ak.user_id
                   ORDER BY ak.created_at DESC"""
            )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["scopes"] = json.loads(d.get("scopes", "[]"))
            except Exception:
                d["scopes"] = []
            result.append(d)
        return result

    async def revoke_key(self, key_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                """UPDATE api_keys
                   SET is_active = 0, revoked_at = datetime('now')
                   WHERE key_id = ?""",
                (key_id,),
            )
            await db.commit()
        logger.info(f"API key revoked: {key_id}")

    async def rotate_key(self, key_id: str) -> dict:
        """Revoke the old key and create a new one with same metadata."""
        import json
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM api_keys WHERE key_id = ?", (key_id,)
            )
            row = await cur.fetchone()
        if not row:
            raise ValueError(f"Key {key_id} not found")
        old = dict(row)
        await self.revoke_key(key_id)
        try:
            scopes = json.loads(old.get("scopes", "[]"))
        except Exception:
            scopes = ["read"]
        return await self.create_key(
            user_id=old["user_id"],
            name=old["name"] + " (rotated)",
            scopes=scopes,
            rate_limit=old["rate_limit"],
        )

    async def validate_key(self, plain_key: str) -> Optional[dict]:
        """Validate a plaintext API key. Returns user + scope info or None."""
        import json
        if not plain_key.startswith("apk_"):
            return None
        prefix = plain_key[:12]
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT ak.*, u.username, u.role, u.is_active as user_active
                   FROM api_keys ak
                   JOIN users u ON u.id = ak.user_id
                   WHERE ak.key_prefix = ? AND ak.is_active = 1""",
                (prefix,),
            )
            rows = await cur.fetchall()

        for row in rows:
            try:
                if bcrypt.checkpw(plain_key.encode(), row["key_hash"].encode()):
                    # Check expiry
                    if row["expires_at"] and row["expires_at"] < datetime.utcnow().isoformat():
                        return None
                    if not row["user_active"]:
                        return None
                    # Update usage stats
                    async with get_connection() as db:
                        await db.execute(
                            """UPDATE api_keys
                               SET last_used = datetime('now'), usage_count = usage_count + 1
                               WHERE key_id = ?""",
                            (row["key_id"],),
                        )
                        await db.commit()
                    return {
                        "key_id": row["key_id"],
                        "user_id": row["user_id"],
                        "username": row["username"],
                        "role": row["role"],
                        "scopes": json.loads(row.get("scopes", "[]")),
                        "rate_limit": row["rate_limit"],
                    }
            except Exception:
                continue
        return None

    async def get_key(self, key_id: str) -> Optional[dict]:
        import json
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM api_keys WHERE key_id = ?", (key_id,)
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["scopes"] = json.loads(d.get("scopes", "[]"))
        except Exception:
            d["scopes"] = []
        return d


api_key_manager = APIKeyManager()
