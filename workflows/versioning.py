"""Workflow version history management."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from loguru import logger

from database.init_db import get_connection


class WorkflowVersioning:

    async def create_version(
        self,
        workflow_id: str,
        graph_json: str,
        name: str,
        description: str = "",
        change_summary: str = "",
        created_by: int = 0,
        publish: bool = False,
    ) -> str:
        version_id = str(uuid.uuid4())
        async with get_connection() as db:
            # Get next version number
            cur = await db.execute(
                "SELECT MAX(version_number) FROM workflow_versions WHERE workflow_id=?",
                (workflow_id,),
            )
            row = await cur.fetchone()
            version_number = (row[0] or 0) + 1

            await db.execute(
                """INSERT INTO workflow_versions
                   (version_id, workflow_id, version_number, graph_json, name, description,
                    change_summary, is_published, created_by)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (version_id, workflow_id, version_number, graph_json, name, description,
                 change_summary, 1 if publish else 0, created_by),
            )
            if publish:
                # Mark previous versions as not published
                await db.execute(
                    "UPDATE workflow_versions SET is_published=0 WHERE workflow_id=? AND version_id!=?",
                    (workflow_id, version_id),
                )
                await db.execute(
                    "UPDATE workflows SET status='published', current_version=? WHERE workflow_id=?",
                    (version_number, workflow_id),
                )
            else:
                await db.execute(
                    "UPDATE workflows SET current_version=? WHERE workflow_id=?",
                    (version_number, workflow_id),
                )
            await db.commit()
        logger.info(f"Created version {version_number} for workflow {workflow_id}")
        return version_id

    async def list_versions(self, workflow_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT version_id, version_number, name, description, change_summary,
                          is_published, created_by, created_at
                   FROM workflow_versions WHERE workflow_id=?
                   ORDER BY version_number DESC""",
                (workflow_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_version(self, version_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM workflow_versions WHERE version_id=?",
                (version_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["graph"] = json.loads(d.get("graph_json", "{}"))
        except Exception:
            d["graph"] = {}
        return d

    async def restore_version(self, workflow_id: str, version_id: str) -> bool:
        """Restore a workflow to a specific version."""
        version = await self.get_version(version_id)
        if not version or version.get("workflow_id") != workflow_id:
            return False

        async with get_connection() as db:
            await db.execute(
                "UPDATE workflows SET graph_json=?, updated_at=datetime('now') WHERE workflow_id=?",
                (version["graph_json"], workflow_id),
            )
            await db.commit()
        logger.info(f"Restored workflow {workflow_id} to version {version['version_number']}")
        return True

    async def compare_versions(self, version_id_a: str, version_id_b: str) -> dict:
        """Compare two versions and return diff summary."""
        va = await self.get_version(version_id_a)
        vb = await self.get_version(version_id_b)
        if not va or not vb:
            return {"error": "Version not found"}

        graph_a = va.get("graph", {})
        graph_b = vb.get("graph", {})
        nodes_a = {n["id"]: n for n in graph_a.get("nodes", [])}
        nodes_b = {n["id"]: n for n in graph_b.get("nodes", [])}

        added = [n for n in nodes_b if n not in nodes_a]
        removed = [n for n in nodes_a if n not in nodes_b]
        changed = [n for n in nodes_a if n in nodes_b and nodes_a[n] != nodes_b[n]]

        return {
            "version_a": {"id": version_id_a, "number": va.get("version_number")},
            "version_b": {"id": version_id_b, "number": vb.get("version_number")},
            "nodes_added": added,
            "nodes_removed": removed,
            "nodes_changed": changed,
            "edge_count_a": len(graph_a.get("edges", [])),
            "edge_count_b": len(graph_b.get("edges", [])),
        }

    async def publish_version(self, workflow_id: str, version_id: str) -> bool:
        async with get_connection() as db:
            await db.execute(
                "UPDATE workflow_versions SET is_published=0 WHERE workflow_id=?",
                (workflow_id,),
            )
            await db.execute(
                "UPDATE workflow_versions SET is_published=1 WHERE version_id=?",
                (version_id,),
            )
            await db.execute(
                "UPDATE workflows SET status='published' WHERE workflow_id=?",
                (workflow_id,),
            )
            await db.commit()
        return True

    async def auto_save_version(self, workflow_id: str, graph_json: str, name: str) -> None:
        """Auto-save a draft version without incrementing the published version."""
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT version_id FROM workflow_versions WHERE workflow_id=? AND is_published=0 ORDER BY created_at DESC LIMIT 1",
                (workflow_id,),
            )
            row = await cur.fetchone()
            if row:
                # Update existing draft
                await db.execute(
                    "UPDATE workflow_versions SET graph_json=?, name=? WHERE version_id=?",
                    (graph_json, name, row["version_id"]),
                )
            else:
                # Create first draft
                await self.create_version(workflow_id, graph_json, name, change_summary="Auto-save")
            await db.commit()


workflow_versioning = WorkflowVersioning()
