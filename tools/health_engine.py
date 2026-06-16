"""
Tool Health Engine — tracks latency, success rate, and availability for every tool.

Records each execution result, computes rolling stats, and classifies tools as
healthy / degraded / unhealthy.  Results are pushed back into the ToolRegistry
so the discovery engine can hide unavailable tools.

Thresholds:
  healthy   — success_rate >= 0.90
  degraded  — 0.50 <= success_rate < 0.90
  unhealthy — success_rate < 0.50  OR  3+ consecutive errors
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Deque

from loguru import logger


# ── Per-tool rolling window ───────────────────────────────────────────

_WINDOW = 50          # rolling window size for stats
_FLUSH_INTERVAL = 60  # seconds between DB flushes


@dataclass
class _ToolStats:
    tool_id: str
    latencies: Deque[float] = field(default_factory=lambda: deque(maxlen=_WINDOW))
    outcomes: Deque[bool]   = field(default_factory=lambda: deque(maxlen=_WINDOW))
    total_calls: int = 0
    consecutive_errors: int = 0
    last_error: str = ""
    last_used: str = ""

    @property
    def success_rate(self) -> float:
        if not self.outcomes:
            return 1.0
        return sum(self.outcomes) / len(self.outcomes)

    @property
    def avg_latency_ms(self) -> float:
        if not self.latencies:
            return 0.0
        return sum(self.latencies) / len(self.latencies)

    @property
    def p95_latency_ms(self) -> float:
        if not self.latencies:
            return 0.0
        s = sorted(self.latencies)
        idx = max(0, int(len(s) * 0.95) - 1)
        return s[idx]

    @property
    def health_status(self) -> str:
        from tools.registry import HealthStatus
        if self.total_calls == 0:
            return HealthStatus.UNKNOWN.value
        if self.consecutive_errors >= 3 or self.success_rate < 0.50:
            return HealthStatus.UNHEALTHY.value
        if self.success_rate < 0.90:
            return HealthStatus.DEGRADED.value
        return HealthStatus.HEALTHY.value


# ── ToolHealthEngine ──────────────────────────────────────────────────

class ToolHealthEngine:
    """
    Singleton health tracker.  Agents and the registry call record_execution()
    after every tool invocation.  A background loop flushes stats to DB.
    """

    def __init__(self) -> None:
        self._stats: dict[str, _ToolStats] = {}
        self._dirty: set[str] = set()
        self._flush_task: asyncio.Task | None = None

    def _get_stats(self, tool_id: str) -> _ToolStats:
        if tool_id not in self._stats:
            self._stats[tool_id] = _ToolStats(tool_id=tool_id)
        return self._stats[tool_id]

    async def record_execution(
        self,
        tool_id: str,
        success: bool,
        latency_ms: float,
        error_msg: str = "",
    ) -> None:
        stats = self._get_stats(tool_id)
        stats.total_calls += 1
        stats.latencies.append(latency_ms)
        stats.outcomes.append(success)
        stats.last_used = datetime.now(timezone.utc).isoformat()

        if success:
            stats.consecutive_errors = 0
        else:
            stats.consecutive_errors += 1
            stats.last_error = error_msg or "execution failed"

        self._dirty.add(tool_id)

        # Push health update into registry immediately (fast path)
        try:
            from tools.registry import tool_registry, HealthStatus
            status_str = stats.health_status
            tool_registry.update_health(
                tool_id,
                health_status=HealthStatus(status_str),
                avg_latency_ms=stats.avg_latency_ms,
                success_rate=stats.success_rate,
            )
        except Exception:
            pass

    def get_health(self, tool_id: str) -> dict:
        stats = self._get_stats(tool_id)
        return {
            "tool_id": tool_id,
            "health_status": stats.health_status,
            "total_calls": stats.total_calls,
            "success_rate": round(stats.success_rate, 3),
            "avg_latency_ms": round(stats.avg_latency_ms, 1),
            "p95_latency_ms": round(stats.p95_latency_ms, 1),
            "consecutive_errors": stats.consecutive_errors,
            "last_error": stats.last_error,
            "last_used": stats.last_used,
        }

    def get_all_health(self) -> list[dict]:
        return [self.get_health(tid) for tid in self._stats]

    def reset(self, tool_id: str) -> None:
        """Reset health stats for a tool (e.g. after a fix/restart)."""
        if tool_id in self._stats:
            del self._stats[tool_id]
            self._dirty.discard(tool_id)

    async def start_flush_loop(self) -> None:
        """Start the background DB flush task."""
        if self._flush_task and not self._flush_task.done():
            return
        self._flush_task = asyncio.create_task(self._flush_loop())
        logger.info("Tool health engine flush loop started.")

    async def _flush_loop(self) -> None:
        while True:
            await asyncio.sleep(_FLUSH_INTERVAL)
            await self._flush_to_db()

    async def _flush_to_db(self) -> None:
        if not self._dirty:
            return
        dirty = list(self._dirty)
        self._dirty.clear()
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                for tool_id in dirty:
                    stats = self._stats.get(tool_id)
                    if not stats:
                        continue
                    await db.execute(
                        """INSERT INTO tool_health_metrics
                           (tool_id, health_status, total_calls, success_count,
                            error_count, avg_latency_ms, last_latency_ms,
                            p95_latency_ms, success_rate, last_error, last_used, updated_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,datetime('now'))
                           ON CONFLICT(tool_id) DO UPDATE SET
                             health_status=excluded.health_status,
                             total_calls=excluded.total_calls,
                             success_count=excluded.success_count,
                             error_count=excluded.error_count,
                             avg_latency_ms=excluded.avg_latency_ms,
                             last_latency_ms=excluded.last_latency_ms,
                             p95_latency_ms=excluded.p95_latency_ms,
                             success_rate=excluded.success_rate,
                             last_error=excluded.last_error,
                             last_used=excluded.last_used,
                             updated_at=datetime('now')""",
                        (
                            tool_id, stats.health_status,
                            stats.total_calls,
                            sum(stats.outcomes),
                            stats.total_calls - sum(stats.outcomes),
                            round(stats.avg_latency_ms, 2),
                            round(stats.latencies[-1], 2) if stats.latencies else 0.0,
                            round(stats.p95_latency_ms, 2),
                            round(stats.success_rate, 4),
                            stats.last_error[:500],
                            stats.last_used,
                        ),
                    )
                await db.commit()
            logger.debug(f"Tool health flushed: {len(dirty)} tools")
        except Exception as e:
            logger.warning(f"Tool health DB flush failed: {e}")

    async def load_from_db(self) -> None:
        """Restore health state from DB on startup."""
        try:
            from database.init_db import get_connection
            from tools.registry import tool_registry, HealthStatus
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT tool_id, health_status, total_calls, success_count, "
                    "error_count, avg_latency_ms, p95_latency_ms, success_rate, "
                    "last_error, last_used FROM tool_health_metrics"
                )
                rows = await cur.fetchall()
            for row in rows:
                stats = self._get_stats(row["tool_id"])
                stats.total_calls = row["total_calls"]
                stats.last_error = row["last_error"] or ""
                stats.last_used = row["last_used"] or ""
                # Push into registry
                try:
                    tool_registry.update_health(
                        row["tool_id"],
                        health_status=HealthStatus(row["health_status"]),
                        avg_latency_ms=row["avg_latency_ms"],
                        success_rate=row["success_rate"],
                    )
                except Exception:
                    pass
            logger.info(f"Tool health loaded from DB: {len(rows)} records")
        except Exception as e:
            logger.warning(f"Tool health DB load failed: {e}")


tool_health_engine = ToolHealthEngine()
