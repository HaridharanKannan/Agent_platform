"""Workflow scheduler — asyncio-based cron and interval execution."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from loguru import logger

from database.init_db import get_connection


def _parse_cron_next(cron_expr: str, now: datetime) -> Optional[datetime]:
    """Simplified next-run calculator for common cron patterns."""
    parts = cron_expr.strip().split()
    if len(parts) != 5:
        return None
    minute, hour, dom, month, dow = parts

    # Advance by 1 minute to avoid running immediately
    candidate = now.replace(second=0, microsecond=0) + timedelta(minutes=1)

    for _ in range(60 * 24 * 7):  # Search up to 7 days ahead
        match = True
        if minute != "*" and candidate.minute != int(minute):
            match = False
        if hour != "*" and candidate.hour != int(hour):
            match = False
        if dom != "*" and candidate.day != int(dom):
            match = False
        if month != "*" and candidate.month != int(month):
            match = False
        if dow != "*" and candidate.weekday() != int(dow):
            match = False
        if match:
            return candidate
        candidate += timedelta(minutes=1)
    return None


def _schedule_next_run(schedule_type: str, cron_expr: str) -> Optional[str]:
    now = datetime.now(timezone.utc)
    if schedule_type == "cron" and cron_expr:
        nxt = _parse_cron_next(cron_expr, now)
        return nxt.isoformat() if nxt else None
    if schedule_type == "daily":
        nxt = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        return nxt.isoformat()
    if schedule_type == "weekly":
        nxt = now + timedelta(weeks=1)
        return nxt.replace(hour=9, minute=0, second=0, microsecond=0).isoformat()
    if schedule_type == "monthly":
        nxt = (now.replace(day=1) + timedelta(days=32)).replace(day=1, hour=9, minute=0, second=0, microsecond=0)
        return nxt.isoformat()
    return None


class WorkflowScheduler:

    def __init__(self):
        self._task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.ensure_future(self._scheduler_loop())
        logger.info("Workflow scheduler started")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()

    async def _scheduler_loop(self) -> None:
        while self._running:
            try:
                await self._tick()
            except Exception as e:
                logger.error(f"Scheduler tick error: {e}")
            await asyncio.sleep(60)  # Check every minute

    async def _tick(self) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT schedule_id, workflow_id, name, schedule_type, cron_expr, input_data
                   FROM workflow_schedules
                   WHERE is_active=1 AND (next_run IS NULL OR next_run <= ?)""",
                (now_iso,),
            )
            due = await cur.fetchall()

        for row in due:
            sched = dict(row)
            logger.info(f"Scheduler triggering workflow {sched['workflow_id']} via schedule {sched['schedule_id']}")
            try:
                await self._run_workflow(sched)
            except Exception as e:
                logger.error(f"Scheduled run error for {sched['workflow_id']}: {e}")

    async def _run_workflow(self, sched: dict) -> None:
        from workflows.storage import workflow_storage
        from workflows.executor import workflow_executor

        workflow_id = sched["workflow_id"]
        wf = await workflow_storage.get(workflow_id)
        if not wf:
            logger.warning(f"Scheduler: workflow {workflow_id} not found")
            return

        try:
            input_data = json.loads(sched.get("input_data", "{}"))
        except Exception:
            input_data = {}

        task = input_data.get("task", "Scheduled workflow execution")
        session_ctx = {"session_id": f"sched-{sched['schedule_id']}", "user_id": 0, "workspace": "default", "role": "admin"}

        run_id = str(uuid.uuid4())
        try:
            final_state: dict = {}
            async for event in workflow_executor.stream_execute(wf, task, session_ctx, run_id=run_id):
                if event.get("type") == "complete":
                    final_state = event
            status = final_state.get("status", "success")
        except Exception as e:
            status = "failed"
            logger.error(f"Scheduled workflow run error: {e}")

        now = datetime.now(timezone.utc)
        next_run = _schedule_next_run(sched["schedule_type"], sched.get("cron_expr", ""))

        async with get_connection() as db:
            await db.execute(
                """UPDATE workflow_schedules
                   SET last_run=?, next_run=?, run_count=run_count+1, updated_at=datetime('now')
                   WHERE schedule_id=?""",
                (now.isoformat(), next_run, sched["schedule_id"]),
            )
            await db.commit()

    # ── CRUD ─────────────────────────────────────────────────────────────────

    async def create_schedule(
        self,
        workflow_id: str,
        name: str,
        schedule_type: str,
        cron_expr: str = "",
        input_data: dict | None = None,
        created_by: int = 0,
    ) -> str:
        schedule_id = str(uuid.uuid4())
        next_run = _schedule_next_run(schedule_type, cron_expr)
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO workflow_schedules
                   (schedule_id, workflow_id, name, schedule_type, cron_expr, input_data, next_run, created_by)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (schedule_id, workflow_id, name, schedule_type, cron_expr,
                 json.dumps(input_data or {}), next_run, created_by),
            )
            await db.commit()
        return schedule_id

    async def list_schedules(self, workflow_id: str = "") -> list[dict]:
        async with get_connection() as db:
            if workflow_id:
                cur = await db.execute(
                    "SELECT * FROM workflow_schedules WHERE workflow_id=? ORDER BY created_at DESC",
                    (workflow_id,),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM workflow_schedules ORDER BY created_at DESC"
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def toggle_schedule(self, schedule_id: str, is_active: bool) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE workflow_schedules SET is_active=?, updated_at=datetime('now') WHERE schedule_id=?",
                (1 if is_active else 0, schedule_id),
            )
            await db.commit()

    async def delete_schedule(self, schedule_id: str) -> None:
        async with get_connection() as db:
            await db.execute("DELETE FROM workflow_schedules WHERE schedule_id=?", (schedule_id,))
            await db.commit()

    async def trigger_now(self, schedule_id: str) -> Optional[str]:
        """Immediately trigger a scheduled workflow."""
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM workflow_schedules WHERE schedule_id=?",
                (schedule_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        asyncio.ensure_future(self._run_workflow(dict(row)))
        return schedule_id


workflow_scheduler = WorkflowScheduler()
