"""L8 — Domain Knowledge Store: agent-accumulated facts shared across ALL users.

Each agent type (ansa_agent, researcher, coder …) owns a slice of this store
identified by agent_id + domain.  Knowledge is written automatically after
successful runs and read before every run so agents get smarter over time.

Categories
──────────
  api_pattern      A specific API call that worked: args, result shape
  error_fix        An error that occurred and how it was resolved
  best_practice    A discovered approach that produced high-quality outcomes
  constraint       A hard rule learned from failures (e.g. "never pass None to X")
  concept          A domain fact (e.g. "PAMCrash format requires absolute paths")

Confidence scoring
──────────────────
  1.0  learned from a single successful run
  Reinforcement (each subsequent confirming run) adds 0.1, capped at 3.0
  Contradictions lower confidence by 0.3
"""
from __future__ import annotations

import json
import uuid
from typing import List

from loguru import logger

from database.init_db import get_connection


class DomainKnowledgeStore:

    # ── Write ──────────────────────────────────────────────────────────────

    async def learn(
        self,
        agent_id: str,
        domain: str,
        category: str,
        title: str,
        content: str,
        source_task_id: str = "",
        confidence: float = 1.0,
    ) -> str:
        """Store a new knowledge item.  Returns knowledge_id."""
        if not content.strip() or not title.strip():
            return ""

        knowledge_id = str(uuid.uuid4())
        async with get_connection() as db:
            # Check for near-duplicate title to avoid redundant entries
            existing = await (await db.execute(
                """SELECT knowledge_id FROM domain_knowledge
                   WHERE agent_id=? AND domain=? AND LOWER(title)=?""",
                (agent_id, domain, title.lower().strip()),
            )).fetchone()

            if existing:
                # Reinforce existing entry instead of creating a duplicate
                await self._reinforce(existing["knowledge_id"], db)
            else:
                await db.execute(
                    """INSERT INTO domain_knowledge
                       (knowledge_id, agent_id, domain, category, title,
                        content, source_task_id, confidence)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (
                        knowledge_id, agent_id, domain, category,
                        title[:200], content[:2000],
                        source_task_id, min(confidence, 3.0),
                    ),
                )
                logger.info(
                    f"[DomainKnowledge] learned: [{agent_id}/{domain}/{category}] {title[:60]}"
                )
            await db.commit()
        return knowledge_id

    async def reinforce(self, knowledge_id: str) -> None:
        """Signal that a knowledge item was confirmed again (+0.1 confidence, usage++)."""
        async with get_connection() as db:
            await self._reinforce(knowledge_id, db)
            await db.commit()

    async def contradict(self, knowledge_id: str) -> None:
        """Signal that a knowledge item led to a failure (-0.3 confidence)."""
        async with get_connection() as db:
            await db.execute(
                """UPDATE domain_knowledge
                   SET confidence = MAX(0.1, confidence - 0.3),
                       updated_at = datetime('now')
                   WHERE knowledge_id=?""",
                (knowledge_id,),
            )
            await db.commit()

    async def verify(self, knowledge_id: str) -> None:
        """Mark a knowledge item as manually reviewed (verified=1)."""
        async with get_connection() as db:
            await db.execute(
                "UPDATE domain_knowledge SET verified=1 WHERE knowledge_id=?",
                (knowledge_id,),
            )
            await db.commit()

    # ── Read ───────────────────────────────────────────────────────────────

    async def search(
        self,
        query: str,
        agent_id: str = "",
        domain: str = "",
        top_k: int = 5,
        min_confidence: float = 0.5,
    ) -> List[dict]:
        """Return knowledge items relevant to *query*, ordered by confidence × usage."""
        if not query.strip():
            return []

        stop = {"the","a","an","is","in","of","to","and","or","for","with","by","that","this"}
        keywords = [w.lower() for w in query.split() if len(w) > 3 and w.lower() not in stop]
        if not keywords:
            return []

        conditions = " OR ".join(
            "(LOWER(title) LIKE ? OR LOWER(content) LIKE ?)"
            for _ in keywords
        )
        params: list = []
        for kw in keywords:
            params += [f"%{kw}%", f"%{kw}%"]

        filters = f"AND confidence >= {min_confidence}"
        if agent_id:
            filters += " AND agent_id=?"
            params.append(agent_id)
        if domain:
            filters += " AND domain=?"
            params.append(domain)

        params.append(top_k * 3)

        async with get_connection() as db:
            cur = await db.execute(
                f"""SELECT knowledge_id, agent_id, domain, category,
                           title, content, confidence, usage_count, verified
                    FROM domain_knowledge
                    WHERE ({conditions}) {filters}
                    ORDER BY (confidence * (1 + usage_count * 0.05)) DESC
                    LIMIT ?""",
                params,
            )
            rows = await cur.fetchall()

        return [dict(r) for r in rows[:top_k]]

    async def get_all(
        self,
        agent_id: str,
        domain: str = "",
        limit: int = 50,
    ) -> List[dict]:
        """Return all knowledge for an agent/domain, highest confidence first."""
        async with get_connection() as db:
            if domain:
                cur = await db.execute(
                    """SELECT * FROM domain_knowledge
                       WHERE agent_id=? AND domain=?
                       ORDER BY confidence DESC LIMIT ?""",
                    (agent_id, domain, limit),
                )
            else:
                cur = await db.execute(
                    """SELECT * FROM domain_knowledge
                       WHERE agent_id=?
                       ORDER BY confidence DESC LIMIT ?""",
                    (agent_id, limit),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def record_usage(self, knowledge_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                """UPDATE domain_knowledge
                   SET usage_count=usage_count+1, last_used=datetime('now')
                   WHERE knowledge_id=?""",
                (knowledge_id,),
            )
            await db.commit()

    async def count(self, agent_id: str = "", domain: str = "") -> int:
        async with get_connection() as db:
            if agent_id and domain:
                cur = await db.execute(
                    "SELECT COUNT(*) n FROM domain_knowledge WHERE agent_id=? AND domain=?",
                    (agent_id, domain),
                )
            elif agent_id:
                cur = await db.execute(
                    "SELECT COUNT(*) n FROM domain_knowledge WHERE agent_id=?", (agent_id,)
                )
            else:
                cur = await db.execute("SELECT COUNT(*) n FROM domain_knowledge")
            row = await cur.fetchone()
        return row["n"] if row else 0

    # ── Prompt helper ──────────────────────────────────────────────────────

    @staticmethod
    def format_for_prompt(items: List[dict]) -> str:
        """Format domain knowledge as an agent system-prompt block."""
        if not items:
            return ""
        lines = ["DOMAIN KNOWLEDGE (learned from previous runs — apply this):"]
        for item in items:
            cat = item.get("category", "")
            title = item.get("title", "")
            content = item.get("content", "")
            conf = item.get("confidence", 1.0)
            verified = " ✓" if item.get("verified") else ""
            header = f"[{cat.upper()}]{verified} {title}"
            if conf >= 2.0:
                header += " (high confidence)"
            lines.append(f"\n{header}")
            lines.append(content[:400])
        return "\n".join(lines)

    # ── Internal ───────────────────────────────────────────────────────────

    @staticmethod
    async def _reinforce(knowledge_id: str, db) -> None:
        await db.execute(
            """UPDATE domain_knowledge
               SET confidence  = MIN(3.0, confidence + 0.1),
                   usage_count = usage_count + 1,
                   last_used   = datetime('now'),
                   updated_at  = datetime('now')
               WHERE knowledge_id=?""",
            (knowledge_id,),
        )


domain_knowledge_store = DomainKnowledgeStore()
