"""L4 Episodic Memory: task execution episodes stored in SQLite + ChromaDB.

Each episode records what was attempted, how it was executed, what resulted,
and lessons learned — enabling agents to recall similar past experiences.
"""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

<<<<<<< HEAD
from loguru import logger

from config import settings
=======
import chromadb
from loguru import logger

from config import settings, BASE_DIR
>>>>>>> origin/main
from database.init_db import get_connection
from rag.embedding import embedding_model


class EpisodicMemory:
<<<<<<< HEAD
=======
    def __init__(self):
        self._chroma: Optional[chromadb.PersistentClient] = None

>>>>>>> origin/main
    # ------------------------------------------------------------------ #
    # ChromaDB helpers                                                     #
    # ------------------------------------------------------------------ #

<<<<<<< HEAD
    async def _get_collection_async(self):
        """Return the episodic memory collection using the shared process-wide client."""
        from rag.chroma_client import get_chroma_client
        client = await get_chroma_client()
        return await asyncio.to_thread(
            client.get_or_create_collection,
            "episodic_memory",
=======
    def _get_collection(self):
        if self._chroma is None:
            path = BASE_DIR / settings.storage.vectors
            path.mkdir(parents=True, exist_ok=True)
            self._chroma = chromadb.PersistentClient(path=str(path))
        return self._chroma.get_or_create_collection(
            name="episodic_memory",
>>>>>>> origin/main
            metadata={"hnsw:space": "cosine"},
        )

    # ------------------------------------------------------------------ #
    # Write                                                                #
    # ------------------------------------------------------------------ #

    async def store(
        self,
        user_id: int,
        task: str,
        context: dict | str,
        actions: list | str,
        outcome: str,
        outcome_quality: str = "neutral",
        lessons: str = "",
        agent_id: str = "",
        session_id: str = "",
    ) -> str:
        episode_id = str(uuid.uuid4())
        ctx_str = json.dumps(context) if isinstance(context, dict) else str(context)
        act_str = json.dumps(actions) if isinstance(actions, list) else str(actions)
        embed_text = f"Task: {task}\nOutcome: {outcome}\nLessons: {lessons}"

        # ── SQLite ────────────────────────────────────────────────────────
        try:
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO episodic_memories
                       (episode_id, user_id, agent_id, session_id, task,
                        context, actions, outcome, outcome_quality, lessons)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (episode_id, user_id, agent_id, session_id, task,
                     ctx_str, act_str, outcome[:2000], outcome_quality, lessons[:1000]),
                )
                await db.commit()
        except Exception as exc:
            logger.error(f"EpisodicMemory SQLite store error: {exc}")
            return episode_id

        # ── ChromaDB embedding ───────────────────────────────────────────
        try:
            embedding = await embedding_model.embed_one_async(embed_text)
            if embedding:
<<<<<<< HEAD
                collection = await self._get_collection_async()
                await asyncio.to_thread(
                    collection.add,
=======
                collection = self._get_collection()
                collection.add(
>>>>>>> origin/main
                    ids=[episode_id],
                    embeddings=[embedding],
                    documents=[embed_text[:1000]],
                    metadatas=[{
                        "user_id": str(user_id),
                        "agent_id": agent_id,
                        "task_preview": task[:200],
                        "outcome_quality": outcome_quality,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }],
                )
                async with get_connection() as db:
                    await db.execute(
                        "UPDATE episodic_memories SET embedding_id = ? WHERE episode_id = ?",
                        (episode_id, episode_id),
                    )
                    await db.commit()
        except Exception as exc:
            logger.warning(f"EpisodicMemory embedding error (non-fatal): {exc}")

        return episode_id

    # ------------------------------------------------------------------ #
    # Read                                                                 #
    # ------------------------------------------------------------------ #

    async def search_similar(
        self,
        user_id: int,
        task: str,
        top_k: int = 5,
    ) -> list[dict]:
        try:
<<<<<<< HEAD
            collection = await self._get_collection_async()
            count = await asyncio.to_thread(collection.count)
=======
            collection = self._get_collection()
            count = collection.count()
>>>>>>> origin/main
            if count == 0:
                return []

            embedding = await embedding_model.embed_one_async(task)
            if not embedding:
                return []

<<<<<<< HEAD
            results = await asyncio.to_thread(
                collection.query,
=======
            results = collection.query(
>>>>>>> origin/main
                query_embeddings=[embedding],
                n_results=min(top_k, count),
                where={"user_id": str(user_id)},
                include=["documents", "metadatas", "distances"],
            )

            output = []
            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                output.append({
                    "text": doc,
                    "score": round(1.0 - dist, 4),
                    "task_preview": meta.get("task_preview", ""),
                    "outcome_quality": meta.get("outcome_quality", ""),
                    "created_at": meta.get("created_at", ""),
                })
            return output

        except Exception as exc:
            logger.error(f"EpisodicMemory search error: {exc}")
            return []

    async def list_episodes(
        self,
        user_id: int,
        limit: int = 50,
        offset: int = 0,
        outcome_quality: Optional[str] = None,
    ) -> list[dict]:
        async with get_connection() as db:
            if outcome_quality:
                cur = await db.execute(
                    """SELECT episode_id, task, outcome, outcome_quality, lessons,
                              agent_id, session_id, created_at
                       FROM episodic_memories
                       WHERE user_id = ? AND outcome_quality = ?
                       ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                    (user_id, outcome_quality, limit, offset),
                )
            else:
                cur = await db.execute(
                    """SELECT episode_id, task, outcome, outcome_quality, lessons,
                              agent_id, session_id, created_at
                       FROM episodic_memories
                       WHERE user_id = ?
                       ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                    (user_id, limit, offset),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_episode(self, episode_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM episodic_memories WHERE episode_id = ?",
                (episode_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["context"] = json.loads(d["context"])
        except Exception:
            pass
        try:
            d["actions"] = json.loads(d["actions"])
        except Exception:
            pass
        return d

    async def count(self, user_id: int) -> int:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT COUNT(*) AS cnt FROM episodic_memories WHERE user_id = ?",
                (user_id,),
            )
            row = await cur.fetchone()
        return row["cnt"] if row else 0

    async def delete(self, episode_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM episodic_memories WHERE episode_id = ?",
                (episode_id,),
            )
            await db.commit()
        try:
<<<<<<< HEAD
            collection = await self._get_collection_async()
            await asyncio.to_thread(collection.delete, ids=[episode_id])
=======
            collection = self._get_collection()
            collection.delete(ids=[episode_id])
>>>>>>> origin/main
        except Exception:
            pass

    async def stats(self, user_id: int) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT outcome_quality, COUNT(*) AS cnt
                   FROM episodic_memories WHERE user_id = ?
                   GROUP BY outcome_quality""",
                (user_id,),
            )
            rows = await cur.fetchall()
        quality_counts = {r["outcome_quality"]: r["cnt"] for r in rows}
        return {
            "total": sum(quality_counts.values()),
            "by_quality": quality_counts,
        }


episodic_memory = EpisodicMemory()
