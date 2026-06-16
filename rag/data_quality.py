"""Data Quality Center — duplicate detection, orphan checks, quality scoring."""

from __future__ import annotations

import hashlib
from typing import List

from loguru import logger

from database.init_db import get_connection


class DataQualityEngine:

    async def analyze_collection(self, collection_id: str) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT chunk_id, doc_id, content, content_hash, token_count FROM rag_chunks WHERE collection_id = ?",
                (collection_id,),
            )
            rows = await cur.fetchall()

        chunks = [dict(r) for r in rows]
        if not chunks:
            return {
                "collection_id":    collection_id,
                "total_chunks":     0,
                "empty_chunks":     [],
                "exact_duplicates": [],
                "near_duplicates":  [],
                "short_chunks":     [],
                "orphan_chunks":    [],
                "quality_score":    100.0,
                "issues":           [],
            }

        issues          = []
        empty_chunks    = []
        exact_dupes     = []
        short_chunks    = []
        orphan_chunks   = []

        # Empty chunks
        for c in chunks:
            if not c.get("content", "").strip():
                empty_chunks.append(c["chunk_id"])

        # Exact duplicates by hash
        hash_seen: dict[str, str] = {}
        for c in chunks:
            h = c.get("content_hash") or hashlib.md5(c["content"].encode()).hexdigest()
            if h in hash_seen:
                exact_dupes.append({
                    "chunk_id": c["chunk_id"],
                    "duplicate_of": hash_seen[h],
                })
            else:
                hash_seen[h] = c["chunk_id"]

        # Short chunks (< 50 chars)
        for c in chunks:
            if 0 < len(c.get("content", "")) < 50:
                short_chunks.append(c["chunk_id"])

        # Orphan chunks (doc_id not in rag_collection_docs)
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT doc_id FROM rag_collection_docs WHERE collection_id = ?",
                (collection_id,),
            )
            doc_rows = await cur.fetchall()
        known_docs = {r["doc_id"] for r in doc_rows}
        for c in chunks:
            if c["doc_id"] not in known_docs:
                orphan_chunks.append(c["chunk_id"])

        # Near-duplicates (cosine similarity using TF-IDF approximation)
        near_dupes = self._detect_near_duplicates(chunks)

        # Aggregate quality score
        penalty = (
            len(empty_chunks) * 5
            + len(exact_dupes) * 3
            + len(near_dupes)  * 1
            + len(short_chunks) * 1
            + len(orphan_chunks) * 2
        )
        quality = max(0.0, 100.0 - penalty)

        if empty_chunks:
            issues.append(f"{len(empty_chunks)} empty chunks found")
        if exact_dupes:
            issues.append(f"{len(exact_dupes)} exact duplicate chunks")
        if near_dupes:
            issues.append(f"{len(near_dupes)} near-duplicate chunk pairs")
        if short_chunks:
            issues.append(f"{len(short_chunks)} very short chunks (<50 chars)")
        if orphan_chunks:
            issues.append(f"{len(orphan_chunks)} orphan chunks (missing document record)")

        return {
            "collection_id":    collection_id,
            "total_chunks":     len(chunks),
            "empty_chunks":     empty_chunks,
            "exact_duplicates": exact_dupes,
            "near_duplicates":  near_dupes,
            "short_chunks":     short_chunks,
            "orphan_chunks":    orphan_chunks,
            "quality_score":    round(quality, 1),
            "issues":           issues,
        }

    def _detect_near_duplicates(
        self, chunks: List[dict], threshold: float = 0.9
    ) -> List[dict]:
        """Approximate near-duplicate detection using Jaccard similarity on token sets."""
        near = []
        texts = [c.get("content", "") for c in chunks]

        # Only run on small collections to avoid O(n^2) explosion
        if len(texts) > 500:
            return []

        def _shingles(text: str, k: int = 3) -> set:
            words = text.lower().split()
            return set(" ".join(words[i:i+k]) for i in range(len(words) - k + 1))

        shingles = [_shingles(t) for t in texts]
        for i in range(len(chunks)):
            for j in range(i + 1, len(chunks)):
                a, b = shingles[i], shingles[j]
                if not a or not b:
                    continue
                jacc = len(a & b) / len(a | b)
                if jacc >= threshold:
                    near.append({
                        "chunk_a":    chunks[i]["chunk_id"],
                        "chunk_b":    chunks[j]["chunk_id"],
                        "similarity": round(jacc, 3),
                    })
        return near[:50]  # cap output

    async def delete_chunk(self, chunk_id: str, collection_id: str) -> None:
        try:
            # Remove from ChromaDB
<<<<<<< HEAD
            import asyncio
            from rag.collection_manager import collection_manager, _chroma_client_async
            coll = await collection_manager.get(collection_id)
            if coll:
                client = await _chroma_client_async()
                _cname = coll["chroma_name"]
                _cid   = chunk_id

                def _chroma_del():
                    col = client.get_or_create_collection(name=_cname)
                    col.delete(ids=[_cid])

                await asyncio.to_thread(_chroma_del)
=======
            from rag.collection_manager import collection_manager
            coll = await collection_manager.get(collection_id)
            if coll:
                from rag.collection_manager import _chroma_client
                client = _chroma_client()
                col    = client.get_or_create_collection(name=coll["chroma_name"])
                col.delete(ids=[chunk_id])
>>>>>>> origin/main
        except Exception as exc:
            logger.warning(f"ChromaDB chunk delete: {exc}")

        async with get_connection() as db:
            await db.execute("DELETE FROM rag_chunks WHERE chunk_id = ?", (chunk_id,))
            await db.execute(
                "UPDATE rag_collections SET chunk_count = MAX(0, chunk_count - 1) WHERE collection_id = ?",
                (collection_id,),
            )
            await db.commit()

    async def fix_empty_chunks(self, collection_id: str) -> int:
        report = await self.analyze_collection(collection_id)
        count  = 0
        for cid in report.get("empty_chunks", []):
            await self.delete_chunk(cid, collection_id)
            count += 1
        return count

    async def fix_duplicates(self, collection_id: str) -> int:
        report = await self.analyze_collection(collection_id)
        count  = 0
        for d in report.get("exact_duplicates", []):
            await self.delete_chunk(d["chunk_id"], collection_id)
            count += 1
        return count


data_quality = DataQualityEngine()
