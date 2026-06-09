"""Workflow monitoring, metrics collection, and analytics."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from loguru import logger

from database.init_db import get_connection


class WorkflowMonitor:

    async def record_metric(
        self,
        workflow_id: str,
        metric_name: str,
        metric_value: float,
        run_id: str = "",
        dimensions: dict | None = None,
    ) -> None:
        metric_id = str(uuid.uuid4())
        try:
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO workflow_metrics
                       (metric_id, workflow_id, run_id, metric_name, metric_value, dimensions)
                       VALUES (?,?,?,?,?,?)""",
                    (metric_id, workflow_id, run_id, metric_name, metric_value,
                     json.dumps(dimensions or {})),
                )
                await db.commit()
        except Exception as e:
            logger.debug(f"Metric record error (non-critical): {e}")

    async def record_run_completion(
        self,
        workflow_id: str,
        run_id: str,
        status: str,
        duration_ms: int,
        node_count: int,
        error: str = "",
    ) -> None:
        """Record a completed workflow run and update aggregate metrics."""
        try:
            async with get_connection() as db:
                await db.execute(
                    """UPDATE workflow_runs
                       SET status=?, duration_ms=?, node_count=?, error=?, completed_at=datetime('now')
                       WHERE run_id=?""",
                    (status, duration_ms, node_count, error, run_id),
                )
                await db.commit()

            await self.record_metric(workflow_id, "run_duration_ms", duration_ms, run_id)
            await self.record_metric(workflow_id, "run_success", 1.0 if status == "success" else 0.0, run_id)
            await self.record_metric(workflow_id, "node_count", float(node_count), run_id)
        except Exception as e:
            logger.debug(f"Run completion recording error: {e}")

    async def get_workflow_stats(self, workflow_id: str, days: int = 30) -> dict:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        async with get_connection() as db:
            # Run counts
            cur = await db.execute(
                """SELECT COUNT(*) as total,
                          SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success,
                          SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) as failed,
                          AVG(duration_ms) as avg_duration_ms
                   FROM workflow_runs
                   WHERE workflow_id=? AND started_at >= ?""",
                (workflow_id, since),
            )
            row = await cur.fetchone()
            counts = dict(row) if row else {}

            # Node latency
            cur = await db.execute(
                """SELECT node_type, AVG(latency_ms) as avg_ms, COUNT(*) as calls
                   FROM workflow_node_logs
                   WHERE run_id IN (SELECT run_id FROM workflow_runs WHERE workflow_id=? AND started_at>=?)
                   GROUP BY node_type ORDER BY avg_ms DESC""",
                (workflow_id, since),
            )
            node_stats = [dict(r) for r in await cur.fetchall()]

            # Recent runs
            cur = await db.execute(
                """SELECT run_id, status, started_at, completed_at, duration_ms, error
                   FROM workflow_runs WHERE workflow_id=?
                   ORDER BY started_at DESC LIMIT 20""",
                (workflow_id,),
            )
            recent_runs = [dict(r) for r in await cur.fetchall()]

        total = counts.get("total") or 0
        success = counts.get("success") or 0
        return {
            "workflow_id": workflow_id,
            "period_days": days,
            "total_runs": total,
            "success_count": success,
            "failed_count": counts.get("failed") or 0,
            "success_rate": round(success / total * 100, 1) if total > 0 else 0,
            "avg_duration_ms": round(counts.get("avg_duration_ms") or 0, 1),
            "node_stats": node_stats,
            "recent_runs": recent_runs,
        }

    async def get_platform_summary(self, days: int = 7) -> dict:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT COUNT(*) as total,
                          SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success,
                          SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) as failed,
                          AVG(duration_ms) as avg_ms,
                          COUNT(DISTINCT workflow_id) as active_workflows
                   FROM workflow_runs WHERE started_at >= ?""",
                (since,),
            )
            row = await cur.fetchone()
            stats = dict(row) if row else {}

            # Top workflows by run count
            cur = await db.execute(
                """SELECT w.name, wr.workflow_id, COUNT(*) as runs,
                          AVG(wr.duration_ms) as avg_ms
                   FROM workflow_runs wr
                   JOIN workflows w ON w.workflow_id = wr.workflow_id
                   WHERE wr.started_at >= ?
                   GROUP BY wr.workflow_id ORDER BY runs DESC LIMIT 10""",
                (since,),
            )
            top_workflows = [dict(r) for r in await cur.fetchall()]

            # Daily trend
            cur = await db.execute(
                """SELECT date(started_at) as day,
                          COUNT(*) as runs,
                          SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success
                   FROM workflow_runs WHERE started_at >= ?
                   GROUP BY day ORDER BY day""",
                (since,),
            )
            daily_trend = [dict(r) for r in await cur.fetchall()]

        total = stats.get("total") or 0
        success = stats.get("success") or 0
        return {
            "period_days": days,
            "total_runs": total,
            "success_count": success,
            "failed_count": stats.get("failed") or 0,
            "success_rate": round(success / total * 100, 1) if total > 0 else 0,
            "avg_duration_ms": round(stats.get("avg_ms") or 0, 1),
            "active_workflows": stats.get("active_workflows") or 0,
            "top_workflows": top_workflows,
            "daily_trend": daily_trend,
        }

    async def get_run_details(self, run_id: str) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM workflow_runs WHERE run_id=?",
                (run_id,),
            )
            run = await cur.fetchone()
            if not run:
                return {}

            cur = await db.execute(
                """SELECT log_id, node_id, node_type, node_label, status,
                          output_data, error_msg, latency_ms, started_at, completed_at
                   FROM workflow_node_logs WHERE run_id=? ORDER BY started_at""",
                (run_id,),
            )
            node_logs = [dict(r) for r in await cur.fetchall()]

        result = dict(run)
        result["node_logs"] = node_logs
        try:
            result["input_data"] = json.loads(result.get("input_data", "{}"))
            result["output_data"] = json.loads(result.get("output_data", "{}"))
        except Exception:
            pass
        return result

    async def list_runs(self, workflow_id: str, limit: int = 50, status: str = "") -> list[dict]:
        async with get_connection() as db:
            if status:
                cur = await db.execute(
                    """SELECT run_id, status, started_at, completed_at, duration_ms, node_count, error
                       FROM workflow_runs WHERE workflow_id=? AND status=?
                       ORDER BY started_at DESC LIMIT ?""",
                    (workflow_id, status, limit),
                )
            else:
                cur = await db.execute(
                    """SELECT run_id, status, started_at, completed_at, duration_ms, node_count, error
                       FROM workflow_runs WHERE workflow_id=?
                       ORDER BY started_at DESC LIMIT ?""",
                    (workflow_id, limit),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_node_logs(self, run_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT log_id, node_id, node_type, node_label, status,
                          input_snapshot, output_data, error_msg, latency_ms, started_at, completed_at
                   FROM workflow_node_logs WHERE run_id=? ORDER BY started_at""",
                (run_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]


workflow_monitor = WorkflowMonitor()
