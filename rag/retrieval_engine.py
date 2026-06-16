"""Retrieval Engine — Dense, BM25, Hybrid, MMR, Multi-Query strategies."""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
import math
import re
import time
import uuid
from typing import List, Optional

from loguru import logger

from config import BASE_DIR, settings
from database.init_db import get_connection


<<<<<<< HEAD
from rag.chroma_client import get_chroma_client as _get_chroma_client_async
=======
def _chroma_client():
    import chromadb
    p = BASE_DIR / settings.storage.vectors
    p.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(p))
>>>>>>> origin/main


def _bm25_tokenize(text: str) -> list[str]:
    """Tokenize text for BM25 — handles CamelCase, acronyms, and compound names.

    Generates three token sets per CamelCase word, so any of these query forms
    will hit the same function name regardless of its casing convention:

      InputPAMCrash   → individual: ['input','pam','crash']
                         bigrams:    ['inputpam','pamcrash']    ← 'pamcrash' query hits here
                         original:   ['inputpamcrash']         ← 'inputpamcrash' query hits here

      InputPamcrash   → individual: ['input','pamcrash']       ← 'pamcrash' query hits here
                         bigrams:    ['inputpamcrash']
                         original:   ['inputpamcrash']
    """
    # Strip the embedding-text ' | ' separator noise
    text = text.replace(" | ", " ")

    seen:   set[str] = set()
    result: list[str] = []

    def _add(tok: str) -> None:
        tok = tok.strip(".,;:!?()[]{}\"'")
        if len(tok) >= 2 and re.search(r"[a-z0-9]", tok) and tok not in seen:
            seen.add(tok)
            result.append(tok)

    for word in text.split():
        lower_original = word.lower()

        # CamelCase split pass 1: lowercase→uppercase boundary ("InputPAM" → "Input PAM")
        s1 = re.sub(r"([a-z])([A-Z])", r"\1 \2", word)
        # CamelCase split pass 2: acronym+cap boundary ("PAMCrash" → "PAM Crash")
        s2 = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s1)
        parts = [p.lower() for p in s2.split() if len(p) >= 2]

        # Add individual split tokens
        for p in parts:
            _add(p)

        # Add bi-grams of adjacent split components ("pam"+"crash" → "pamcrash")
        for i in range(len(parts) - 1):
            _add(parts[i] + parts[i + 1])

        # Add original compound form ("inputpamcrash")
        _add(lower_original)

    return result


class RetrievalEngine:

    # ── Dense (ChromaDB cosine) ──────────────────────────────────────────

    async def _dense(
        self,
        query: str,
        chroma_name: str,
        embedding_model: str,
        embedding_provider: str,
        embedding_cfg: dict,
        top_k: int,
    ) -> List[dict]:
        from rag.embedding_registry import embedding_registry
        try:
            vecs = await embedding_registry.embed(
                [query], embedding_model, embedding_provider, embedding_cfg,
                task="query",
            )
            if not vecs:
                return []
            q_vec  = vecs[0]
<<<<<<< HEAD
            client = await _get_chroma_client_async()
            _name  = chroma_name
            _tk    = top_k

            def _do_query():
                col = client.get_or_create_collection(
                    name=_name, metadata={"hnsw:space": "cosine"}
                )
                count = col.count()
                if count == 0:
                    return None
                return col.query(
                    query_embeddings=[q_vec],
                    n_results=min(_tk, count),
                    include=["documents", "metadatas", "distances"],
                )

            results = await asyncio.to_thread(_do_query)
            if results is None:
                return []
=======
            client = _chroma_client()
            col    = client.get_or_create_collection(
                name=chroma_name, metadata={"hnsw:space": "cosine"}
            )
            count = col.count()
            if count == 0:
                return []
            results = col.query(
                query_embeddings=[q_vec],
                n_results=min(top_k, count),
                include=["documents", "metadatas", "distances"],
            )
>>>>>>> origin/main
            return self._format_results(results)
        except Exception as exc:
            logger.error(f"Dense retrieval error: {exc}")
            return []

    def _format_results(self, results: dict) -> List[dict]:
        docs   = results.get("documents", [[]])[0]
        metas  = results.get("metadatas", [[]])[0]
        dists  = results.get("distances", [[]])[0]
        output = []
        for doc, meta, dist in zip(docs, metas, dists):
            output.append({
                "content":     doc,
                "score":       round(max(0.0, 1.0 - dist), 4),
                "source":      meta.get("filename", meta.get("source", "unknown")),
                "doc_id":      meta.get("doc_id", ""),
                "chunk_index": meta.get("chunk_index", 0),
                "metadata":    meta,
            })
        return sorted(output, key=lambda x: x["score"], reverse=True)

    # ── BM25 ─────────────────────────────────────────────────────────────

    async def _bm25(
        self, query: str, collection_id: str, top_k: int
    ) -> List[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT chunk_id, content, doc_id, chunk_index, chunk_metadata FROM rag_chunks WHERE collection_id = ?",
                (collection_id,),
            )
            rows = await cur.fetchall()

        if not rows:
            return []

        corpus    = [r["content"] for r in rows]
        tokenised = [_bm25_tokenize(c) for c in corpus]
        q_tokens  = _bm25_tokenize(query)

        try:
            from rank_bm25 import BM25Okapi
            bm25   = BM25Okapi(tokenised)
            scores = bm25.get_scores(q_tokens).tolist()
        except ImportError:
            # Fallback: simple TF score
            scores = []
            for toks in tokenised:
                tf  = sum(toks.count(t) for t in q_tokens)
                scores.append(tf)

        ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)[:top_k]

        results = []
        max_score = ranked[0][1] if ranked else 1.0
        for idx, sc in ranked:
            if sc <= 0:
                continue
            row   = rows[idx]
            norm  = round(sc / max_score, 4) if max_score > 0 else 0.0
            try:
                meta = json_loads(row["chunk_metadata"])
            except Exception:
                meta = {}
            results.append({
                "content":     corpus[idx],
                "score":       norm,
                "source":      meta.get("filename", "unknown"),
                "doc_id":      row["doc_id"],
                "chunk_index": row["chunk_index"],
                "metadata":    meta,
            })
        return results

    # ── Hybrid ───────────────────────────────────────────────────────────

    async def _hybrid(
        self,
        query: str,
        collection_id: str,
        chroma_name: str,
        embedding_model: str,
        embedding_provider: str,
        embedding_cfg: dict,
        top_k: int,
        vector_weight: float = 0.4,
    ) -> List[dict]:
        # Fetch many more candidates than top_k so keyword-matching results
        # that rank low in dense search still appear in the fusion pool.
        k_each = max(top_k * 8, 50)
        dense_hits = await self._dense(
            query, chroma_name, embedding_model, embedding_provider, embedding_cfg, k_each
        )
        bm25_hits  = await self._bm25(query, collection_id, k_each)

        # Reciprocal Rank Fusion
        scores: dict[str, float] = {}
        meta_map: dict[str, dict] = {}

        for rank, hit in enumerate(dense_hits):
            key = f"{hit['doc_id']}_{hit['chunk_index']}"
            scores[key]   = scores.get(key, 0) + vector_weight / (rank + 60)
            meta_map[key] = hit

        bw = 1.0 - vector_weight
        for rank, hit in enumerate(bm25_hits):
            key = f"{hit['doc_id']}_{hit['chunk_index']}"
            scores[key]   = scores.get(key, 0) + bw / (rank + 60)
            if key not in meta_map:
                meta_map[key] = hit

        fused = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        result = []
        for key, sc in fused:
            hit        = meta_map[key].copy()
            hit["score"] = round(sc, 6)
            result.append(hit)
        return result

    # ── MMR ──────────────────────────────────────────────────────────────

    async def _mmr(
        self,
        query: str,
        chroma_name: str,
        embedding_model: str,
        embedding_provider: str,
        embedding_cfg: dict,
        top_k: int,
        diversity_factor: float = 0.3,
    ) -> List[dict]:
        from rag.embedding_registry import embedding_registry
        try:
            candidates = await self._dense(
                query, chroma_name, embedding_model, embedding_provider, embedding_cfg,
                top_k=top_k * 3,
            )
            if not candidates:
                return []

            texts   = [c["content"] for c in candidates]
            vecs_raw = await embedding_registry.embed(
                texts, embedding_model, embedding_provider, embedding_cfg,
                task="document",
            )

            import numpy as np
            from sklearn.metrics.pairwise import cosine_similarity

            q_vec = np.array(
                (await embedding_registry.embed(
                    [query], embedding_model, embedding_provider, embedding_cfg,
                    task="query",
                ))[0]
            ).reshape(1, -1)

            vecs   = np.array(vecs_raw)
            q_sims = cosine_similarity(q_vec, vecs)[0]
            c_sims = cosine_similarity(vecs, vecs)

            selected, remaining = [0], list(range(1, len(candidates)))
            while len(selected) < top_k and remaining:
                best_idx, best_score = -1, -1.0
                for idx in remaining:
                    rel  = q_sims[idx]
                    div  = max(c_sims[idx][s] for s in selected)
                    score = (1 - diversity_factor) * rel - diversity_factor * div
                    if score > best_score:
                        best_score = score
                        best_idx   = idx
                selected.append(best_idx)
                remaining.remove(best_idx)

            return [candidates[i] for i in selected]

        except Exception as exc:
            logger.warning(f"MMR fallback to dense: {exc}")
            return await self._dense(
                query, chroma_name, embedding_model, embedding_provider, embedding_cfg, top_k
            )

    # ── Multi-Query ──────────────────────────────────────────────────────

    async def _multi_query(
        self,
        query: str,
        collection_id: str,
        chroma_name: str,
        embedding_model: str,
        embedding_provider: str,
        embedding_cfg: dict,
        top_k: int,
    ) -> List[dict]:
        """Generate query variants and aggregate results."""
        # Simple rule-based query expansion
        variants = [query]
        # Paraphrase 1: start with "What is"
        if not query.lower().startswith("what"):
            variants.append(f"What is {query}?")
        # Paraphrase 2: "Tell me about"
        variants.append(f"Tell me about {query}")
        # Paraphrase 3: keywords only
        stop = {"what","is","the","a","an","of","in","on","at","to","for","with","about","tell","me"}
        kws  = " ".join(w for w in query.lower().split() if w not in stop)
        if kws and kws != query.lower():
            variants.append(kws)

        seen: dict[str, dict] = {}
        for v in variants[:4]:
            hits = await self._dense(
                v, chroma_name, embedding_model, embedding_provider, embedding_cfg,
                top_k=top_k,
            )
            for h in hits:
                key = f"{h['doc_id']}_{h['chunk_index']}"
                if key not in seen or h["score"] > seen[key]["score"]:
                    seen[key] = h

        return sorted(seen.values(), key=lambda x: x["score"], reverse=True)[:top_k]

    # ── Public entry point ───────────────────────────────────────────────

    async def search(
        self,
        query: str,
        collection_id: str,
        chroma_name: str,
        pipeline: dict | None,
        method: str = "similarity",
        top_k: int = 5,
        query_model: str | None = None,
        query_provider: str | None = None,
        query_config: dict | None = None,
    ) -> List[dict]:
        em_model    = (pipeline or {}).get("embedding_model", "all-MiniLM-L6-v2")
        em_provider = (pipeline or {}).get("embedding_provider", "local")
        em_cfg      = (pipeline or {}).get("embedding_config") or {}
        ret_cfg     = (pipeline or {}).get("retrieval_config") or {}
        top_k       = ret_cfg.get("top_k", top_k)

        # Use the caller-supplied model/provider/config for the query vector.
        # query_config preserves Ollama base_url, API keys, etc. from the pipeline.
        if query_model:
            em_model    = query_model
            em_provider = query_provider or em_provider
            em_cfg      = query_config if query_config is not None else em_cfg

        logger.debug(
            f"retrieval embed model='{em_model}' provider='{em_provider}' method='{method}'"
        )

        t0 = time.perf_counter()

        if method in ("similarity", "cosine"):
            hits = await self._dense(query, chroma_name, em_model, em_provider, em_cfg, top_k)
        elif method == "bm25":
            hits = await self._bm25(query, collection_id, top_k)
        elif method == "hybrid":
            hits = await self._hybrid(
                query, collection_id, chroma_name, em_model, em_provider, em_cfg, top_k,
                ret_cfg.get("vector_weight", 0.4),
            )
        elif method == "mmr":
            hits = await self._mmr(
                query, chroma_name, em_model, em_provider, em_cfg, top_k,
                ret_cfg.get("diversity_factor", 0.3),
            )
        elif method == "multi_query":
            hits = await self._multi_query(
                query, collection_id, chroma_name, em_model, em_provider, em_cfg, top_k
            )
        else:
            hits = await self._dense(query, chroma_name, em_model, em_provider, em_cfg, top_k)

        latency_ms = int((time.perf_counter() - t0) * 1000)
        await self._log_query(query, collection_id, (pipeline or {}).get("pipeline_id",""),
                               method, top_k, len(hits), latency_ms)
        return hits

    async def _log_query(
        self, query: str, collection_id: str, pipeline_id: str,
        method: str, top_k: int, count: int, latency_ms: int
    ) -> None:
        try:
            qid = str(uuid.uuid4())
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO rag_query_log
                       (query_id, pipeline_id, collection_id, query, retrieval_method,
                        top_k, results_count, latency_ms)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (qid, pipeline_id, collection_id, query[:500],
                     method, top_k, count, latency_ms),
                )
                await db.execute(
                    """INSERT INTO rag_metrics
                       (pipeline_id, collection_id, metric_name, metric_value)
                       VALUES (?,?,?,?)""",
                    (pipeline_id, collection_id, "query_latency_ms", latency_ms),
                )
                await db.commit()
        except Exception:
            pass


def json_loads(s: str) -> dict:
    try:
        return json_module.loads(s) if s else {}
    except Exception:
        return {}


import json as json_module

retrieval_engine = RetrievalEngine()
