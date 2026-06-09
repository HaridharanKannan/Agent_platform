"""RAG Evaluator — Recall@K, Precision@K, MRR, MAP, NDCG, Hit Rate."""

from __future__ import annotations

import json
import math
import uuid
from datetime import datetime
from typing import List

from loguru import logger

from database.init_db import get_connection


class RAGEvaluator:

    # ── Dataset management ───────────────────────────────────────────────

    async def create_dataset(
        self,
        name: str,
        pipeline_id: str = "",
        collection_id: str = "",
        owner_id: int = 1,
    ) -> str:
        did = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO rag_eval_datasets
                   (dataset_id, name, pipeline_id, collection_id, owner_id)
                   VALUES (?,?,?,?,?)""",
                (did, name, pipeline_id, collection_id, owner_id),
            )
            await db.commit()
        return did

    async def add_question(
        self,
        dataset_id: str,
        question: str,
        expected_answer: str = "",
        reference_chunks: List[str] | None = None,
    ) -> str:
        qid = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO rag_eval_questions
                   (question_id, dataset_id, question, expected_answer, reference_chunks)
                   VALUES (?,?,?,?,?)""",
                (qid, dataset_id, question, expected_answer,
                 json.dumps(reference_chunks or [])),
            )
            await db.execute(
                "UPDATE rag_eval_datasets SET question_count = question_count + 1 WHERE dataset_id = ?",
                (dataset_id,),
            )
            await db.commit()
        return qid

    async def list_datasets(self, owner_id: int | None = None) -> list:
        async with get_connection() as db:
            if owner_id:
                cur = await db.execute(
                    "SELECT * FROM rag_eval_datasets WHERE owner_id=? ORDER BY created_at DESC",
                    (owner_id,),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM rag_eval_datasets ORDER BY created_at DESC"
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_questions(self, dataset_id: str) -> list:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM rag_eval_questions WHERE dataset_id = ?", (dataset_id,)
            )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["reference_chunks"] = json.loads(d.get("reference_chunks", "[]"))
            except Exception:
                d["reference_chunks"] = []
            result.append(d)
        return result

    async def delete_dataset(self, dataset_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM rag_eval_questions WHERE dataset_id = ?", (dataset_id,)
            )
            await db.execute(
                "DELETE FROM rag_eval_datasets WHERE dataset_id = ?", (dataset_id,)
            )
            await db.commit()

    # ── Metrics ──────────────────────────────────────────────────────────

    @staticmethod
    def recall_at_k(relevant: List[str], retrieved: List[str], k: int) -> float:
        if not relevant:
            return 0.0
        top_k = retrieved[:k]
        hits  = sum(1 for r in relevant if any(r.lower() in t.lower() for t in top_k))
        return hits / len(relevant)

    @staticmethod
    def precision_at_k(relevant: List[str], retrieved: List[str], k: int) -> float:
        if not retrieved or k == 0:
            return 0.0
        top_k = retrieved[:k]
        hits  = sum(1 for t in top_k if any(r.lower() in t.lower() for r in relevant))
        return hits / k

    @staticmethod
    def reciprocal_rank(relevant: List[str], retrieved: List[str]) -> float:
        for i, t in enumerate(retrieved, 1):
            if any(r.lower() in t.lower() for r in relevant):
                return 1.0 / i
        return 0.0

    @staticmethod
    def ndcg_at_k(relevant: List[str], retrieved: List[str], k: int) -> float:
        def rel(t: str) -> int:
            return 1 if any(r.lower() in t.lower() for r in relevant) else 0

        top_k = retrieved[:k]
        dcg   = sum(rel(t) / math.log2(i + 2) for i, t in enumerate(top_k))
        idcg  = sum(1.0 / math.log2(i + 2) for i in range(min(len(relevant), k)))
        return dcg / idcg if idcg > 0 else 0.0

    @staticmethod
    def hit_rate(relevant: List[str], retrieved: List[str]) -> float:
        if not relevant:
            return 0.0
        return 1.0 if any(
            any(r.lower() in t.lower() for r in relevant) for t in retrieved
        ) else 0.0

    # ── Run evaluation ───────────────────────────────────────────────────

    async def evaluate_dataset(
        self,
        dataset_id: str,
        collection_id: str,
        k: int = 5,
    ) -> dict:
        questions = await self.get_questions(dataset_id)
        if not questions:
            return {"error": "No questions in dataset"}

        from rag.collection_manager import collection_manager
        coll = await collection_manager.get(collection_id)
        if not coll:
            return {"error": "Collection not found"}

        recall_list, prec_list, rr_list, ndcg_list, hit_list = [], [], [], [], []
        latencies = []
        details   = []

        import time
        for q in questions:
            refs = q.get("reference_chunks") or []
            if not refs:
                continue
            t0   = time.perf_counter()
            hits = await collection_manager.search(collection_id, q["question"], top_k=k)
            ms   = int((time.perf_counter() - t0) * 1000)
            latencies.append(ms)

            retrieved = [h["content"] for h in hits]
            r_at_k    = self.recall_at_k(refs, retrieved, k)
            p_at_k    = self.precision_at_k(refs, retrieved, k)
            rr        = self.reciprocal_rank(refs, retrieved)
            ndcg      = self.ndcg_at_k(refs, retrieved, k)
            hr        = self.hit_rate(refs, retrieved)

            recall_list.append(r_at_k);  prec_list.append(p_at_k)
            rr_list.append(rr);          ndcg_list.append(ndcg)
            hit_list.append(hr)
            details.append({
                "question":    q["question"],
                "recall":      r_at_k,
                "precision":   p_at_k,
                "rr":          rr,
                "ndcg":        ndcg,
                "hit":         hr,
                "latency_ms":  ms,
            })

        n = len(recall_list) or 1
        result = {
            "dataset_id":     dataset_id,
            "collection_id":  collection_id,
            "k":              k,
            "num_questions":  len(recall_list),
            "recall_at_k":    round(sum(recall_list) / n, 4),
            "precision_at_k": round(sum(prec_list) / n, 4),
            "mrr":            round(sum(rr_list) / n, 4),
            "ndcg":           round(sum(ndcg_list) / n, 4),
            "hit_rate":       round(sum(hit_list) / n, 4),
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0,
            "details":        details,
        }

        # Persist
        rid = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO rag_eval_results
                   (result_id, dataset_id, collection_id,
                    recall_at_k, precision_at_k, mrr, ndcg, hit_rate, avg_latency_ms, details)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (rid, dataset_id, collection_id,
                 result["recall_at_k"], result["precision_at_k"],
                 result["mrr"], result["ndcg"], result["hit_rate"],
                 result["avg_latency_ms"], json.dumps(details[:20])),
            )
            await db.commit()

        result["result_id"] = rid
        return result

    async def list_results(self, collection_id: str | None = None) -> list:
        async with get_connection() as db:
            if collection_id:
                cur = await db.execute(
                    "SELECT * FROM rag_eval_results WHERE collection_id=? ORDER BY created_at DESC",
                    (collection_id,),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM rag_eval_results ORDER BY created_at DESC"
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]


rag_evaluator = RAGEvaluator()
