"""L1 Working Memory: TTL-based in-process cache with per-session isolation.

No external dependencies — pure Python dict + timestamps.
"""

from __future__ import annotations

import time
import threading
from typing import Any, Optional


class WorkingMemory:
    """Session-scoped key/value store with automatic TTL expiry."""

    def __init__(self, default_ttl: int = 3600, max_keys: int = 5000):
        self._store: dict[str, dict] = {}   # full_key -> {value, expires_at}
        self._lock = threading.RLock()
        self._default_ttl = default_ttl
        self._max_keys = max_keys

    # ------------------------------------------------------------------ #
    # Read / Write                                                          #
    # ------------------------------------------------------------------ #

    def set(self, session_id: str, key: str, value: Any, ttl: Optional[int] = None) -> None:
        expires_at = time.time() + (ttl if ttl is not None else self._default_ttl)
        full_key = f"{session_id}:{key}"
        with self._lock:
            if len(self._store) >= self._max_keys and full_key not in self._store:
                self._prune_expired()
            self._store[full_key] = {"value": value, "expires_at": expires_at}

    def get(self, session_id: str, key: str, default: Any = None) -> Any:
        full_key = f"{session_id}:{key}"
        with self._lock:
            entry = self._store.get(full_key)
            if entry is None:
                return default
            if time.time() > entry["expires_at"]:
                del self._store[full_key]
                return default
            return entry["value"]

    def delete(self, session_id: str, key: str) -> None:
        with self._lock:
            self._store.pop(f"{session_id}:{key}", None)

    # ------------------------------------------------------------------ #
    # Session-level operations                                             #
    # ------------------------------------------------------------------ #

    def get_all(self, session_id: str) -> dict[str, Any]:
        prefix = f"{session_id}:"
        now = time.time()
        with self._lock:
            expired = [k for k, v in self._store.items()
                       if k.startswith(prefix) and now > v["expires_at"]]
            for k in expired:
                del self._store[k]
            return {
                k[len(prefix):]: v["value"]
                for k, v in self._store.items()
                if k.startswith(prefix)
            }

    def clear_session(self, session_id: str) -> int:
        prefix = f"{session_id}:"
        with self._lock:
            keys = [k for k in self._store if k.startswith(prefix)]
            for k in keys:
                del self._store[k]
            return len(keys)

    def set_many(self, session_id: str, data: dict[str, Any], ttl: Optional[int] = None) -> None:
        for key, value in data.items():
            self.set(session_id, key, value, ttl)

    # ------------------------------------------------------------------ #
    # Maintenance                                                          #
    # ------------------------------------------------------------------ #

    def _prune_expired(self) -> int:
        now = time.time()
        expired = [k for k, v in self._store.items() if now > v["expires_at"]]
        for k in expired:
            del self._store[k]
        return len(expired)

    def prune(self) -> int:
        with self._lock:
            return self._prune_expired()

    # ------------------------------------------------------------------ #
    # Stats / introspection                                                #
    # ------------------------------------------------------------------ #

    def stats(self) -> dict:
        now = time.time()
        with self._lock:
            active = {k: v for k, v in self._store.items() if now <= v["expires_at"]}
            sessions = set(k.split(":", 1)[0] for k in active)
            return {
                "total_active_keys": len(active),
                "active_sessions": len(sessions),
                "total_stored_keys": len(self._store),
                "session_ids": sorted(sessions),
            }

    def list_sessions(self) -> list[str]:
        now = time.time()
        with self._lock:
            keys = [k for k, v in self._store.items() if now <= v["expires_at"]]
            return sorted(set(k.split(":", 1)[0] for k in keys))

    def session_keys(self, session_id: str) -> list[str]:
        prefix = f"{session_id}:"
        now = time.time()
        with self._lock:
            return [
                k[len(prefix):]
                for k, v in self._store.items()
                if k.startswith(prefix) and now <= v["expires_at"]
            ]


working_memory = WorkingMemory()
