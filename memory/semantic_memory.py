"""Semantic memory: store and search agent observations in ChromaDB."""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from loguru import logger

<<<<<<< HEAD
from config import settings
=======
from config import settings, BASE_DIR
>>>>>>> origin/main
from rag.embedding import embedding_model


class SemanticMemory:
<<<<<<< HEAD
    async def _get_collection_async(self, user_id: int):
        """Return a ChromaDB collection using the shared process-wide client."""
        from rag.chroma_client import get_chroma_client
        client = await get_chroma_client()
        name = f"{settings.memory.semantic_collection}_u{user_id}"
        return await asyncio.to_thread(
            client.get_or_create_collection,
            name,
=======
    def __init__(self):
        self._chroma = None

    def _get_collection(self, user_id: int):
        if self._chroma is None:
            import chromadb
            vector_path = BASE_DIR / settings.storage.vectors
            vector_path.mkdir(parents=True, exist_ok=True)
            self._chroma = chromadb.PersistentClient(path=str(vector_path))

        name = f"{settings.memory.semantic_collection}_u{user_id}"
        return self._chroma.get_or_create_collection(
            name=name,
>>>>>>> origin/main
            metadata={"hnsw:space": "cosine"},
        )

    async def store(
        self,
        user_id: int,
        content: str,
        metadata: Optional[dict] = None,
    ) -> str:
        mem_id = str(uuid.uuid4())
        embedding = await embedding_model.embed_one_async(content)
        if not embedding:
            return mem_id

        meta = {
            "user_id": str(user_id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            **(metadata or {}),
        }

        try:
<<<<<<< HEAD
            collection = await self._get_collection_async(user_id)
            await asyncio.to_thread(
                collection.add,
=======
            collection = self._get_collection(user_id)
            collection.add(
>>>>>>> origin/main
                ids=[mem_id],
                embeddings=[embedding],
                documents=[content],
                metadatas=[meta],
            )
        except Exception as e:
            logger.error(f"SemanticMemory store error: {e}")

        return mem_id

    async def search(
        self,
        user_id: int,
        query: str,
        top_k: int = 5,
    ) -> List[dict]:
        try:
<<<<<<< HEAD
            collection = await self._get_collection_async(user_id)
            count = await asyncio.to_thread(collection.count)
=======
            collection = self._get_collection(user_id)
            count = collection.count()
>>>>>>> origin/main
            if count == 0:
                return []

            query_emb = await embedding_model.embed_one_async(query)
            if not query_emb:
                return []

<<<<<<< HEAD
            results = await asyncio.to_thread(
                collection.query,
=======
            results = collection.query(
>>>>>>> origin/main
                query_embeddings=[query_emb],
                n_results=min(top_k, count),
                include=["documents", "metadatas", "distances"],
            )

            output = []
            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                output.append({
                    "content": doc,
                    "score": round(1.0 - dist, 4),
                    "metadata": meta,
                })
            return sorted(output, key=lambda x: x["score"], reverse=True)

        except Exception as e:
            logger.error(f"SemanticMemory search error: {e}")
            return []

    async def delete(self, user_id: int, mem_id: str) -> None:
        try:
<<<<<<< HEAD
            collection = await self._get_collection_async(user_id)
            await asyncio.to_thread(collection.delete, ids=[mem_id])
=======
            collection = self._get_collection(user_id)
            collection.delete(ids=[mem_id])
>>>>>>> origin/main
        except Exception as e:
            logger.warning(f"SemanticMemory delete warning: {e}")


semantic_memory = SemanticMemory()
