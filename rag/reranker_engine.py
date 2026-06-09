"""Reranker Engine — cross-encoder and stub providers."""

from __future__ import annotations

import asyncio
import time
from typing import List

from loguru import logger


_cross_encoder_cache: dict = {}


class RerankerEngine:

    RERANKERS = {
        "none":           "No Reranking",
        "cross_encoder":  "Cross-Encoder (local)",
        "bge_reranker":   "BGE Reranker (local)",
        "cohere":         "Cohere Reranker (API)",
        "jina":           "Jina Reranker (API)",
    }

    # ── Main entry ───────────────────────────────────────────────────────

    async def rerank(
        self,
        query: str,
        hits: List[dict],
        reranker: str = "cross_encoder",
        config: dict | None = None,
        top_n: int | None = None,
    ) -> List[dict]:
        config = config or {}
        top_n  = top_n or config.get("top_n", len(hits))

        if reranker == "none" or not hits:
            return hits[:top_n]
        if reranker in ("cross_encoder", "bge_reranker"):
            return await self._cross_encoder(query, hits, config, top_n)
        if reranker == "cohere":
            return await self._cohere(query, hits, config, top_n)
        if reranker == "jina":
            return await self._jina(query, hits, config, top_n)
        return hits[:top_n]

    # ── Cross-Encoder ────────────────────────────────────────────────────

    async def _cross_encoder(
        self, query: str, hits: List[dict], config: dict, top_n: int
    ) -> List[dict]:
        model_name = config.get(
            "model",
            "cross-encoder/ms-marco-MiniLM-L-6-v2"
            if True else "BAAI/bge-reranker-base",
        )
        loop = asyncio.get_event_loop()

        def _score():
            global _cross_encoder_cache
            from sentence_transformers import CrossEncoder
            if model_name not in _cross_encoder_cache:
                logger.info(f"Loading cross-encoder: {model_name}")
                _cross_encoder_cache[model_name] = CrossEncoder(model_name)
            ce     = _cross_encoder_cache[model_name]
            pairs  = [(query, h["content"]) for h in hits]
            return ce.predict(pairs).tolist()

        try:
            scores = await loop.run_in_executor(None, _score)
            for hit, sc in zip(hits, scores):
                hit["rerank_score"]  = round(float(sc), 4)
                hit["orig_score"]    = hit.get("score", 0.0)
            ranked = sorted(hits, key=lambda x: x["rerank_score"], reverse=True)
            for r in ranked:
                r["score"] = r["rerank_score"]
            return ranked[:top_n]
        except Exception as exc:
            logger.warning(f"Cross-encoder fallback (no rerank): {exc}")
            return hits[:top_n]

    # ── Cohere ───────────────────────────────────────────────────────────

    async def _cohere(
        self, query: str, hits: List[dict], config: dict, top_n: int
    ) -> List[dict]:
        import httpx
        api_key = config.get("api_key", "")
        if not api_key:
            logger.warning("Cohere reranker: API key not configured")
            return hits[:top_n]
        model = config.get("model", "rerank-multilingual-v3.0")
        docs  = [h["content"][:500] for h in hits]
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    "https://api.cohere.ai/v1/rerank",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"query": query, "documents": docs,
                          "model": model, "top_n": top_n},
                )
                resp.raise_for_status()
                results = resp.json()["results"]
            reranked = []
            for r in results:
                hit = hits[r["index"]].copy()
                hit["orig_score"]   = hit.get("score", 0.0)
                hit["rerank_score"] = round(r["relevance_score"], 4)
                hit["score"]        = hit["rerank_score"]
                reranked.append(hit)
            return reranked
        except Exception as exc:
            logger.warning(f"Cohere reranker error: {exc}")
            return hits[:top_n]

    # ── Jina ─────────────────────────────────────────────────────────────

    async def _jina(
        self, query: str, hits: List[dict], config: dict, top_n: int
    ) -> List[dict]:
        import httpx
        api_key = config.get("api_key", "")
        if not api_key:
            return hits[:top_n]
        model = config.get("model", "jina-reranker-v2-base-multilingual")
        docs  = [h["content"][:500] for h in hits]
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    "https://api.jina.ai/v1/rerank",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"query": query, "documents": docs,
                          "model": model, "top_n": top_n},
                )
                resp.raise_for_status()
                results = resp.json()["results"]
            reranked = []
            for r in results:
                hit = hits[r["index"]].copy()
                hit["orig_score"]   = hit.get("score", 0.0)
                hit["rerank_score"] = round(r["relevance_score"], 4)
                hit["score"]        = hit["rerank_score"]
                reranked.append(hit)
            return reranked
        except Exception as exc:
            logger.warning(f"Jina reranker error: {exc}")
            return hits[:top_n]

    # ── Benchmark ────────────────────────────────────────────────────────

    async def compare(
        self,
        query: str,
        hits: List[dict],
        reranker: str = "cross_encoder",
        config: dict | None = None,
    ) -> dict:
        """Return before/after comparison for the Reranking Lab."""
        before = [{"rank": i + 1, **h} for i, h in enumerate(hits)]
        t0     = time.perf_counter()
        after_hits = await self.rerank(query, [h.copy() for h in hits], reranker, config)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        after  = [{"rank": i + 1, **h} for i, h in enumerate(after_hits)]
        return {
            "before":     before,
            "after":      after,
            "latency_ms": latency_ms,
            "reranker":   reranker,
        }


reranker_engine = RerankerEngine()
