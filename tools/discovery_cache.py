"""
Discovery Cache — in-memory TTL cache for tool discovery results.

Cache key:  hash(user_id, role, project_id, agent_id, environment)
TTL:        configurable per call (default 10 minutes)
Invalidation: explicit (on role/project/permission changes)
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Optional

from loguru import logger


_DEFAULT_TTL = 600   # 10 minutes


class DiscoveryCache:

    def __init__(self) -> None:
        # key → (tool_names: list[str], expire_ts: float)
        self._store: dict[str, tuple[list[str], float]] = {}

    @staticmethod
    def make_key(
        user_id: int,
        role: str,
        project_id: str = "",
        agent_id: str = "",
        environment: str = "all",
        department: str = "",
    ) -> str:
        # Include department so users with the same role but different departments
        # (e.g. two 'developer' accounts in CAE vs Finance) get separate cache entries.
        raw = f"{user_id}|{role}|{project_id}|{agent_id}|{environment}|{department}"
        return hashlib.md5(raw.encode()).hexdigest()

    def get(self, key: str) -> Optional[list[str]]:
        entry = self._store.get(key)
        if not entry:
            return None
        tool_names, expire_ts = entry
        if time.time() > expire_ts:
            del self._store[key]
            return None
        return tool_names

    def set(
        self,
        key: str,
        tool_names: list[str],
        ttl: int = _DEFAULT_TTL,
    ) -> None:
        self._store[key] = (tool_names, time.time() + ttl)

    def invalidate(self, key: Optional[str] = None) -> None:
        """Invalidate a specific key or the entire cache."""
        if key:
            self._store.pop(key, None)
        else:
            self._store.clear()
            logger.debug("Discovery cache cleared (full invalidation)")

    def invalidate_user(self, user_id: int) -> None:
        """Remove all cache entries containing the given user_id."""
        prefix = f"{user_id}|"
        to_del = []
        for k in self._store:
            # We can't reverse-hash, so purge all (safe but slightly wasteful)
            to_del.append(k)
        for k in to_del:
            del self._store[k]

    def invalidate_role(self, role: str) -> None:
        """Purge all entries — any role change may affect many users."""
        self.invalidate()

    def stats(self) -> dict:
        now = time.time()
        alive = sum(1 for _, (_, exp) in self._store.items() if exp > now)
        return {"total": len(self._store), "alive": alive, "expired": len(self._store) - alive}


discovery_cache = DiscoveryCache()
