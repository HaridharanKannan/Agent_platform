"""CRUD for workflows in SQLite."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from loguru import logger

from database.init_db import get_connection
from workflows.models import Workflow, WorkflowGraph


class WorkflowStorage:

    async def save(self, workflow: Workflow, user_id: int) -> str:
        graph_json = workflow.graph.model_dump_json()
        async with get_connection() as db:
            existing = await (await db.execute(
                "SELECT id FROM workflows WHERE workflow_id = ?", (workflow.workflow_id,)
            )).fetchone()

            if existing:
                await db.execute(
                    """UPDATE workflows
                       SET name=?, description=?, graph_json=?, updated_at=datetime('now')
                       WHERE workflow_id=?""",
                    (workflow.name, workflow.description, graph_json, workflow.workflow_id),
                )
            else:
                await db.execute(
                    """INSERT INTO workflows
                       (workflow_id, name, description, graph_json, created_by)
                       VALUES (?, ?, ?, ?, ?)""",
                    (workflow.workflow_id, workflow.name,
                     workflow.description, graph_json, user_id),
                )
            await db.commit()
        return workflow.workflow_id

    async def get(self, workflow_id: str) -> Optional[Workflow]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM workflows WHERE workflow_id = ?", (workflow_id,)
            )
            row = await cur.fetchone()
        if not row:
            return None
        return self._row_to_workflow(row)

    async def list_all(self, user_id: Optional[int] = None) -> list[dict]:
        async with get_connection() as db:
            if user_id:
                cur = await db.execute(
                    "SELECT workflow_id, name, description, created_at, updated_at FROM workflows "
                    "WHERE is_active=1 AND created_by=? ORDER BY updated_at DESC",
                    (user_id,),
                )
            else:
                cur = await db.execute(
                    "SELECT workflow_id, name, description, created_at, updated_at FROM workflows "
                    "WHERE is_active=1 ORDER BY updated_at DESC"
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def delete(self, workflow_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE workflows SET is_active=0 WHERE workflow_id=?", (workflow_id,)
            )
            await db.commit()

    async def save_run(
        self,
        workflow_id: str,
        session_id: str,
        user_id: int,
        input_data: dict,
        output_data: dict,
        status: str = "completed",
        error: str = "",
    ) -> str:
        run_id = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO workflow_runs
                   (run_id, workflow_id, session_id, user_id, status,
                    input_data, output_data, error, completed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))""",
                (
                    run_id, workflow_id, session_id, user_id, status,
                    json.dumps(input_data), json.dumps(output_data), error,
                ),
            )
            await db.commit()
        return run_id

    async def list_runs(self, workflow_id: str, limit: int = 20) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT run_id, status, started_at, completed_at, error
                   FROM workflow_runs WHERE workflow_id=?
                   ORDER BY started_at DESC LIMIT ?""",
                (workflow_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    def _row_to_workflow(self, row) -> Workflow:
        d = dict(row)
        try:
            graph_data = json.loads(d.get("graph_json", "{}"))
            graph = WorkflowGraph.model_validate(graph_data)
        except Exception:
            graph = WorkflowGraph()
        return Workflow(
            workflow_id=d["workflow_id"],
            name=d["name"],
            description=d.get("description", ""),
            graph=graph,
            created_by=d.get("created_by", 0),
            created_at=d.get("created_at", ""),
            updated_at=d.get("updated_at", ""),
        )


workflow_storage = WorkflowStorage()
