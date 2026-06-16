"""
Password Policy Enforcement
============================
Validates strength, checks history, enforces expiry.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from database.init_db import get_connection


@dataclass
class PasswordPolicy:
    min_length: int = 12
    require_uppercase: bool = True
    require_lowercase: bool = True
    require_digit: bool = True
    require_special: bool = True
    max_history: int = 5          # cannot reuse last N passwords
    max_age_days: int = 90        # 0 = never expires
    special_chars: str = r"""!@#$%^&*()_+-=[]{}|;':",.<>?/`~\\"""


_POLICY = PasswordPolicy()


def get_policy() -> PasswordPolicy:
    return _POLICY


def validate_password(password: str) -> tuple[bool, list[str]]:
    """Returns (is_valid, list_of_errors)."""
    errors: list[str] = []
    p = _POLICY

    if len(password) < p.min_length:
        errors.append(f"At least {p.min_length} characters required")
    if p.require_uppercase and not re.search(r"[A-Z]", password):
        errors.append("At least one uppercase letter required")
    if p.require_lowercase and not re.search(r"[a-z]", password):
        errors.append("At least one lowercase letter required")
    if p.require_digit and not re.search(r"\d", password):
        errors.append("At least one digit required")
    if p.require_special and not re.search(r"[!@#$%^&*()\-_=+\[\]{}|;:',.<>?/`~\\\"]+", password):
        errors.append("At least one special character required")

    return len(errors) == 0, errors


async def check_password_history(user_id: int, new_hash: str) -> bool:
    """Returns True if the password is NOT in recent history (safe to use)."""
    import bcrypt
    async with get_connection() as db:
        cur = await db.execute(
            """SELECT password_hash FROM password_history
               WHERE user_id = ?
               ORDER BY created_at DESC LIMIT ?""",
            (user_id, _POLICY.max_history),
        )
        rows = await cur.fetchall()

    # We need the plain password to check against hashes — this is called BEFORE hashing
    # so new_hash is actually the plain password here (named for clarity in caller context).
    # Callers must pass the PLAIN password.
    plain = new_hash
    for row in rows:
        try:
            if bcrypt.checkpw(plain.encode(), row["password_hash"].encode()):
                return False   # found in history
        except Exception:
            pass
    return True


async def record_password(user_id: int, password_hash: str) -> None:
    """Store a hashed password in history, keeping only last max_history entries."""
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO password_history (user_id, password_hash) VALUES (?, ?)",
            (user_id, password_hash),
        )
        # Trim to max_history
        await db.execute(
            """DELETE FROM password_history
               WHERE user_id = ? AND id NOT IN (
                   SELECT id FROM password_history
                   WHERE user_id = ?
                   ORDER BY created_at DESC LIMIT ?
               )""",
            (user_id, user_id, _POLICY.max_history),
        )
        await db.commit()
