"""
Background Task Manager — tracks long-running platform operations.

Tasks survive page navigation (stored at process level), so users can:
  • Start a folder-index in RAG Studio → close the dialog → watch the
    dashboard tile update in real time.
  • Start an agent run → switch to another tab → come back and see results.

Usage
-----
    from tasks.task_manager import task_manager

    task_id = task_manager.create(
        name="Indexing docs/",
        type="rag_index",
        user_id=1,
        meta={"collection": "ansa_api", "folder": "C:/docs"},
    )

    task_manager.update(task_id, progress=0.4, current=40, total=100,
                        message="Indexing config.json…")

    task_manager.complete(task_id, result={"files": 100, "chunks": 843})
    # or
    task_manager.fail(task_id, error="Pipeline not found")
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from loguru import logger


# ── Task record ───────────────────────────────────────────────────────────────

@dataclass
class TaskRecord:
    task_id:    str
    name:       str
    type:       str          # "rag_index" | "agent_run" | "workflow" | "rag_html_index"
    user_id:    int
    status:     str          # "running" | "completed" | "failed" | "cancelled"
    progress:   float = 0.0  # 0.0 – 1.0
    current:    int   = 0
    total:      int   = 0
    message:    str   = ""
    result:     Optional[dict] = None
    error:      Optional[str]  = None
    meta:       dict  = field(default_factory=dict)
    started_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    # ── Computed helpers ──────────────────────────────────────────────────────

    @property
    def elapsed_seconds(self) -> int:
        return int((datetime.utcnow() - self.started_at).total_seconds())

    @property
    def elapsed_label(self) -> str:
        s = self.elapsed_seconds
        if s < 60:
            return f"{s}s"
        return f"{s // 60}m {s % 60}s"

    @property
    def pct_label(self) -> str:
        return f"{int(self.progress * 100)}%"

    @property
    def is_active(self) -> bool:
        return self.status == "running"

    @property
    def icon(self) -> str:
        return {
            "rag_index":      "folder_special",
            "rag_html_index": "folder_special",
            "agent_run":      "smart_toy",
            "workflow":       "account_tree",
        }.get(self.type, "sync")

    @property
    def status_color(self) -> str:
        return {
            "running":   "blue",
            "completed": "green",
            "failed":    "red",
            "cancelled": "gray",
        }.get(self.status, "gray")


# ── Manager ───────────────────────────────────────────────────────────────────

class TaskManager:
    """
    In-memory background-task registry.  Thread/coroutine safe for the single
    asyncio event loop NiceGUI / uvicorn runs on.
    """

    def __init__(self):
        self._tasks: dict[str, TaskRecord] = {}

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def create(
        self,
        name:    str,
        type:    str,
        user_id: int,
        total:   int  = 0,
        meta:    dict | None = None,
    ) -> str:
        """Register a new task and return its task_id."""
        task_id = str(uuid.uuid4())
        self._tasks[task_id] = TaskRecord(
            task_id=task_id,
            name=name,
            type=type,
            user_id=user_id,
            status="running",
            total=total,
            meta=meta or {},
        )
        logger.info(f"[task] created  {task_id[:8]} — {name!r} (type={type})")
        return task_id

    def update(
        self,
        task_id:  str,
        progress: float | None = None,
        current:  int   | None = None,
        total:    int   | None = None,
        message:  str   | None = None,
    ) -> None:
        """Update only the fields that are explicitly provided (None = leave unchanged)."""
        rec = self._tasks.get(task_id)
        if rec:
            if progress is not None:
                rec.progress = min(max(progress, 0.0), 1.0)
            if current is not None:
                rec.current = current
            if total is not None:
                rec.total = total if total else rec.total
            if message is not None:
                rec.message = message
            rec.updated_at = datetime.utcnow()

    def complete(self, task_id: str, result: dict | None = None) -> None:
        rec = self._tasks.get(task_id)
        if rec:
            rec.status     = "completed"
            rec.progress   = 1.0
            rec.result     = result or {}
            rec.updated_at = datetime.utcnow()
            logger.info(f"[task] complete {task_id[:8]} — {rec.name!r}")

    def fail(self, task_id: str, error: str = "") -> None:
        rec = self._tasks.get(task_id)
        if rec:
            rec.status     = "failed"
            rec.error      = error
            rec.updated_at = datetime.utcnow()
            logger.warning(f"[task] failed   {task_id[:8]} — {rec.name!r}: {error}")

    def cancel(self, task_id: str) -> None:
        rec = self._tasks.get(task_id)
        if rec and rec.status == "running":
            rec.status     = "cancelled"
            rec.updated_at = datetime.utcnow()
            logger.info(f"[task] cancelled {task_id[:8]} — {rec.name!r}")

    # ── Queries ───────────────────────────────────────────────────────────────

    def get(self, task_id: str) -> TaskRecord | None:
        return self._tasks.get(task_id)

    def list_active(self, user_id: int | None = None) -> list[TaskRecord]:
        return [
            t for t in self._tasks.values()
            if t.status == "running" and (user_id is None or t.user_id == user_id)
        ]

    def list_recent(
        self,
        user_id: int | None = None,
        limit:   int = 20,
    ) -> list[TaskRecord]:
        """Return the most-recently-updated tasks (active + finished)."""
        tasks = [
            t for t in self._tasks.values()
            if user_id is None or t.user_id == user_id
        ]
        tasks.sort(key=lambda t: t.updated_at, reverse=True)
        return tasks[:limit]

    def purge_old(self, keep_seconds: int = 3600) -> int:
        """Remove finished tasks older than keep_seconds. Returns count removed."""
        cutoff = datetime.utcnow().timestamp() - keep_seconds
        to_del = [
            tid for tid, t in self._tasks.items()
            if not t.is_active and t.updated_at.timestamp() < cutoff
        ]
        for tid in to_del:
            del self._tasks[tid]
        return len(to_del)


task_manager = TaskManager()
