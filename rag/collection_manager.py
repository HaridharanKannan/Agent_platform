"""Collection Manager — ChromaDB + BM25 collections bound to RAG pipelines."""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
import hashlib
import json
import re
import tempfile
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from loguru import logger

from config import BASE_DIR, settings
from database.init_db import get_connection
from rag.chunking_engine import chunking_engine
from rag.embedding_registry import embedding_registry


# ── Pre-embedding text cleaner ────────────────────────────────────────────────

def _clean_chunk(text: str) -> str:
    """Normalize a chunk before embedding.

    Removes control characters (keeping newlines/tabs), normalizes unicode,
    collapses excessive whitespace, and strips leading/trailing whitespace.
    Returns an empty string if the result is too short to be useful.
    """
    if not text:
        return ""
    # Unicode NFC normalization
    text = unicodedata.normalize("NFC", text)
    # Strip null bytes and other control characters (except \t and \n)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Collapse 3+ consecutive newlines → 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Collapse multiple spaces/tabs on a single line → single space
    text = re.sub(r"[ \t]{2,}", " ", text)
    # Strip leading/trailing whitespace per line, then overall
    lines = [l.strip() for l in text.splitlines()]
    text = "\n".join(lines).strip()
    return text


def _filter_clean_chunks(chunks: list[str], min_chars: int = 20) -> list[str]:
    """Clean each chunk and drop ones that are too short after cleaning."""
    cleaned = []
    for raw in chunks:
        c = _clean_chunk(raw)
        if len(c) >= min_chars:
            cleaned.append(c)
    return cleaned


<<<<<<< HEAD
from rag.chroma_client import get_chroma_client

# Alias kept for backwards-compat with rag_studio.py and any other callers.
_chroma_client_async = get_chroma_client
=======
def _chroma_client():
    import chromadb
    p = BASE_DIR / settings.storage.vectors
    p.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(p))
>>>>>>> origin/main


# ── File parsers ─────────────────────────────────────────────────────────────

def _parse(path: Path) -> str:
    ext = path.suffix.lower()
    try:
        if ext in (".txt", ".md", ".csv"):
            return path.read_text(encoding="utf-8", errors="replace")
        if ext == ".pdf":
            try:
                import pdfplumber
                with pdfplumber.open(str(path)) as pdf:
                    return "\n\n".join(p.extract_text() or "" for p in pdf.pages)
            except ImportError:
                import pypdf
                r = pypdf.PdfReader(str(path))
                return "\n\n".join(pg.extract_text() or "" for pg in r.pages)
        if ext == ".docx":
            import docx
            d = docx.Document(str(path))
            return "\n\n".join(p.text for p in d.paragraphs if p.text.strip())
        if ext == ".pptx":
            from pptx import Presentation
            prs = Presentation(str(path))
            parts = []
            for sl in prs.slides:
                for sh in sl.shapes:
                    if hasattr(sh, "text") and sh.text.strip():
                        parts.append(sh.text)
            return "\n\n".join(parts)
        if ext in (".xlsx", ".xls"):
            import openpyxl
            wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
            rows = []
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    rows.append("\t".join(str(c) if c is not None else "" for c in row))
            return "\n".join(rows)
        if ext in (".html", ".htm"):
            from rag.html_doc_parser import parse_html_to_text
            return parse_html_to_text(path)
        if ext == ".json":
            return path.read_text(encoding="utf-8", errors="replace")
        if ext == ".ndjson":
            import json as _json
            lines = []
            for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    lines.append(_json.dumps(_json.loads(raw)))
                except Exception:
                    lines.append(raw)
            return "\n".join(lines)
    except Exception as exc:
        logger.error(f"Parse error {path}: {exc}")
    return ""


SUPPORTED = {".txt", ".md", ".pdf", ".docx", ".pptx", ".xlsx", ".xls",
             ".csv", ".html", ".htm", ".json", ".ndjson",
             ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif"}

# Maps file extension → best chunking strategy for the Auto pipeline.
_AUTO_STRATEGY: dict[str, str] = {
    ".md":    "markdown",
    ".html":  "html",  ".htm":   "html",
    ".json":  "json",  ".ndjson":"json",
    ".py":    "code",  ".js":    "code",  ".ts":   "code",
    ".cpp":   "code",  ".c":     "code",  ".java": "code",
    ".go":    "code",  ".rs":    "code",  ".cs":   "code",
}

# Fallback pipeline config used when a collection's pipeline has been deleted.
_FALLBACK_PIPELINE: dict = {
    "pipeline_id":       "fallback",
    "chunking_strategy": "auto",
    "chunking_config":   {"chunk_size": 512, "chunk_overlap": 64},
    "embedding_model":   "all-MiniLM-L6-v2",
    "embedding_provider":"local",
    "embedding_config":  {},
    "retrieval_method":  "similarity",
    "retrieval_config":  {"top_k": 5},
}


class CollectionManager:

    # ── Collection CRUD ──────────────────────────────────────────────────

    async def create(
        self,
        name: str,
        pipeline_id: str,
        description: str = "",
        owner_id: int = 1,
        access_level: str = "private",
    ) -> dict:
        cid        = str(uuid.uuid4())
        chroma_name = f"rag_{cid.replace('-', '')[:20]}"
        now        = datetime.utcnow().isoformat()

        # Create ChromaDB collection
<<<<<<< HEAD
        client = await _chroma_client_async()
        _cname = chroma_name
        await asyncio.to_thread(
            client.get_or_create_collection,
            _cname,
=======
        client = _chroma_client()
        client.get_or_create_collection(
            name=chroma_name,
>>>>>>> origin/main
            metadata={"hnsw:space": "cosine"},
        )

        async with get_connection() as db:
            await db.execute(
                """INSERT INTO rag_collections
                   (collection_id, name, description, pipeline_id, chroma_name,
                    owner_id, access_level, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (cid, name, description, pipeline_id, chroma_name,
                 owner_id, access_level, now, now),
            )
            await db.commit()
        return await self.get(cid)

    async def get(self, collection_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT rc.*,
                          rp.embedding_model    AS pipeline_embedding_model,
                          rp.embedding_provider AS pipeline_embedding_provider,
                          rp.embedding_config   AS pipeline_embedding_config
                   FROM rag_collections rc
                   LEFT JOIN rag_pipelines rp ON rp.pipeline_id = rc.pipeline_id
                   WHERE rc.collection_id = ?""",
                (collection_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)

        # index_embedding_model / _provider are written at actual index time and
        # are the authoritative source for retrieval.  For collections indexed
        # before this column existed (empty string), fall back to the current
        # pipeline config so old collections keep working.
        if not d.get("index_embedding_model"):
            d["index_embedding_model"]    = d.get("pipeline_embedding_model") or "all-MiniLM-L6-v2"
            d["index_embedding_provider"] = d.get("pipeline_embedding_provider") or "local"
            d["index_task_prefix"]        = ""

        # Parse the pipeline embedding config JSON for callers that need it
        raw_cfg = d.get("pipeline_embedding_config")
        if isinstance(raw_cfg, str):
            try:
                d["index_embedding_config"] = json.loads(raw_cfg)
            except Exception:
                d["index_embedding_config"] = {}
        elif isinstance(raw_cfg, dict):
            d["index_embedding_config"] = raw_cfg
        else:
            d["index_embedding_config"] = {}
        return d

<<<<<<< HEAD
    async def list(
        self,
        owner_id: int | None = None,
        role: str = "viewer",
        agent_id: str | None = None,
    ) -> List[dict]:
        """Return collections visible to the caller.

        Admin/super_admin: all collections.
        Everyone else: own + admin-owned + public/internal + explicitly granted.
        agent_id: when set, also includes collections granted to that agent.
        """
=======
    async def list(self, owner_id: int | None = None) -> List[dict]:
        # Live counts from rag_collection_docs + pipeline embedding info.
>>>>>>> origin/main
        sql = """
            SELECT rc.*,
                   COALESCE(live.doc_count,   0) AS document_count,
                   COALESCE(live.chunk_sum,   0) AS chunk_count,
                   rp.name                       AS pipeline_name,
                   rp.embedding_model            AS embedding_model,
                   rp.embedding_provider         AS embedding_provider,
                   COALESCE(rem.dimensions, 0)   AS embedding_dimensions
            FROM   rag_collections rc
            LEFT JOIN (
                SELECT collection_id,
                       COUNT(*)         AS doc_count,
                       SUM(chunk_count) AS chunk_sum
                FROM   rag_collection_docs
                GROUP  BY collection_id
            ) live ON live.collection_id = rc.collection_id
            LEFT JOIN rag_pipelines rp ON rp.pipeline_id = rc.pipeline_id
            LEFT JOIN rag_embedding_models rem
                   ON rem.model_name = rp.embedding_model
                   OR rem.name       = rp.embedding_model
            {where}
            ORDER  BY rc.created_at DESC
        """
        async with get_connection() as db:
<<<<<<< HEAD
            is_admin = role in ("admin", "super_admin")
            if is_admin or owner_id is None:
                cur = await db.execute(sql.format(where=""))
            else:
                # Build list of explicitly granted collection_ids for this user/agent
                granted: set[str] = set()
                if owner_id:
                    gc = await db.execute(
                        "SELECT collection_id FROM collection_access WHERE target_type='user' AND target_id=?",
                        (str(owner_id),),
                    )
                    for row in await gc.fetchall():
                        granted.add(row["collection_id"])
                if agent_id:
                    gc = await db.execute(
                        "SELECT collection_id FROM collection_access WHERE target_type='agent' AND target_id=?",
                        (agent_id,),
                    )
                    for row in await gc.fetchall():
                        granted.add(row["collection_id"])

                # If there are explicit grants, include them
                if granted:
                    placeholders = ",".join("?" * len(granted))
                    where_clause = (
                        f"WHERE (rc.owner_id = ? "
                        f"OR rc.owner_id = 1 "
                        f"OR rc.owner_id IS NULL "
                        f"OR rc.access_level IN ('public', 'internal') "
                        f"OR rc.collection_id IN ({placeholders}))"
                    )
                    cur = await db.execute(
                        sql.format(where=where_clause),
                        (owner_id, *granted),
                    )
                else:
                    cur = await db.execute(
                        sql.format(where=(
                            "WHERE (rc.owner_id = ? "
                            "OR rc.owner_id = 1 "
                            "OR rc.owner_id IS NULL "
                            "OR rc.access_level IN ('public', 'internal'))"
                        )),
                        (owner_id,),
                    )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ── Collection Access Control ─────────────────────────────────────────

    async def list_access(self, collection_id: str) -> list[dict]:
        """Return all access grants for a collection."""
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT ca.*, u.username as granted_by_name
                   FROM collection_access ca
                   LEFT JOIN users u ON u.id = ca.granted_by
                   WHERE ca.collection_id = ?
                   ORDER BY ca.created_at""",
                (collection_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def grant_access(
        self,
        collection_id: str,
        target_type: str,
        target_id: str,
        granted_by: int,
    ) -> bool:
        """Grant access to a collection for a user or agent. Returns True if new."""
        try:
            async with get_connection() as db:
                await db.execute(
                    """INSERT OR IGNORE INTO collection_access
                       (collection_id, target_type, target_id, granted_by)
                       VALUES (?, ?, ?, ?)""",
                    (collection_id, target_type, target_id, granted_by),
                )
                await db.commit()
            return True
        except Exception as exc:
            logger.warning(f"grant_access: {exc}")
            return False

    async def revoke_access(
        self,
        collection_id: str,
        target_type: str,
        target_id: str,
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM collection_access WHERE collection_id=? AND target_type=? AND target_id=?",
                (collection_id, target_type, target_id),
            )
            await db.commit()
=======
            if owner_id is not None:
                cur = await db.execute(
                    sql.format(where="WHERE rc.owner_id = ?"), (owner_id,)
                )
            else:
                cur = await db.execute(sql.format(where=""))
            rows = await cur.fetchall()
        return [dict(r) for r in rows]
>>>>>>> origin/main

    async def delete(self, collection_id: str) -> None:
        coll = await self.get(collection_id)
        if coll:
            try:
<<<<<<< HEAD
                client = await _chroma_client_async()
                _cname = coll["chroma_name"]
                await asyncio.to_thread(client.delete_collection, _cname)
=======
                client = _chroma_client()
                client.delete_collection(coll["chroma_name"])
>>>>>>> origin/main
            except Exception as exc:
                logger.warning(f"ChromaDB delete: {exc}")
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM rag_chunks WHERE collection_id = ?", (collection_id,)
            )
            await db.execute(
                "DELETE FROM rag_collection_docs WHERE collection_id = ?", (collection_id,)
            )
            await db.execute(
                "DELETE FROM rag_collections WHERE collection_id = ?", (collection_id,)
            )
            await db.commit()

    # ── Document ingestion ───────────────────────────────────────────────

    async def ingest_file(
        self,
        collection_id: str,
        file_path: Path,
        filename: str,
        user_id: int = 1,
        extra_metadata: dict | None = None,
    ) -> dict:
        coll = await self.get(collection_id)
        if not coll:
            return {"success": False, "error": "Collection not found"}

        if file_path.suffix.lower() not in SUPPORTED:
            return {"success": False, "error": f"Unsupported type: {file_path.suffix}"}

        # Load pipeline config — fall back to built-in defaults if the
        # collection's pipeline was deleted or was never assigned.
        from rag.pipeline_manager import pipeline_manager
        pipeline = await pipeline_manager.get(coll["pipeline_id"])
        if not pipeline:
            logger.warning(
                f"Pipeline '{coll['pipeline_id'][:8]}' not found for collection "
                f"'{coll['name']}' — using Auto fallback."
            )
            pipeline = _FALLBACK_PIPELINE

        # ── Resolve vision model from config ─────────────────────────────────
        from config import settings as _s
        _vision_model = getattr(getattr(_s, "rag", None), "vision_model", None) or "llava"

        from rag.image_processor import (
            SUPPORTED_IMAGE_EXTS, RICH_DOC_EXTS,
            describe_image as _describe_img,
            parse_document_rich as _parse_rich,
        )
        _ext = file_path.suffix.lower()

        if _ext in SUPPORTED_IMAGE_EXTS:
            # ── Standalone image file ─────────────────────────────────────
            description, thumbnail_b64 = await _describe_img(
                file_path, vision_model=_vision_model
            )
            chunks     = [_clean_chunk(description)] if description else []
            if not chunks or not chunks[0]:
                return {"success": False, "error": "No usable image description"}
            image_meta = {
                "has_image":    "true",
                "image_b64":    thumbnail_b64,
                "image_format": _ext.lstrip("."),
            }

        elif _ext in RICH_DOC_EXTS:
            # ── Document with embedded images / tables / annotations ──────
            text = await _parse_rich(file_path, vision_model=_vision_model)
            if not text.strip():
                return {"success": False, "error": "No content extracted"}
            _strategy = pipeline["chunking_strategy"]
            if _strategy == "auto":
                _strategy = _AUTO_STRATEGY.get(_ext, "recursive")
            raw_chunks = chunking_engine.chunk(text, _strategy, pipeline["chunking_config"])
            chunks = _filter_clean_chunks(raw_chunks)
            if not chunks:
                return {"success": False, "error": "No chunks produced after cleaning"}
            image_meta = {"has_embedded_media": "true"}

        else:
            # ── Plain text document ───────────────────────────────────────
            text = _parse(file_path)
            if not text.strip():
                return {"success": False, "error": "No text extracted"}
            _strategy = pipeline["chunking_strategy"]
            if _strategy == "auto":
                _strategy = _AUTO_STRATEGY.get(_ext, "recursive")
            raw_chunks = chunking_engine.chunk(text, _strategy, pipeline["chunking_config"])
            chunks = _filter_clean_chunks(raw_chunks)
            if not chunks:
                return {"success": False, "error": "No chunks produced after cleaning"}
            image_meta = {}

        _em_model    = pipeline["embedding_model"]
        _em_provider = pipeline.get("embedding_provider", "local")
        _em_prefix   = embedding_registry._task_prefix(_em_model, "document")
        logger.info(
            f"embedding '{filename}' — model='{_em_model}' provider='{_em_provider}' "
            f"prefix='{_em_prefix or 'none'}' chunks={len(chunks)}"
        )
        # ── Embed chunks ─────────────────────────────────────────────────────
        cfg = pipeline.get("embedding_config") or {}
        embeddings = await embedding_registry.embed(
            chunks,
            _em_model,
            _em_provider,
            cfg,
            task="document",
        )

        doc_id = str(uuid.uuid4())
        now    = datetime.utcnow().isoformat()

<<<<<<< HEAD
=======
        # Store in ChromaDB
        client     = _chroma_client()
        collection = client.get_or_create_collection(
            name=coll["chroma_name"],
            metadata={"hnsw:space": "cosine"},
        )

        # Remove stale chunks for this doc
        try:
            old = collection.get(where={"doc_id": doc_id})
            if old["ids"]:
                collection.delete(ids=old["ids"])
        except Exception:
            pass

>>>>>>> origin/main
        chunk_ids  = [f"{doc_id}_{i}" for i in range(len(chunks))]
        metadatas  = [
            {
                "doc_id": doc_id, "collection_id": collection_id,
                "filename": filename, "chunk_index": i,
                **image_meta,
                **(extra_metadata or {}),
            }
            for i in range(len(chunks))
        ]
<<<<<<< HEAD

        # Store in ChromaDB — run sync chroma calls off the event loop
        client     = await _chroma_client_async()
        _cname     = coll["chroma_name"]
        _doc_id    = doc_id
        _chunk_ids = chunk_ids
        _chunks    = chunks
        _embeddings = embeddings
        _metas     = metadatas

        def _chroma_store():
            col = client.get_or_create_collection(
                name=_cname, metadata={"hnsw:space": "cosine"}
            )
            try:
                old = col.get(where={"doc_id": _doc_id})
                if old["ids"]:
                    col.delete(ids=old["ids"])
            except Exception:
                pass
            col.add(ids=_chunk_ids, embeddings=_embeddings,
                    documents=_chunks, metadatas=_metas)

        await asyncio.to_thread(_chroma_store)
=======
        collection.add(ids=chunk_ids, embeddings=embeddings,
                        documents=chunks, metadatas=metadatas)
>>>>>>> origin/main

        # Persist chunks to SQLite (needed for BM25)
        total_tokens = 0
        async with get_connection() as db:
            for i, (chunk_text, chunk_id) in enumerate(zip(chunks, chunk_ids)):
                h       = hashlib.md5(chunk_text.encode()).hexdigest()
                tokens  = max(1, len(chunk_text) // 4)
                total_tokens += tokens
                await db.execute(
                    """INSERT OR IGNORE INTO rag_chunks
                       (chunk_id, doc_id, collection_id, chunk_index, content,
                        content_hash, token_count, created_at)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (chunk_id, doc_id, collection_id, i, chunk_text, h, tokens, now),
                )
            await db.execute(
                """INSERT INTO rag_collection_docs
                   (doc_id, collection_id, filename, file_type, file_size,
                    chunk_count, token_count, user_id, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (doc_id, collection_id, filename, file_path.suffix.lower(),
                 file_path.stat().st_size, len(chunks), total_tokens, user_id, now, now),
            )
            await db.execute(
                """UPDATE rag_collections SET
                   document_count         = document_count + 1,
                   chunk_count            = chunk_count    + ?,
                   total_tokens           = total_tokens   + ?,
                   index_embedding_model    = ?,
                   index_embedding_provider = ?,
                   index_task_prefix        = ?,
                   updated_at             = ?
                   WHERE collection_id = ?""",
                (len(chunks), total_tokens,
                 _em_model, _em_provider, _em_prefix,
                 now, collection_id),
            )
            await db.commit()

        return {
            "success": True, "doc_id": doc_id,
            "chunks": len(chunks), "tokens": total_tokens,
        }

    async def list_documents(self, collection_id: str) -> List[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM rag_collection_docs WHERE collection_id = ? ORDER BY created_at DESC",
                (collection_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

<<<<<<< HEAD
    async def list_chunks(self, doc_id: str, limit: int = 500) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT chunk_id, doc_id, collection_id, chunk_index,
                          content, token_count, created_at
                   FROM rag_chunks
                   WHERE doc_id = ?
                   ORDER BY chunk_index ASC
                   LIMIT ?""",
                (doc_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def export_chunks_markdown(self, doc_id: str) -> str:
        """Return a Markdown-formatted string of all chunks for a document."""
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT filename, file_type FROM rag_collection_docs WHERE doc_id = ?",
                (doc_id,),
            )
            doc_row = await cur.fetchone()
        doc_name = dict(doc_row)["filename"] if doc_row else doc_id

        chunks = await self.list_chunks(doc_id, limit=5000)
        lines = [
            f"# Chunk Inspection: {doc_name}",
            f"",
            f"**Document ID:** `{doc_id}`  ",
            f"**Total chunks:** {len(chunks)}",
            f"",
            "---",
            "",
        ]
        for ch in chunks:
            lines += [
                f"## Chunk {ch['chunk_index'] + 1}  (tokens: {ch.get('token_count', '?')})",
                f"",
                "```",
                ch["content"],
                "```",
                "",
            ]
        return "\n".join(lines)

=======
>>>>>>> origin/main
    async def delete_document(self, collection_id: str, doc_id: str) -> None:
        coll = await self.get(collection_id)
        if coll:
            try:
<<<<<<< HEAD
                client = await _chroma_client_async()
                _cname = coll["chroma_name"]
                _did   = doc_id

                def _chroma_del():
                    col = client.get_or_create_collection(name=_cname)
                    old = col.get(where={"doc_id": _did})
                    if old["ids"]:
                        col.delete(ids=old["ids"])

                await asyncio.to_thread(_chroma_del)
=======
                client = _chroma_client()
                col    = client.get_or_create_collection(name=coll["chroma_name"])
                old    = col.get(where={"doc_id": doc_id})
                if old["ids"]:
                    col.delete(ids=old["ids"])
>>>>>>> origin/main
            except Exception as exc:
                logger.warning(f"ChromaDB doc delete: {exc}")
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT chunk_count, token_count FROM rag_collection_docs WHERE doc_id=?",
                (doc_id,),
            )
            row = await cur.fetchone()
            if row:
                await db.execute(
                    """UPDATE rag_collections SET
                       document_count = MAX(0, document_count - 1),
                       chunk_count    = MAX(0, chunk_count - ?),
                       total_tokens   = MAX(0, total_tokens - ?)
                       WHERE collection_id = ?""",
                    (row["chunk_count"], row["token_count"], collection_id),
                )
            await db.execute(
                "DELETE FROM rag_chunks WHERE doc_id = ?", (doc_id,)
            )
            await db.execute(
                "DELETE FROM rag_collection_docs WHERE doc_id = ?", (doc_id,)
            )
            await db.commit()

    async def rebuild(self, collection_id: str) -> dict:
        """Clear all vectors, chunks, and document records for a collection.

        Resets the collection to an empty state.  Re-index documents afterward
        via 'Index HTML Docs Folder' or by re-uploading files.
        """
        coll = await self.get(collection_id)
        if not coll:
            return {"success": False, "error": "Collection not found"}
        try:
<<<<<<< HEAD
            client = await _chroma_client_async()
            _cname = coll["chroma_name"]

            def _chroma_rebuild():
                try:
                    client.delete_collection(_cname)
                except Exception:
                    pass
                client.get_or_create_collection(name=_cname, metadata={"hnsw:space": "cosine"})

            await asyncio.to_thread(_chroma_rebuild)
=======
            client = _chroma_client()
            try:
                client.delete_collection(coll["chroma_name"])
            except Exception:
                pass
            client.get_or_create_collection(
                name=coll["chroma_name"],
                metadata={"hnsw:space": "cosine"},
            )
>>>>>>> origin/main
            async with get_connection() as db:
                await db.execute(
                    "UPDATE rag_collections SET chunk_count=0, document_count=0, total_tokens=0 "
                    "WHERE collection_id=?",
                    (collection_id,),
                )
                await db.execute(
                    "DELETE FROM rag_chunks WHERE collection_id=?", (collection_id,)
                )
                await db.execute(
                    "DELETE FROM rag_collection_docs WHERE collection_id=?", (collection_id,)
                )
                await db.commit()
            return {"success": True}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    # ── HTML docs folder ingestion ───────────────────────────────────────

    async def ingest_html_docs_folder(
        self,
        collection_id: str,
        docs_root: Path,
        pattern: str = "*.html",
        user_id: int = 1,
        progress_cb=None,
        on_progress=None,
        clear_first: bool = False,
        version_label: str = "",
        notes: str = "",
    ) -> dict:
        """
        Parse a folder of Sphinx-generated HTML files and index every
        API symbol as a chunk in this RAG collection.

        Uses ``rag.api_doc_parser`` (Sphinx API HTML parser) to extract one
        ToolSpec per API symbol and stores ``params_json``, ``signature``,
        ``tool_id``, and ``example_code`` in ChromaDB metadata.

        This enables ``ansa_discover`` and ``ansa_dynamic_call`` to return
        structured results and resolve argument order using only the platform
        RAG collection, without requiring the separate ToolRAGClient.

        Args:
            collection_id: Target RAG collection.
            docs_root:     Folder containing ``.html`` files.
            pattern:       Glob for selecting files (default ``"*.html"``).
            user_id:       Owner user id.
            progress_cb:   Optional sync callable(str) for progress updates.
            clear_first:   Remove all existing HTML chunks first (full version
                           replacement).  Default False updates per-file only.
            version_label: Label for this indexing run, e.g. "ANSA v23.0".
                           When set a version record is written to
                           ``rag_doc_versions`` and marked current.
            notes:         Optional free-text notes stored with the version.
        """
        import json as _json
        from rag.api_doc_parser import parse_html_file as _api_parse
        from rag.html_doc_parser import collect_html_files

        def _progress(msg: str) -> None:
            logger.info(msg)
            if progress_cb:
                progress_cb(msg)

        coll = await self.get(collection_id)
        if not coll:
            return {"success": False, "error": "Collection not found"}

        from rag.pipeline_manager import pipeline_manager
        pipeline = await pipeline_manager.get(coll["pipeline_id"])
        if not pipeline:
            return {"success": False, "error": "Pipeline not found"}

        if not docs_root.exists():
            return {"success": False, "error": f"Docs root not found: {docs_root}"}

        html_files = collect_html_files(docs_root, pattern)

        def _parse_file(p: Path):
            return _api_parse(p)

        def _to_chunks_meta(items, doc_id: str, html_file: Path):
            chunks = [spec._embedding_text() for spec in items]
            metas  = []
            for i, spec in enumerate(items):
                params_list = [
                    {"name": p.name, "type": p.type_hint,
                     "optional": p.optional, "description": p.description}
                    for p in spec.parameters
                ]
                pj = _json.dumps(params_list)
                if len(pj) > 2000:
                    pj = _json.dumps(params_list[:15])
                metas.append({
                    "doc_id":        doc_id,
                    "collection_id": collection_id,
                    "filename":      html_file.name,
                    "source":        html_file.name,
                    "chunk_index":   i,
                    "tool_id":       spec.tool_id,
                    "full_name":     spec.tool_id,
                    "function_name": spec.function_name,
                    "module":        spec.module,
                    "doc_type":      "function",
                    "signature":     spec.ansa_api_signature[:500],
                    "params_json":   pj,
                    "example_code":  spec.example_code[:400],
                })
            return chunks, metas

        if not html_files:
            return {"success": False, "error": f"No files matching '{pattern}' in {docs_root}"}

        # ── Optional full clear ───────────────────────────────────────────────
        if clear_first:
            removed = await self.clear_html_docs(collection_id)
            _progress(f"Cleared {removed} existing HTML documents before re-index")

        cfg        = pipeline.get("embedding_config") or {}
        em_model   = pipeline["embedding_model"]
        em_provider= pipeline.get("embedding_provider", "local")
<<<<<<< HEAD
        chroma_cli = await _chroma_client_async()
        _coll_name = coll["chroma_name"]
        chroma_col = await asyncio.to_thread(
            chroma_cli.get_or_create_collection,
            _coll_name,
            metadata={"hnsw:space": "cosine"},
=======
        chroma_cli = _chroma_client()
        chroma_col = chroma_cli.get_or_create_collection(
            name=coll["chroma_name"], metadata={"hnsw:space": "cosine"}
>>>>>>> origin/main
        )
        now          = datetime.utcnow().isoformat()
        total_docs   = 0
        total_chunks = 0
        total_tokens = 0
        batch_size   = 64

        for html_file in html_files:
            _progress(f"Parsing {html_file.name} ...")
            try:
                items = _parse_file(html_file)
            except Exception as exc:
                logger.warning(f"Skip {html_file.name}: {exc}")
                continue

            if not items:
                continue

            doc_id = str(uuid.uuid4())
            raw_chunks, raw_mds = _to_chunks_meta(items, doc_id, html_file)
            # Clean before embedding; keep mds in sync as lists (not tuples)
            chunks: list[str]  = []
            mds:    list[dict] = []
            for raw_c, raw_m in zip(raw_chunks, raw_mds):
                cleaned = _clean_chunk(raw_c)
                if len(cleaned) >= 20:
                    chunks.append(cleaned)
                    mds.append(raw_m)
            if not chunks:
                logger.debug(f"No usable chunks in {html_file.name} after cleaning, skipping")
                continue

            # Per-file update when not doing a full clear
            if not clear_first:
                try:
<<<<<<< HEAD
                    _fname = html_file.name
                    _col   = chroma_col
                    old    = await asyncio.to_thread(
                        lambda: _col.get(where={"source": _fname})
                    )
                    if old["ids"]:
                        _ids = old["ids"]
                        await asyncio.to_thread(_col.delete, ids=_ids)
=======
                    old = chroma_col.get(where={"source": html_file.name})
                    if old["ids"]:
                        chroma_col.delete(ids=old["ids"])
>>>>>>> origin/main
                except Exception:
                    pass

            # Embed in batches
            all_embeddings: list = []
            for start in range(0, len(chunks), batch_size):
                batch = chunks[start : start + batch_size]
                embs  = await embedding_registry.embed(
                    batch, em_model, em_provider, cfg, task="document"
                )
                all_embeddings.extend(embs)

            chunk_ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
<<<<<<< HEAD
            _cids  = chunk_ids
            _embs  = all_embeddings
            _cks   = chunks
            _mds   = mds
            _col   = chroma_col
            await asyncio.to_thread(
                lambda: _col.add(ids=_cids, embeddings=_embs, documents=_cks, metadatas=_mds)
            )
=======
            chroma_col.add(ids=chunk_ids, embeddings=all_embeddings,
                           documents=chunks, metadatas=mds)
>>>>>>> origin/main

            file_tokens = sum(max(1, len(c) // 4) for c in chunks)
            total_tokens += file_tokens

            async with get_connection() as db:
                for i, (chunk_text_val, cid) in enumerate(zip(chunks, chunk_ids)):
                    h      = hashlib.md5(chunk_text_val.encode()).hexdigest()
                    tokens = max(1, len(chunk_text_val) // 4)
                    await db.execute(
                        """INSERT OR IGNORE INTO rag_chunks
                           (chunk_id, doc_id, collection_id, chunk_index, content,
                            content_hash, token_count, created_at)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        (cid, doc_id, collection_id, i, chunk_text_val, h, tokens, now),
                    )
                await db.execute(
                    """INSERT INTO rag_collection_docs
                       (doc_id, collection_id, filename, file_type, file_size,
                        chunk_count, token_count, user_id, created_at, updated_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (doc_id, collection_id, html_file.name, ".html",
                     html_file.stat().st_size, len(chunks), file_tokens,
                     user_id, now, now),
                )
                _em_prefix_html = embedding_registry._task_prefix(em_model, "document")
                await db.execute(
                    """UPDATE rag_collections SET
                       document_count             = document_count + 1,
                       chunk_count                = chunk_count    + ?,
                       total_tokens               = total_tokens   + ?,
                       index_embedding_model      = ?,
                       index_embedding_provider   = ?,
                       index_task_prefix          = ?,
                       preferred_retrieval_method = 'hybrid',
                       updated_at                 = ?
                       WHERE collection_id = ?""",
                    (len(chunks), file_tokens,
                     em_model, em_provider, _em_prefix_html,
                     now, collection_id),
                )
                await db.commit()

            total_docs   += 1
            total_chunks += len(chunks)
            _progress(f"  {html_file.name}: {len(chunks)} symbols indexed")
            if on_progress:
                try:
                    on_progress(total_docs, len(html_files))
                except Exception:
                    pass

        # ── Record version ────────────────────────────────────────────────────
        if version_label and total_docs > 0:
            await self.record_version(
                collection_id=collection_id,
                version_label=version_label,
                docs_path=str(docs_root),
                pattern=pattern,
                file_count=total_docs,
                chunk_count=total_chunks,
                user_id=user_id,
                notes=notes,
            )
            _progress(f"Version '{version_label}' recorded ({total_docs} files, {total_chunks} chunks)")

        return {
            "success":       True,
            "files":         total_docs,
            "chunks":        total_chunks,
            "tokens":        total_tokens,
            "version_label": version_label,
        }

    # ── Doc version management ───────────────────────────────────────────

    async def record_version(
        self,
        collection_id: str,
        version_label: str,
        docs_path: str,
        pattern: str,
        file_count: int,
        chunk_count: int,
        user_id: int = 1,
        notes: str = "",
    ) -> str:
        """Record a new HTML docs indexing version and mark it current."""
        vid = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        async with get_connection() as db:
            await db.execute(
                "UPDATE rag_doc_versions SET is_current=0 WHERE collection_id=?",
                (collection_id,),
            )
            await db.execute(
                """INSERT INTO rag_doc_versions
                   (version_id, collection_id, version_label, docs_path, pattern,
                    file_count, chunk_count, notes, is_current, indexed_by, indexed_at)
                   VALUES (?,?,?,?,?,?,?,?,1,?,?)""",
                (vid, collection_id, version_label, docs_path, pattern,
                 file_count, chunk_count, notes, user_id, now),
            )
            await db.commit()
        logger.info(f"Version '{version_label}' recorded for collection {collection_id[:8]}")
        return vid

    async def get_current_version(self, collection_id: str) -> dict | None:
        """Return the currently active version record, or None."""
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM rag_doc_versions WHERE collection_id=? AND is_current=1",
                (collection_id,),
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def list_versions(self, collection_id: str) -> list[dict]:
        """Return all version records for a collection, newest first."""
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM rag_doc_versions WHERE collection_id=? ORDER BY indexed_at DESC",
                (collection_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def clear_html_docs(self, collection_id: str) -> int:
        """Remove all HTML-sourced docs and chunks.  Returns document count removed."""
        coll = await self.get(collection_id)
        if not coll:
            return 0

        async with get_connection() as db:
            cur = await db.execute(
                "SELECT doc_id, chunk_count, token_count FROM rag_collection_docs "
                "WHERE collection_id=? AND file_type='.html'",
                (collection_id,),
            )
            html_docs = await cur.fetchall()

        if not html_docs:
            return 0

        doc_ids      = [r["doc_id"] for r in html_docs]
        total_chunks = sum(r["chunk_count"] for r in html_docs)
        total_tokens = sum(r["token_count"] for r in html_docs)

        try:
<<<<<<< HEAD
            chroma_cli = await _chroma_client_async()
            _cname     = coll["chroma_name"]
            chroma_col = await asyncio.to_thread(chroma_cli.get_or_create_collection, _cname)
            for doc_id in doc_ids:
                try:
                    _did = doc_id
                    _col = chroma_col
                    old  = await asyncio.to_thread(lambda: _col.get(where={"doc_id": _did}))
                    if old["ids"]:
                        _ids = old["ids"]
                        await asyncio.to_thread(_col.delete, ids=_ids)
=======
            chroma_cli = _chroma_client()
            chroma_col = chroma_cli.get_or_create_collection(name=coll["chroma_name"])
            for doc_id in doc_ids:
                try:
                    old = chroma_col.get(where={"doc_id": doc_id})
                    if old["ids"]:
                        chroma_col.delete(ids=old["ids"])
>>>>>>> origin/main
                except Exception:
                    pass
        except Exception as exc:
            logger.warning(f"clear_html_docs ChromaDB: {exc}")

        placeholders = ",".join("?" * len(doc_ids))
        async with get_connection() as db:
            await db.execute(
                f"DELETE FROM rag_chunks WHERE doc_id IN ({placeholders})", doc_ids
            )
            await db.execute(
                f"DELETE FROM rag_collection_docs WHERE doc_id IN ({placeholders})", doc_ids
            )
            await db.execute(
                """UPDATE rag_collections SET
                   document_count = MAX(0, document_count - ?),
                   chunk_count    = MAX(0, chunk_count    - ?),
                   total_tokens   = MAX(0, total_tokens   - ?),
                   updated_at     = ?
                   WHERE collection_id = ?""",
                (len(doc_ids), total_chunks, total_tokens,
                 datetime.utcnow().isoformat(), collection_id),
            )
            await db.commit()

        logger.info(
            f"clear_html_docs: removed {len(doc_ids)} docs ({total_chunks} chunks) "
            f"from collection {collection_id[:8]}"
        )
        return len(doc_ids)

    async def get_doc_spec(self, collection_id: str, full_name: str) -> dict | None:
        """Return ChromaDB metadata for an API symbol by full_name / tool_id.

        Used by ansa_dynamic_call for parameter ordering when ToolRAGClient
        is unavailable.
        """
        coll = await self.get(collection_id)
        if not coll:
            return None
        try:
<<<<<<< HEAD
            chroma_cli = await _chroma_client_async()
            _cname = coll["chroma_name"]
            _fname = full_name

            def _get():
                col = chroma_cli.get_or_create_collection(name=_cname)
                return col.get(where={"full_name": {"$eq": _fname}}, include=["metadatas"])

            result = await asyncio.to_thread(_get)
=======
            chroma_cli = _chroma_client()
            chroma_col = chroma_cli.get_or_create_collection(name=coll["chroma_name"])
            result     = chroma_col.get(
                where={"full_name": {"$eq": full_name}},
                include=["metadatas"],
            )
>>>>>>> origin/main
            if result.get("metadatas"):
                return result["metadatas"][0]
        except Exception as exc:
            logger.debug(f"get_doc_spec({full_name}): {exc}")
        return None

    # ── Generic folder ingestion ─────────────────────────────────────────

    async def ingest_folder(
        self,
        collection_id: str,
        folder_root: Path,
        recursive: bool = True,
        user_id: int = 1,
        progress_cb=None,
        on_progress=None,
    ) -> dict:
        """
        Walk *folder_root* and index every file whose extension is in SUPPORTED.

        Each file is processed through the normal ingest_file pipeline (chunking,
        embedding, ChromaDB + SQL storage).  Sub-directories are included when
        recursive=True (the default).

        Args:
            collection_id: Target RAG collection.
            folder_root:   Path to the folder to scan.
            recursive:     If True, descend into sub-directories.
            user_id:       Owner user id.
            progress_cb:   Optional sync callable(str) for progress updates.
        """
        def _progress(msg: str) -> None:
            logger.info(msg)
            if progress_cb:
                try:
                    progress_cb(msg)
                except Exception:
                    pass  # UI element may have been destroyed

        if not folder_root.is_dir():
            return {"success": False, "error": f"Not a directory: {folder_root}"}

        # ── Validate collection + pipeline ONCE before touching any file ──────
        coll = await self.get(collection_id)
        if not coll:
            return {"success": False, "error": "Collection not found"}

        from rag.pipeline_manager import pipeline_manager
        pipeline = await pipeline_manager.get(coll["pipeline_id"])
        if not pipeline:
            return {
                "success": False,
                "error": (
                    f"Pipeline not found (id={coll['pipeline_id'][:8]}…). "
                    "Open this collection in RAG Studio and assign a valid pipeline."
                ),
            }

        glob = "**/*" if recursive else "*"
        files = [
            p for p in sorted(folder_root.glob(glob))
            if p.is_file() and p.suffix.lower() in SUPPORTED
        ]

        if not files:
            return {
                "success": False,
                "error": (
                    f"No supported files found in {folder_root}. "
                    f"Supported: {', '.join(sorted(SUPPORTED))}"
                ),
            }

        _progress(f"Found {len(files)} file(s) to index in {folder_root.name}")

        ok_count  = 0
        err_count = 0
        total_chunks = 0
        total_tokens = 0
        errors: list[str] = []

        total_files = len(files)
        for file_idx, fp in enumerate(files, 1):
            rel = fp.relative_to(folder_root)
            _progress(f"Indexing {rel} …")
            try:
                result = await self.ingest_file(
                    collection_id, fp, str(rel), user_id
                )
                if result["success"]:
                    ok_count    += 1
                    total_chunks += result.get("chunks", 0)
                    total_tokens += result.get("tokens", 0)
                    _progress(f"  ✓ {rel}: {result.get('chunks', 0)} chunks")
                else:
                    err_count += 1
                    msg = f"  ✗ {rel}: {result['error']}"
                    _progress(msg)
                    errors.append(msg)
            except Exception as exc:
                err_count += 1
                msg = f"  ✗ {rel}: {exc}"
                _progress(msg)
                errors.append(msg)
            if on_progress:
                try:
                    on_progress(file_idx, total_files)
                except Exception:
                    pass

        summary = (
            f"Done — {ok_count} file(s) indexed, {err_count} skipped, "
            f"{total_chunks} chunks total."
        )
        _progress(summary)
        return {
            "success":      ok_count > 0,
            "files":        ok_count,
            "skipped":      err_count,
            "chunks":       total_chunks,
            "tokens":       total_tokens,
            "errors":       errors,
        }

    # ── Background task wrappers ─────────────────────────────────────────

    async def ingest_folder_bg(
        self,
        task_id:       str,
        collection_id: str,
        folder_root:   Path,
        recursive:     bool = True,
        user_id:       int  = 1,
    ) -> None:
        """Run ingest_folder as a background coroutine tracked by TaskManager."""
        from tasks.task_manager import task_manager

        def _prog(msg: str) -> None:
            logger.info(msg)
            task_manager.update(task_id, message=msg[:120])

        def _on_progress(current: int, total: int) -> None:
            task_manager.update(
                task_id,
                progress=current / total if total else 0,
                current=current,
                total=total,
            )

        try:
            result = await self.ingest_folder(
                collection_id, folder_root,
                recursive=recursive,
                user_id=user_id,
                progress_cb=_prog,
                on_progress=_on_progress,
            )
            if result["success"]:
                task_manager.complete(task_id, result)
            else:
                task_manager.fail(task_id, result.get("error", "Unknown error"))
        except Exception as exc:
            task_manager.fail(task_id, str(exc))

    async def ingest_html_docs_bg(
        self,
        task_id:       str,
        collection_id: str,
        docs_root:     Path,
        pattern:       str  = "*.html",
        user_id:       int  = 1,
        clear_first:   bool = False,
        version_label: str  = "",
        notes:         str  = "",
    ) -> None:
        """Run ingest_html_docs_folder as a background coroutine tracked by TaskManager."""
        from tasks.task_manager import task_manager

        def _prog(msg: str) -> None:
            logger.info(msg)
            task_manager.update(task_id, message=msg[:120])

        def _on_progress(current: int, total: int) -> None:
            task_manager.update(
                task_id,
                progress=current / total if total else 0,
                current=current,
                total=total,
            )

        try:
            result = await self.ingest_html_docs_folder(
                collection_id, docs_root, pattern,
                user_id=user_id,
                progress_cb=_prog,
                on_progress=_on_progress,
                clear_first=clear_first,
                version_label=version_label,
                notes=notes,
            )
            if result["success"]:
                task_manager.complete(task_id, result)
            else:
                task_manager.fail(task_id, result.get("error", "Unknown error"))
        except Exception as exc:
            task_manager.fail(task_id, str(exc))

    # ── Search ───────────────────────────────────────────────────────────

    async def search(
        self,
        collection_id: str,
        query: str,
        top_k: int = 5,
        method: str | None = None,
        query_model: str | None = None,
        query_provider: str | None = None,
    ) -> List[dict]:
        """Search using the collection's pipeline method, or override with `method`.

        The query is always embedded with the same model that was used to index
        this collection (read from the pipeline JOIN in `get()`), unless an
        explicit `query_model` override is passed by the caller.
        """
        coll = await self.get(collection_id)
        if not coll:
            return []

        from rag.pipeline_manager import pipeline_manager
        pipeline = await pipeline_manager.get(coll["pipeline_id"])
        cfg      = (pipeline["retrieval_config"] if pipeline else {}) or {}
        top_k    = cfg.get("top_k", top_k)

        # Retrieval method priority (highest → lowest):
        #   1. Explicit caller override (method argument, when not None)
        #   2. preferred_retrieval_method stored on the collection at index time
        #      — set to "hybrid" automatically when HTML API docs are indexed
        #   3. Pipeline's configured retrieval_method
        #   4. "similarity" as last-resort default
        preferred       = coll.get("preferred_retrieval_method", "")
        pipeline_method = ((pipeline["retrieval_method"] if pipeline else "") or "similarity")
        if method:
            # Explicit caller override — use it, but warn if it differs from preferred
            if preferred and method != preferred:
                logger.warning(
                    f"retrieval: caller forced method='{method}' but "
                    f"collection '{coll['name']}' prefers '{preferred}'"
                )
        else:
            # No override — use preferred (set at index time) or pipeline default
            method = preferred or pipeline_method
            if preferred:
                logger.info(
                    f"retrieval: collection '{coll['name']}' enforcing "
                    f"preferred_retrieval_method='{preferred}' "
                    f"(pipeline says '{pipeline_method}')"
                )

        # Determine the embedding model to use for the query.
        # Priority: explicit caller override → collection's index model (from JOIN).
        # Using the index model ensures the query vector lives in the same
        # embedding space as the stored document vectors.
        query_config: dict = {}
        if not query_model:
            query_model    = coll.get("index_embedding_model")
            query_provider = coll.get("index_embedding_provider")
            query_config   = coll.get("index_embedding_config") or {}

        # Final safety: if the JOIN returned nothing (collection pre-dates index
        # metadata persistence), try the current pipeline values and warn.
        # Never silently default to all-MiniLM — that would silently corrupt
        # retrieval quality whenever the collection was indexed with a different
        # model (e.g. nomic-embed-text).
        if not query_model:
            if pipeline and pipeline.get("embedding_model"):
                query_model    = pipeline["embedding_model"]
                query_provider = pipeline.get("embedding_provider", "local")
                query_config   = pipeline.get("embedding_config") or {}
                logger.warning(
                    f"collection '{coll['name']}': index_embedding_model not recorded — "
                    f"using current pipeline model '{query_model}'. "
                    f"Re-index the collection to persist this metadata."
                )
            else:
                raise ValueError(
                    f"collection '{coll['name']}' has no recorded index embedding model "
                    f"and its pipeline is missing or incomplete. "
                    f"Re-index the collection to restore retrieval."
                )

        # Warn when the pipeline's current model differs from what actually
        # created the vectors — retrieval quality will be degraded until re-index.
        pipeline_model = (pipeline or {}).get("embedding_model", "")
        stored_model   = coll.get("index_embedding_model", "")
        if pipeline_model and stored_model and pipeline_model != stored_model:
            logger.warning(
                f"Model mismatch in collection '{coll['name']}': "
                f"vectors were indexed with '{stored_model}' but pipeline now uses "
                f"'{pipeline_model}'. Re-index the collection to restore retrieval quality."
            )

        logger.info(
            f"search collection='{coll['name']}' "
            f"model='{query_model}' provider='{query_provider}' "
            f"prefix='{coll.get('index_task_prefix') or 'none'}' "
            f"method='{method}' top_k={top_k}"
        )

        from rag.retrieval_engine import retrieval_engine
        return await retrieval_engine.search(
            query=query,
            collection_id=collection_id,
            chroma_name=coll["chroma_name"],
            pipeline=pipeline,
            method=method,
            top_k=top_k,
            query_model=query_model,
            query_provider=query_provider,
            query_config=query_config,
        )

    # ── Stats ────────────────────────────────────────────────────────────

    async def get_stats(self) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT COUNT(*) n, SUM(chunk_count) c, SUM(document_count) d FROM rag_collections"
            )
            row = await cur.fetchone()
        return {
            "total_collections": row["n"] or 0,
            "total_chunks":      row["c"] or 0,
            "total_documents":   row["d"] or 0,
        }


collection_manager = CollectionManager()
