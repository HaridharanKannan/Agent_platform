"""
Threshold-based alerting for infrastructure metrics.

Rules are stored in alert_rules table and checked after each
hardware snapshot.  Alerts have a per-rule cooldown to avoid
flood-writing duplicate records.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timezone

from loguru import logger


_DEFAULT_RULES = [
    {"name": "GPU VRAM Critical",    "metric_type": "gpu",     "metric_name": "vram_percent",        "threshold": 90.0, "operator": "gte", "severity": "critical"},
    {"name": "GPU VRAM Warning",     "metric_type": "gpu",     "metric_name": "vram_percent",        "threshold": 80.0, "operator": "gte", "severity": "warning"},
    {"name": "GPU Temp Critical",    "metric_type": "gpu",     "metric_name": "temperature_celsius", "threshold": 85.0, "operator": "gte", "severity": "critical"},
    {"name": "GPU Temp Warning",     "metric_type": "gpu",     "metric_name": "temperature_celsius", "threshold": 75.0, "operator": "gte", "severity": "warning"},
    {"name": "CPU Usage Critical",   "metric_type": "cpu",     "metric_name": "usage_percent",       "threshold": 95.0, "operator": "gte", "severity": "critical"},
    {"name": "CPU Usage Warning",    "metric_type": "cpu",     "metric_name": "usage_percent",       "threshold": 80.0, "operator": "gte", "severity": "warning"},
    {"name": "RAM Usage Critical",   "metric_type": "ram",     "metric_name": "percent",             "threshold": 90.0, "operator": "gte", "severity": "critical"},
    {"name": "RAM Usage Warning",    "metric_type": "ram",     "metric_name": "percent",             "threshold": 80.0, "operator": "gte", "severity": "warning"},
    {"name": "Disk Usage Critical",  "metric_type": "disk",    "metric_name": "max_partition_pct",   "threshold": 90.0, "operator": "gte", "severity": "critical"},
    {"name": "Disk Usage Warning",   "metric_type": "disk",    "metric_name": "max_partition_pct",   "threshold": 80.0, "operator": "gte", "severity": "warning"},
]


class AlertManager:
    def __init__(self) -> None:
        self._seeded = False
        self._cooldowns: dict[str, float] = {}   # rule_id → last-fired monotonic time
        self._cooldown_secs = 300                 # 5-minute gap between same-rule alerts
        self._active: list[dict] = []             # in-memory recent fired alerts

    # ── Lifecycle ────────────────────────────────────────────────────────

    async def seed_default_rules(self) -> None:
        if self._seeded:
            return
        self._seeded = True
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute("SELECT COUNT(*) FROM alert_rules")
                if (await cur.fetchone())[0] == 0:
                    for rule in _DEFAULT_RULES:
                        rid = str(uuid.uuid4())
                        await db.execute(
                            """INSERT INTO alert_rules
                               (rule_id, name, metric_type, metric_name,
                                threshold, operator, severity)
                               VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            (rid, rule["name"], rule["metric_type"],
                             rule["metric_name"], rule["threshold"],
                             rule["operator"], rule["severity"]),
                        )
                    await db.commit()
        except Exception as exc:
            logger.warning(f"AlertManager seed: {exc}")

    # ── Evaluation ───────────────────────────────────────────────────────

    async def check(self, snapshot: dict) -> list[dict]:
        """Evaluate snapshot against all active rules; return newly-fired alerts."""
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute("SELECT * FROM alert_rules WHERE is_active=1")
                rules = [dict(r) for r in await cur.fetchall()]
        except Exception as exc:
            logger.debug(f"AlertManager load rules: {exc}")
            return []

        now = time.monotonic()
        fired: list[dict] = []

        for rule in rules:
            value = self._extract(snapshot, rule["metric_type"], rule["metric_name"])
            if value is None:
                continue
            if not self._evaluate(value, rule["threshold"], rule["operator"]):
                continue
            rid = rule["rule_id"]
            if now - self._cooldowns.get(rid, 0) < self._cooldown_secs:
                continue
            self._cooldowns[rid] = now
            alert: dict = {
                "alert_id": str(uuid.uuid4()),
                "rule_id": rid,
                "rule_name": rule["name"],
                "metric_value": value,
                "threshold": rule["threshold"],
                "severity": rule["severity"],
                "message": (
                    f"{rule['name']}: {rule['metric_name']} = "
                    f"{value:.1f} (threshold {rule['threshold']})"
                ),
            }
            fired.append(alert)
            self._active = ([alert] + self._active)[:50]
            asyncio.ensure_future(self._record(alert))

        return fired

    def get_recent_active(self) -> list[dict]:
        return list(self._active)

    def _extract(self, snapshot: dict, mtype: str, mname: str) -> float | None:
        if mtype == "cpu":
            return snapshot.get("cpu", {}).get(mname)
        if mtype == "ram":
            return snapshot.get("ram", {}).get(mname)
        if mtype == "network":
            return snapshot.get("network", {}).get(mname)
        if mtype == "disk":
            if mname == "max_partition_pct":
                parts = snapshot.get("disk", {}).get("partitions", [])
                return max((p.get("percent", 0) for p in parts), default=None)
            return snapshot.get("disk", {}).get(mname)
        if mtype == "gpu":
            gpus = snapshot.get("gpu", [])
            if not gpus:
                return None
            return max(g.get(mname, 0) for g in gpus)
        return None

    @staticmethod
    def _evaluate(value: float, threshold: float, op: str) -> bool:
        return {
            "gt":  value >  threshold,
            "gte": value >= threshold,
            "lt":  value <  threshold,
            "lte": value <= threshold,
            "eq":  abs(value - threshold) < 1e-9,
        }.get(op, False)

    async def _record(self, alert: dict) -> None:
        try:
            from database.init_db import get_connection
            ts = datetime.now(timezone.utc).isoformat()
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO alert_history
                       (alert_id, rule_id, rule_name, metric_value,
                        threshold, severity, message)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (alert["alert_id"], alert["rule_id"], alert["rule_name"],
                     alert["metric_value"], alert["threshold"],
                     alert["severity"], alert["message"]),
                )
                await db.commit()
        except Exception as exc:
            logger.debug(f"AlertManager record: {exc}")

    # ── CRUD ─────────────────────────────────────────────────────────────

    async def get_rules(self) -> list:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT * FROM alert_rules ORDER BY severity DESC, name"
                )
                return [dict(r) for r in await cur.fetchall()]
        except Exception:
            return []

    async def upsert_rule(self, rule: dict) -> str:
        try:
            from database.init_db import get_connection
            rid = rule.get("rule_id") or str(uuid.uuid4())
            async with get_connection() as db:
                await db.execute(
                    """INSERT OR REPLACE INTO alert_rules
                       (rule_id, name, metric_type, metric_name,
                        threshold, operator, severity, is_active)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (rid, rule["name"], rule["metric_type"],
                     rule["metric_name"], float(rule["threshold"]),
                     rule.get("operator", "gte"), rule.get("severity", "warning"),
                     int(rule.get("is_active", 1))),
                )
                await db.commit()
            return rid
        except Exception as exc:
            logger.warning(f"AlertManager upsert: {exc}")
            return ""

    async def delete_rule(self, rule_id: str) -> None:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                await db.execute("DELETE FROM alert_rules WHERE rule_id=?", (rule_id,))
                await db.commit()
        except Exception as exc:
            logger.warning(f"AlertManager delete: {exc}")

    async def get_history(self, limit: int = 100, hours: int = 24) -> list:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT * FROM alert_history
                       WHERE created_at >= datetime('now', ?)
                       ORDER BY created_at DESC LIMIT ?""",
                    (f"-{hours} hours", limit),
                )
                return [dict(r) for r in await cur.fetchall()]
        except Exception:
            return []

    async def acknowledge(self, alert_id: str) -> None:
        try:
            from database.init_db import get_connection
            ts = datetime.now(timezone.utc).isoformat()
            async with get_connection() as db:
                await db.execute(
                    "UPDATE alert_history SET acknowledged=1, acknowledged_at=? WHERE alert_id=?",
                    (ts, alert_id),
                )
                await db.commit()
        except Exception as exc:
            logger.warning(f"AlertManager ack: {exc}")

    async def get_active_count(self) -> int:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT COUNT(*) FROM alert_history
                       WHERE acknowledged=0
                       AND created_at >= datetime('now', '-1 hour')"""
                )
                return (await cur.fetchone())[0]
        except Exception:
            return 0


alert_manager = AlertManager()
