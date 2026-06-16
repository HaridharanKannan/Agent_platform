"""ChromaDB retrieval for RAG."""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
from typing import List

from loguru import logger

<<<<<<< HEAD
from config import settings
=======
from config import settings, BASE_DIR
>>>>>>> origin/main
from rag.embedding import embedding_model


class Retriever:
<<<<<<< HEAD
    async def _get_collection_async(self, workspace: str = "default"):
        """Return a ChromaDB collection using the shared process-wide client."""
        from rag.chroma_client import get_chroma_client
        try:
            client = await get_chroma_client()
            collection_name = f"{settings.rag.collection_name}_{workspace}"
            return await asyncio.to_thread(
                client.get_or_create_collection,
                collection_name,
=======
    def __init__(self):
        self._chroma = None

    def _get_collection(self, workspace: str = "default"):
        if self._chroma is None:
            import chromadb
            vector_path = BASE_DIR / settings.storage.vectors
            vector_path.mkdir(parents=True, exist_ok=True)
            self._chroma = chromadb.PersistentClient(path=str(vector_path))

        collection_name = f"{settings.rag.collection_name}_{workspace}"
        try:
            return self._chroma.get_or_create_collection(
                name=collection_name,
>>>>>>> origin/main
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as e:
            logger.error(f"ChromaDB collection error: {e}")
            return None

    async def search(
        self,
        query: str,
        top_k: int | None = None,
        workspace: str = "default",
    ) -> List[dict]:
        top_k = top_k or settings.rag.top_k

        try:
<<<<<<< HEAD
            collection = await self._get_collection_async(workspace)
            if collection is None:
                return []

            count = await asyncio.to_thread(collection.count)
=======
            collection = self._get_collection(workspace)
            if collection is None:
                return []

            count = collection.count()
>>>>>>> origin/main
            if count == 0:
                return []

            query_embedding = await embedding_model.embed_one_async(query)
            if not query_embedding:
                return []

<<<<<<< HEAD
            _tk = top_k
            _qe = query_embedding
            results = await asyncio.to_thread(
                collection.query,
                query_embeddings=[_qe],
                n_results=min(_tk, count),
=======
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, count),
>>>>>>> origin/main
                include=["documents", "metadatas", "distances"],
            )

            output = []
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            dists = results.get("distances", [[]])[0]

            for doc, meta, dist in zip(docs, metas, dists):
                # Cosine distance → similarity score
                score = 1.0 - dist
                output.append({
                    "content": doc,
                    "source": meta.get("source", "unknown"),
                    "doc_id": meta.get("doc_id", ""),
                    "chunk_index": meta.get("chunk_index", 0),
                    "score": round(score, 4),
                })

            # Sort by score descending
            output.sort(key=lambda x: x["score"], reverse=True)
            return output

        except Exception as e:
            logger.error(f"Retrieval error: {e}")
            return []

    async def search_unified(
        self,
        query: str,
        top_k: int | None = None,
        workspace: str = "default",
    ) -> List[dict]:
        """Search all RAG Studio collections and return merged results.

        All callers (researcher, doc_agent, memory, workflows, documents UI)
        use this so they automatically benefit from each collection's configured
        pipeline (hybrid BM25+dense, reranking, custom embedding model, etc.).
        Add documents via RAG Studio → Collections to make them searchable here.
        """
        import asyncio as _aio
        top_k = top_k or settings.rag.top_k

        try:
            from rag.collection_manager import collection_manager
            all_colls = await collection_manager.list()
            if not all_colls:
                return []

            async def _one(coll: dict) -> List[dict]:
                try:
                    return await collection_manager.search(
                        coll["collection_id"], query, top_k=top_k
                    ) or []
                except Exception:
                    return []

            nested = await _aio.gather(*[_one(c) for c in all_colls])
            merged: List[dict] = []
            seen: set = set()
            for batch in nested:
                for r in batch:
                    key = (r.get("content") or "")[:120]
                    if key and key not in seen:
                        seen.add(key)
                        meta = r.get("metadata") or {}
                        merged.append({
                            "content":     r.get("content", ""),
                            "source":      r.get("source") or meta.get("source", "unknown"),
                            "score":       float(r.get("score", 0.0)),
                            "doc_id":      r.get("doc_id") or meta.get("doc_id", ""),
                            "chunk_index": r.get("chunk_index") or meta.get("chunk_index", 0),
                        })
            merged.sort(key=lambda x: x["score"], reverse=True)
            logger.info(
                f"search_unified: {len(merged)} results from "
                f"{len(all_colls)} RAG Studio collection(s)"
            )
            return merged[:top_k]

        except Exception as exc:
            logger.warning(f"search_unified error: {exc}")
            return []

    async def list_documents(self, workspace: str = "default") -> List[dict]:
        try:
<<<<<<< HEAD
            collection = await self._get_collection_async(workspace)
            if collection is None:
                return []
            all_meta = await asyncio.to_thread(collection.get, include=["metadatas"])
=======
            collection = self._get_collection(workspace)
            if collection is None:
                return []
            all_meta = collection.get(include=["metadatas"])
>>>>>>> origin/main
            seen: dict[str, dict] = {}
            for meta in all_meta.get("metadatas", []):
                doc_id = meta.get("doc_id", "")
                if doc_id and doc_id not in seen:
                    seen[doc_id] = {
                        "doc_id": doc_id,
                        "source": meta.get("source", ""),
                        "workspace": meta.get("workspace", ""),
                    }
            return list(seen.values())
        except Exception as e:
            logger.error(f"List documents error: {e}")
            return []


retriever = Retriever()
