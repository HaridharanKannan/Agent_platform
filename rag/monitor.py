"""RAG Monitor — query metrics, latency stats, collection growth."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List

from database.init_db import get_connection


class RAGMonitor:

    async def get_query_stats(
        self,
        pipeline_id: str = "",
        collection_id: str = "",
        hours: int = 24,
    ) -> dict:
        since = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        async with get_connection() as db:
            where  = "WHERE created_at >= ?"
            params = [since]
            if pipeline_id:
                where += " AND pipeline_id = ?"; params.append(pipeline_id)
            if collection_id:
                where += " AND collection_id = ?"; params.append(collection_id)

            cur = await db.execute(
                f"SELECT COUNT(*) n, AVG(latency_ms) avg_lat, MAX(latency_ms) max_lat, "
                f"AVG(results_count) avg_results FROM rag_query_log {where}",
                params,
            )
            row = await cur.fetchone()

            cur2 = await db.execute(
                f"SELECT retrieval_method, COUNT(*) n FROM rag_query_log {where} "
                f"GROUP BY retrieval_method",
                params,
            )
            method_rows = await cur2.fetchall()

        return {
            "total_queries":    row["n"] or 0,
            "avg_latency_ms":   round(row["avg_lat"] or 0, 1),
            "max_latency_ms":   row["max_lat"] or 0,
            "avg_results":      round(row["avg_results"] or 0, 1),
            "by_method":        {r["retrieval_method"]: r["n"] for r in method_rows},
            "window_hours":     hours,
        }

    async def get_hourly_series(
        self,
        collection_id: str = "",
        hours: int = 24,
    ) -> List[dict]:
        since = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        async with get_connection() as db:
            where  = "WHERE created_at >= ?"
            params = [since]
            if collection_id:
                where += " AND collection_id = ?"; params.append(collection_id)
            cur = await db.execute(
                f"SELECT strftime('%Y-%m-%dT%H:00:00', created_at) hour, "
                f"COUNT(*) n, AVG(latency_ms) avg_lat "
                f"FROM rag_query_log {where} GROUP BY hour ORDER BY hour",
                params,
            )
            rows = await cur.fetchall()
        return [{"hour": r["hour"], "queries": r["n"], "avg_latency": round(r["avg_lat"] or 0, 1)}
                for r in rows]

    async def get_top_queries(
        self, collection_id: str = "", limit: int = 10
    ) -> List[dict]:
        async with get_connection() as db:
            where  = ""
            params = []
            if collection_id:
                where = "WHERE collection_id = ?"; params.append(collection_id)
            cur = await db.execute(
                f"SELECT query, COUNT(*) n, AVG(latency_ms) avg_lat "
                f"FROM rag_query_log {where} GROUP BY query ORDER BY n DESC LIMIT ?",
                params + [limit],
            )
            rows = await cur.fetchall()
        return [{"query": r["query"], "count": r["n"], "avg_latency": round(r["avg_lat"] or 0, 1)}
                for r in rows]

    async def get_collection_growth(self, collection_id: str) -> List[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT strftime('%Y-%m-%d', created_at) day, COUNT(*) n
                   FROM rag_collection_docs WHERE collection_id = ?
                   GROUP BY day ORDER BY day""",
                (collection_id,),
            )
            rows = await cur.fetchall()
        cumulative, running = [], 0
        for r in rows:
            running += r["n"]
            cumulative.append({"date": r["day"], "documents": running})
        return cumulative

    async def get_platform_summary(self) -> dict:
        async with get_connection() as db:
            cur = await db.execute("SELECT COUNT(*) n FROM rag_pipelines WHERE is_active=1")
            p_row = await cur.fetchone()
            cur = await db.execute(
                "SELECT COUNT(*) n, SUM(chunk_count) c, SUM(document_count) d FROM rag_collections"
            )
            c_row = await cur.fetchone()
            cur = await db.execute("SELECT COUNT(*) n FROM rag_query_log")
            q_row = await cur.fetchone()
            cur = await db.execute("SELECT COUNT(*) n FROM rag_embedding_models WHERE is_enabled=1")
            e_row = await cur.fetchone()
        return {
            "pipelines":   p_row["n"] or 0,
            "collections": c_row["n"] or 0,
            "chunks":      c_row["c"] or 0,
            "documents":   c_row["d"] or 0,
            "queries":     q_row["n"] or 0,
            "models":      e_row["n"] or 0,
        }


rag_monitor = RAGMonitor()
