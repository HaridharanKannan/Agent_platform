"""RAG Pipeline Manager — CRUD for named retrieval pipelines."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Optional, List

from loguru import logger

from database.init_db import get_connection


CHUNKING_STRATEGIES = ["auto", "fixed", "recursive", "semantic", "markdown", "code", "html", "json"]
RETRIEVAL_METHODS   = ["similarity", "mmr", "hybrid", "parent_child", "multi_query"]
INDEX_STRATEGIES    = ["dense", "bm25", "hybrid"]
RERANKERS           = ["none", "cross_encoder", "bge_reranker", "cohere", "jina"]
TOKENIZERS          = ["whitespace", "tiktoken", "sentencepiece", "huggingface", "bpe", "wordpiece"]

# Well-known ID for the built-in Auto pipeline — always seeded at startup.
AUTO_PIPELINE_ID = "00000000-0000-4000-auto-000000000000"


class PipelineManager:

    # ── CRUD ─────────────────────────────────────────────────────────────

    async def create(
        self,
        name: str,
        description: str = "",
        chunking_strategy: str = "fixed",
        chunking_config: dict | None = None,
        tokenizer: str = "whitespace",
        embedding_model: str = "all-MiniLM-L6-v2",
        embedding_provider: str = "local",
        embedding_config: dict | None = None,
        index_strategy: str = "dense",
        index_config: dict | None = None,
        retrieval_method: str = "similarity",
        retrieval_config: dict | None = None,
        reranker: str = "none",
        reranker_config: dict | None = None,
        metadata_config: dict | None = None,
        owner_id: int = 1,
    ) -> dict:
        pid = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        chunking_config  = chunking_config  or {"chunk_size": 512, "chunk_overlap": 64}
        embedding_config = embedding_config or {}
        index_config     = index_config     or {}
        retrieval_config = retrieval_config or {"top_k": 5}
        reranker_config  = reranker_config  or {}
        metadata_config  = metadata_config  or {}

        async with get_connection() as db:
            await db.execute(
                """INSERT INTO rag_pipelines
                   (pipeline_id, name, description, chunking_strategy, chunking_config,
                    tokenizer, embedding_model, embedding_provider, embedding_config,
                    index_strategy, index_config, retrieval_method, retrieval_config,
                    reranker, reranker_config, metadata_config, owner_id, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (pid, name, description, chunking_strategy, json.dumps(chunking_config),
                 tokenizer, embedding_model, embedding_provider, json.dumps(embedding_config),
                 index_strategy, json.dumps(index_config), retrieval_method,
                 json.dumps(retrieval_config), reranker, json.dumps(reranker_config),
                 json.dumps(metadata_config), owner_id, now, now),
            )
            await db.commit()
        logger.info(f"Pipeline created: {name} ({pid})")
        return await self.get(pid)

    async def get(self, pipeline_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM rag_pipelines WHERE pipeline_id = ?", (pipeline_id,)
            )
            row = await cur.fetchone()
        return self._deserialise(dict(row)) if row else None

    async def list(self, owner_id: int | None = None) -> List[dict]:
        async with get_connection() as db:
            if owner_id is not None:
<<<<<<< HEAD
                # Show: pipelines owned by this user, admin-owned pipelines (owner_id=1),
                # and unowned pipelines.  Pipelines are shared platform resources.
                cur = await db.execute(
                    "SELECT * FROM rag_pipelines"
                    " WHERE owner_id=? OR owner_id=1 OR owner_id IS NULL"
                    " ORDER BY created_at DESC",
=======
                cur = await db.execute(
                    "SELECT * FROM rag_pipelines WHERE owner_id=? OR owner_id IS NULL ORDER BY created_at DESC",
>>>>>>> origin/main
                    (owner_id,),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM rag_pipelines ORDER BY created_at DESC"
                )
            rows = await cur.fetchall()
        return [self._deserialise(dict(r)) for r in rows]

    async def update(self, pipeline_id: str, **kwargs) -> Optional[dict]:
        if not await self.get(pipeline_id):
            return None
        json_fields = {
            "chunking_config", "embedding_config", "index_config",
            "retrieval_config", "reranker_config", "metadata_config",
        }
        fields, values = [], []
        for k, v in kwargs.items():
            if k in json_fields and isinstance(v, dict):
                v = json.dumps(v)
            fields.append(f"{k} = ?")
            values.append(v)
        fields.append("updated_at = ?")
        values.extend([datetime.utcnow().isoformat(), pipeline_id])
        async with get_connection() as db:
            await db.execute(
                f"UPDATE rag_pipelines SET {', '.join(fields)} WHERE pipeline_id = ?",
                values,
            )
            await db.commit()
        return await self.get(pipeline_id)

    async def delete(self, pipeline_id: str) -> None:
        async with get_connection() as db:
            await db.execute("DELETE FROM rag_pipelines WHERE pipeline_id = ?", (pipeline_id,))
            await db.commit()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _deserialise(self, row: dict) -> dict:
        for field in (
            "chunking_config", "embedding_config", "index_config",
            "retrieval_config", "reranker_config", "metadata_config",
        ):
            if field in row and isinstance(row[field], str):
                try:
                    row[field] = json.loads(row[field])
                except Exception:
                    row[field] = {}
        return row

    async def get_stats(self) -> dict:
        async with get_connection() as db:
            cur = await db.execute("SELECT COUNT(*) as n FROM rag_pipelines WHERE is_active=1")
            row = await cur.fetchone()
        return {"total_pipelines": row["n"] if row else 0}

    async def seed_auto_pipeline(self) -> None:
        """
        Ensure the built-in 'Auto' pipeline always exists in the DB.

        The Auto pipeline uses chunking_strategy='auto', which tells ingest_file()
        to pick the best strategy per file type automatically:
          .md → markdown   .html → html   .json/.ndjson → json
          .py/.js/… → code   everything else → recursive

        Safe to call on every startup — uses INSERT OR IGNORE.
        """
        now = datetime.utcnow().isoformat()
        async with get_connection() as db:
            await db.execute(
                """INSERT OR IGNORE INTO rag_pipelines
                   (pipeline_id, name, description, chunking_strategy, chunking_config,
                    tokenizer, embedding_model, embedding_provider, embedding_config,
                    index_strategy, index_config, retrieval_method, retrieval_config,
                    reranker, reranker_config, metadata_config, owner_id, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    AUTO_PIPELINE_ID,
                    "Auto",
                    "Automatically selects chunking strategy based on file type. "
                    "Works with text, markdown, HTML, JSON, code, PDFs, images, and more.",
                    "auto",
                    json.dumps({"chunk_size": 512, "chunk_overlap": 64}),
                    "whitespace",
                    "all-MiniLM-L6-v2",
                    "local",
                    json.dumps({}),
                    "dense",
                    json.dumps({}),
                    "similarity",
                    json.dumps({"top_k": 5}),
                    "none",
                    json.dumps({}),
                    json.dumps({}),
                    1,   # admin user (always exists after seed_users)
                    now, now,
                ),
            )
            await db.commit()
        logger.info(f"Auto pipeline ready ({AUTO_PIPELINE_ID[:8]}…)")


pipeline_manager = PipelineManager()
