"""
Brute Force Protection & Rate Limiting
========================================
Tracks failed login attempts per username/IP and enforces lockouts.
"""

from __future__ import annotations

import time
from collections import defaultdict
from datetime import datetime, timedelta

from database.init_db import get_connection

# Configuration
MAX_ATTEMPTS = 5          # Lock after this many failures
LOCKOUT_MINUTES = 15      # How long the account stays locked
WINDOW_MINUTES = 10       # Rolling window for counting attempts

# In-memory store for IP-based rate limiting (resets on restart; acceptable for single-node)
_ip_attempts: dict[str, list[float]] = defaultdict(list)
IP_MAX_ATTEMPTS = 20
IP_WINDOW_SECONDS = 60


async def record_attempt(username: str, ip_address: str, success: bool) -> None:
    """Persist a login attempt. On failure, check if account should be locked."""
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO login_attempts (username, ip_address, success) VALUES (?, ?, ?)",
            (username, ip_address, int(success)),
        )
        await db.commit()

    if not success:
        await _maybe_lock_account(username)


async def _maybe_lock_account(username: str) -> None:
    window_start = (datetime.utcnow() - timedelta(minutes=WINDOW_MINUTES)).isoformat()
    async with get_connection() as db:
        cur = await db.execute(
            """SELECT COUNT(*) as cnt FROM login_attempts
               WHERE username = ? AND success = 0 AND attempted_at >= ?""",
            (username, window_start),
        )
        row = await cur.fetchone()
        if row and row["cnt"] >= MAX_ATTEMPTS:
            locked_until = (datetime.utcnow() + timedelta(minutes=LOCKOUT_MINUTES)).isoformat()
            await db.execute(
                "UPDATE users SET locked_until = ?, failed_attempts = ? WHERE username = ?",
                (locked_until, row["cnt"], username),
            )
            await db.commit()


async def is_account_locked(username: str) -> tuple[bool, str]:
    """Returns (is_locked, reason)."""
    async with get_connection() as db:
        cur = await db.execute(
            "SELECT locked_until FROM users WHERE username = ?", (username,)
        )
        row = await cur.fetchone()
    if not row or not row["locked_until"]:
        return False, ""
    locked_until = row["locked_until"]
    if locked_until > datetime.utcnow().isoformat():
        return True, f"Account locked until {locked_until[:16]} UTC"
    # Auto-unlock
    async with get_connection() as db:
        await db.execute(
            "UPDATE users SET locked_until = NULL, failed_attempts = 0 WHERE username = ?",
            (username,),
        )
        await db.commit()
    return False, ""


async def clear_attempts(username: str) -> None:
    async with get_connection() as db:
        await db.execute(
            "UPDATE users SET locked_until = NULL, failed_attempts = 0 WHERE username = ?",
            (username,),
        )
        await db.commit()


def check_ip_rate_limit(ip_address: str) -> bool:
    """Returns True if the IP is within limits (allowed), False if rate-limited."""
    now = time.time()
    window = now - IP_WINDOW_SECONDS
    attempts = _ip_attempts[ip_address]
    # Purge old entries
    _ip_attempts[ip_address] = [t for t in attempts if t > window]
    if len(_ip_attempts[ip_address]) >= IP_MAX_ATTEMPTS:
        return False
    _ip_attempts[ip_address].append(now)
    return True


async def get_recent_attempts(username: str, limit: int = 20) -> list[dict]:
    async with get_connection() as db:
        cur = await db.execute(
            """SELECT username, ip_address, success, attempted_at
               FROM login_attempts WHERE username = ?
               ORDER BY attempted_at DESC LIMIT ?""",
            (username, limit),
        )
        return [dict(r) for r in await cur.fetchall()]
