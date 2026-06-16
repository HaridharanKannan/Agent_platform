"""Cost Tracker — token counting + cost estimation per pipeline/collection/user."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import List

from database.init_db import get_connection


# ── Pricing (USD per 1 000 tokens) ───────────────────────────────────────────
# Local models: cost = 0 (or compute-time estimate)
PRICING: dict[str, float] = {
    "text-embedding-3-small":  0.00002,
    "text-embedding-3-large":  0.00013,
    "text-embedding-ada-002":  0.00010,
    "embed-english-v3.0":      0.00010,
    "embed-multilingual-v3.0": 0.00010,
    "jina-embeddings-v3":      0.00002,
    # Local models: nominal GPU-hour cost ($0.0001/1k tokens as an estimate)
    "all-MiniLM-L6-v2":        0.0,
    "BAAI/bge-small-en-v1.5":  0.0,
    "BAAI/bge-base-en-v1.5":   0.0,
}

DEFAULT_LOCAL_COST = 0.0


def _price_per_1k(model: str) -> float:
    return PRICING.get(model, DEFAULT_LOCAL_COST)


class CostTracker:

    async def record(
        self,
        event_type: str,
        model: str,
        tokens: int,
        pipeline_id: str = "",
        collection_id: str = "",
        user_id: int | None = None,
        agent_id: str = "",
        details: dict | None = None,
    ) -> None:
        cost = tokens * _price_per_1k(model) / 1000
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO rag_cost_events
                   (event_id, event_type, pipeline_id, collection_id,
                    user_id, agent_id, tokens, cost_usd, model, details)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (str(uuid.uuid4()), event_type, pipeline_id, collection_id,
                 user_id, agent_id, tokens, cost, model,
                 str(details or {})),
            )
            await db.commit()

    async def get_summary(
        self,
        days: int = 30,
        pipeline_id: str = "",
        collection_id: str = "",
        user_id: int | None = None,
    ) -> dict:
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        async with get_connection() as db:
            where  = "WHERE timestamp >= ?"
            params: list = [since]
            if pipeline_id:
                where += " AND pipeline_id=?"; params.append(pipeline_id)
            if collection_id:
                where += " AND collection_id=?"; params.append(collection_id)
            if user_id:
                where += " AND user_id=?"; params.append(user_id)

            cur = await db.execute(
                f"SELECT SUM(tokens) t, SUM(cost_usd) c, COUNT(*) n FROM rag_cost_events {where}",
                params,
            )
            row = await cur.fetchone()

            cur2 = await db.execute(
                f"SELECT event_type, SUM(tokens) t, SUM(cost_usd) c FROM rag_cost_events "
                f"{where} GROUP BY event_type",
                params,
            )
            by_type = await cur2.fetchall()

            cur3 = await db.execute(
                f"SELECT model, SUM(tokens) t, SUM(cost_usd) c FROM rag_cost_events "
                f"{where} GROUP BY model ORDER BY c DESC",
                params,
            )
            by_model = await cur3.fetchall()

        return {
            "total_tokens": row["t"] or 0,
            "total_cost_usd": round(row["c"] or 0, 6),
            "total_events":  row["n"] or 0,
            "by_event_type": [{"type": r["event_type"], "tokens": r["t"], "cost": round(r["c"] or 0, 6)}
                               for r in by_type],
            "by_model": [{"model": r["model"], "tokens": r["t"], "cost": round(r["c"] or 0, 6)}
                         for r in by_model],
            "window_days": days,
        }

    async def get_per_collection(self, days: int = 30) -> List[dict]:
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT rc.name, e.collection_id,
                          SUM(e.tokens) total_tokens, SUM(e.cost_usd) total_cost
                   FROM rag_cost_events e
                   LEFT JOIN rag_collections rc ON rc.collection_id = e.collection_id
                   WHERE e.timestamp >= ?
                   GROUP BY e.collection_id
                   ORDER BY total_cost DESC""",
                (since,),
            )
            rows = await cur.fetchall()
        return [
            {
                "name":          r["name"] or r["collection_id"],
                "collection_id": r["collection_id"],
                "tokens":        r["total_tokens"] or 0,
                "cost_usd":      round(r["total_cost"] or 0, 6),
            }
            for r in rows
        ]

    async def get_daily_series(self, days: int = 30) -> List[dict]:
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT strftime('%Y-%m-%d', timestamp) day,
                          SUM(tokens) tokens, SUM(cost_usd) cost
                   FROM rag_cost_events WHERE timestamp >= ?
                   GROUP BY day ORDER BY day""",
                (since,),
            )
            rows = await cur.fetchall()
        return [
            {"date": r["day"], "tokens": r["tokens"] or 0, "cost": round(r["cost"] or 0, 6)}
            for r in rows
        ]


cost_tracker = CostTracker()
