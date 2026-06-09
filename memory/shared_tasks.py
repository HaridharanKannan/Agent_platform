"""L7 — Shared Task Pool: anonymous successful tasks from ALL users.

Quality-gated (score >= MIN_QUALITY).  Agents search this pool for similar
tasks and use the results as few-shot examples — "here is how a similar
task was solved before" — without revealing which user did it.

Privacy model
─────────────
• is_anonymous=True (default): contributed_by is stored as NULL in DB.
• Users can opt-in to attribution by setting is_anonymous=False.
• Agents only see task_description + outcome_summary + tool_sequence.
  Personal details never leak into this table.
"""
from __future__ import annotations

import json
import uuid
from typing import List

from loguru import logger

from database.init_db import get_connection

MIN_QUALITY = 0.7   # tasks below this score are not contributed


class SharedTaskRepository:

    # ── Write ──────────────────────────────────────────────────────────────

    async def contribute(
        self,
        task_description: str,
        outcome_summary: str,
        agent_id: str,
        domain: str,
        tool_sequence: list,
        quality_score: float,
        contributed_by: int,
        tags: list | None = None,
        is_anonymous: bool = True,
    ) -> str:
        """Store a successful task for future reuse.  Returns task_id or '' if rejected."""
        if quality_score < MIN_QUALITY:
            return ""
        if not task_description.strip() or not outcome_summary.strip():
            return ""

        task_id = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT OR IGNORE INTO shared_tasks
                   (task_id, agent_id, domain, task_description, outcome_summary,
                    tool_sequence, quality_score, tags, contributed_by, is_anonymous)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    task_id,
                    agent_id,
                    domain,
                    task_description[:600],
                    outcome_summary[:1200],
                    json.dumps(tool_sequence or []),
                    quality_score,
                    json.dumps(tags or []),
                    None if is_anonymous else contributed_by,
                    1 if is_anonymous else 0,
                ),
            )
            await db.commit()

        logger.info(
            f"[SharedTasks] contributed task_id={task_id[:8]} "
            f"domain={domain} score={quality_score:.2f}"
        )
        return task_id

    # ── Read ───────────────────────────────────────────────────────────────

    async def find_similar(
        self,
        query: str,
        domain: str = "",
        top_k: int = 3,
    ) -> List[dict]:
        """Return up to *top_k* tasks whose description is similar to *query*.

        Uses SQL LIKE matching on words — good enough given the task descriptions
        are already semantically rich text.  For large deployments (10k+ tasks)
        this can be upgraded to vector search.
        """
        if not query.strip():
            return []

        # Build a keyword set from the query
        stop = {"the","a","an","is","in","of","to","and","or","for","with","by"}
        keywords = [w.lower() for w in query.split() if len(w) > 3 and w.lower() not in stop]
        if not keywords:
            return []

        # Build WHERE clause: each keyword must appear somewhere in description or outcome
        conditions = " OR ".join(
            "(LOWER(task_description) LIKE ? OR LOWER(outcome_summary) LIKE ?)"
            for _ in keywords
        )
        params: list = []
        for kw in keywords:
            params += [f"%{kw}%", f"%{kw}%"]

        domain_filter = ""
        if domain:
            domain_filter = f"AND domain = ?"
            params.append(domain)

        params.append(top_k * 5)  # fetch more, score, then trim

        async with get_connection() as db:
            cur = await db.execute(
                f"""SELECT task_id, agent_id, domain, task_description,
                           outcome_summary, tool_sequence, quality_score, tags, usage_count
                    FROM shared_tasks
                    WHERE ({conditions}) {domain_filter}
                    ORDER BY quality_score DESC, usage_count DESC
                    LIMIT ?""",
                params,
            )
            rows = await cur.fetchall()

        results = []
        for r in rows:
            d = dict(r)
            d["tool_sequence"] = json.loads(d.get("tool_sequence", "[]") or "[]")
            d["tags"]          = json.loads(d.get("tags", "[]") or "[]")
            results.append(d)

        return results[:top_k]

    async def increment_usage(self, task_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE shared_tasks SET usage_count=usage_count+1 WHERE task_id=?",
                (task_id,),
            )
            await db.commit()

    async def list_recent(self, domain: str = "", limit: int = 20) -> List[dict]:
        async with get_connection() as db:
            if domain:
                cur = await db.execute(
                    "SELECT * FROM shared_tasks WHERE domain=? ORDER BY created_at DESC LIMIT ?",
                    (domain, limit),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM shared_tasks ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                )
            rows = await cur.fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["tool_sequence"] = json.loads(d.get("tool_sequence", "[]") or "[]")
            d["tags"]          = json.loads(d.get("tags", "[]") or "[]")
            results.append(d)
        return results

    async def count(self, domain: str = "") -> int:
        async with get_connection() as db:
            if domain:
                cur = await db.execute(
                    "SELECT COUNT(*) n FROM shared_tasks WHERE domain=?", (domain,)
                )
            else:
                cur = await db.execute("SELECT COUNT(*) n FROM shared_tasks")
            row = await cur.fetchone()
        return row["n"] if row else 0

    # ── Prompt helper ──────────────────────────────────────────────────────

    @staticmethod
    def format_for_prompt(tasks: List[dict]) -> str:
        """Format similar tasks as a few-shot examples block for system prompts."""
        if not tasks:
            return ""
        lines = ["SIMILAR TASKS (solved previously — use as reference):"]
        for i, t in enumerate(tasks, 1):
            lines.append(f"\n[Example {i}]")
            lines.append(f"Task:    {t['task_description']}")
            lines.append(f"Outcome: {t['outcome_summary']}")
            seq = t.get("tool_sequence") or []
            if seq:
                tool_names = " → ".join(
                    s.get("tool", s) if isinstance(s, dict) else str(s)
                    for s in seq[:5]
                )
                lines.append(f"Tools:   {tool_names}")
        return "\n".join(lines)


shared_task_repo = SharedTaskRepository()
