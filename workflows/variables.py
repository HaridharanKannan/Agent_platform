"""Workflow variables and secrets management with lightweight encryption."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import uuid
from typing import Optional

from loguru import logger

from database.init_db import get_connection


def _derive_key(seed: str = "") -> bytes:
    """Derive a deterministic encryption key from a seed + machine identifier."""
    machine_id = str(os.getenv("COMPUTERNAME", os.getenv("HOSTNAME", "local-machine")))
    raw = f"{seed}:{machine_id}:workflow-secrets-v1"
    return hashlib.sha256(raw.encode()).digest()[:16]


def _xor_encrypt(plaintext: str, key: bytes) -> str:
    plain_bytes = plaintext.encode("utf-8")
    repeated_key = (key * (len(plain_bytes) // len(key) + 1))[: len(plain_bytes)]
    encrypted = bytes(a ^ b for a, b in zip(plain_bytes, repeated_key))
    return base64.b64encode(encrypted).decode("ascii")


def _xor_decrypt(ciphertext: str, key: bytes) -> str:
    encrypted = base64.b64decode(ciphertext.encode("ascii"))
    repeated_key = (key * (len(encrypted) // len(key) + 1))[: len(encrypted)]
    decrypted = bytes(a ^ b for a, b in zip(encrypted, repeated_key))
    return decrypted.decode("utf-8")


_CIPHER_KEY = _derive_key()


class WorkflowVariableManager:

    # ── Variables ─────────────────────────────────────────────────────────────

    async def set_variable(
        self,
        name: str,
        value: str,
        var_type: str = "string",
        workflow_id: str = "",
        scope: str = "workflow",
        description: str = "",
    ) -> str:
        var_id = str(uuid.uuid4())
        async with get_connection() as db:
            existing = await (await db.execute(
                "SELECT var_id FROM workflow_variables WHERE name=? AND workflow_id=?",
                (name, workflow_id),
            )).fetchone()
            if existing:
                await db.execute(
                    "UPDATE workflow_variables SET value=?, var_type=?, updated_at=datetime('now') WHERE var_id=?",
                    (value, var_type, existing["var_id"]),
                )
                var_id = existing["var_id"]
            else:
                await db.execute(
                    """INSERT INTO workflow_variables (var_id, workflow_id, name, var_type, value, scope, description)
                       VALUES (?,?,?,?,?,?,?)""",
                    (var_id, workflow_id, name, var_type, value, scope, description),
                )
            await db.commit()
        return var_id

    async def get_variable(self, name: str, workflow_id: str = "") -> Optional[str]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT value FROM workflow_variables WHERE name=? AND workflow_id=?",
                (name, workflow_id),
            )
            row = await cur.fetchone()
            if not row and workflow_id:
                # Fall back to global
                cur = await db.execute(
                    "SELECT value FROM workflow_variables WHERE name=? AND workflow_id=''",
                    (name,),
                )
                row = await cur.fetchone()
        return row["value"] if row else None

    async def list_variables(self, workflow_id: str = "") -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT var_id, workflow_id, name, var_type, value, scope, description, created_at, updated_at "
                "FROM workflow_variables WHERE workflow_id=? ORDER BY name",
                (workflow_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def list_global_variables(self) -> list[dict]:
        return await self.list_variables(workflow_id="")

    async def delete_variable(self, var_id: str) -> None:
        async with get_connection() as db:
            await db.execute("DELETE FROM workflow_variables WHERE var_id=?", (var_id,))
            await db.commit()

    async def load_all_for_execution(self, workflow_id: str) -> dict:
        """Load global + workflow variables as a flat dict for execution state."""
        result: dict = {}
        for var in await self.list_global_variables():
            result[var["name"]] = var["value"]
        for var in await self.list_variables(workflow_id):
            result[var["name"]] = var["value"]
        # Inject secrets (decrypted) too
        for sec in await self.list_secrets(workflow_id):
            try:
                result[f"secret.{sec['name']}"] = self.decrypt_secret(sec["encrypted_value"])
            except Exception:
                pass
        return result

    # ── Secrets ───────────────────────────────────────────────────────────────

    async def set_secret(
        self,
        name: str,
        plaintext_value: str,
        secret_type: str = "api_key",
        workflow_id: str = "",
        description: str = "",
        created_by: int = 0,
    ) -> str:
        secret_id = str(uuid.uuid4())
        encrypted = _xor_encrypt(plaintext_value, _CIPHER_KEY)
        async with get_connection() as db:
            existing = await (await db.execute(
                "SELECT secret_id FROM workflow_secrets WHERE name=? AND workflow_id=?",
                (name, workflow_id),
            )).fetchone()
            if existing:
                await db.execute(
                    "UPDATE workflow_secrets SET encrypted_value=?, updated_at=datetime('now') WHERE secret_id=?",
                    (encrypted, existing["secret_id"]),
                )
                secret_id = existing["secret_id"]
            else:
                await db.execute(
                    """INSERT INTO workflow_secrets (secret_id, workflow_id, name, secret_type, encrypted_value, description, created_by)
                       VALUES (?,?,?,?,?,?,?)""",
                    (secret_id, workflow_id, name, secret_type, encrypted, description, created_by),
                )
            await db.commit()
        return secret_id

    async def get_secret(self, name: str, workflow_id: str = "") -> Optional[str]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT encrypted_value FROM workflow_secrets WHERE name=? AND workflow_id=?",
                (name, workflow_id),
            )
            row = await cur.fetchone()
            if not row and workflow_id:
                cur = await db.execute(
                    "SELECT encrypted_value FROM workflow_secrets WHERE name=? AND workflow_id=''",
                    (name,),
                )
                row = await cur.fetchone()
        if not row:
            return None
        return self.decrypt_secret(row["encrypted_value"])

    def decrypt_secret(self, encrypted_value: str) -> str:
        return _xor_decrypt(encrypted_value, _CIPHER_KEY)

    async def list_secrets(self, workflow_id: str = "") -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT secret_id, workflow_id, name, secret_type, description, created_by, created_at, updated_at, encrypted_value
                   FROM workflow_secrets WHERE workflow_id=? ORDER BY name""",
                (workflow_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def list_secrets_safe(self, workflow_id: str = "") -> list[dict]:
        """Return secrets without exposing the encrypted value."""
        secrets = await self.list_secrets(workflow_id)
        for s in secrets:
            s.pop("encrypted_value", None)
            s["has_value"] = True
        return secrets

    async def delete_secret(self, secret_id: str) -> None:
        async with get_connection() as db:
            await db.execute("DELETE FROM workflow_secrets WHERE secret_id=?", (secret_id,))
            await db.commit()


variable_manager = WorkflowVariableManager()
