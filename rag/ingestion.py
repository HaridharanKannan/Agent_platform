"""Document ingestion: parse → chunk → embed → store in ChromaDB."""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
import uuid
from pathlib import Path
from typing import Optional

from loguru import logger

<<<<<<< HEAD
from config import settings
=======
from config import settings, BASE_DIR
>>>>>>> origin/main
from database.init_db import get_connection
from rag.chunking import chunk_text
from rag.embedding import embedding_model


def _parse_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _parse_md(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _parse_pdf(path: Path) -> str:
    try:
        import pypdf
        reader = pypdf.PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    except Exception as e:
        logger.error(f"PDF parse error for {path}: {e}")
        return ""


def _parse_docx(path: Path) -> str:
    try:
        import docx
        doc = docx.Document(str(path))
        paras = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paras)
    except Exception as e:
        logger.error(f"DOCX parse error for {path}: {e}")
        return ""


PARSERS = {
    ".txt": _parse_txt,
    ".md": _parse_md,
    ".pdf": _parse_pdf,
    ".docx": _parse_docx,
}


class IngestionPipeline:
<<<<<<< HEAD
    async def _get_collection_async(self, workspace: str = "default"):
        """Return a ChromaDB collection using the shared process-wide client."""
        from rag.chroma_client import get_chroma_client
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
        return self._chroma.get_or_create_collection(
            name=collection_name,
>>>>>>> origin/main
            metadata={"hnsw:space": "cosine"},
        )

    async def ingest_file(
        self,
        file_path: Path,
        user_id: int,
        workspace: str = "default",
        doc_id: Optional[str] = None,
    ) -> dict:
        if not file_path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}

        suffix = file_path.suffix.lower()
        parser = PARSERS.get(suffix)
        if not parser:
            return {"success": False, "error": f"Unsupported file type: {suffix}"}

        logger.info(f"Ingesting: {file_path.name}")

        # Parse
        text = parser(file_path)
        if not text.strip():
            return {"success": False, "error": "No text content extracted."}

        # Chunk
        chunks = chunk_text(text)
        if not chunks:
            return {"success": False, "error": "No chunks produced."}

        # Embed
        embeddings = await embedding_model.embed_async(chunks)

        # Store in ChromaDB
        doc_id = doc_id or str(uuid.uuid4())
<<<<<<< HEAD
        collection = await self._get_collection_async(workspace)
=======
        collection = self._get_collection(workspace)
>>>>>>> origin/main

        chunk_ids = [f"{doc_id}_chunk_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "doc_id": doc_id,
                "source": file_path.name,
                "chunk_index": i,
                "workspace": workspace,
            }
            for i in range(len(chunks))
        ]

<<<<<<< HEAD
        _doc_id   = doc_id
        _col      = collection
        _cids     = chunk_ids
        _embs     = embeddings
        _cks      = chunks
        _metas    = metadatas

        def _chroma_store():
            try:
                existing = _col.get(where={"doc_id": _doc_id})
                if existing["ids"]:
                    _col.delete(ids=existing["ids"])
            except Exception:
                pass
            _col.add(ids=_cids, embeddings=_embs, documents=_cks, metadatas=_metas)

        await asyncio.to_thread(_chroma_store)
=======
        # Remove existing chunks for this doc
        try:
            existing = collection.get(where={"doc_id": doc_id})
            if existing["ids"]:
                collection.delete(ids=existing["ids"])
        except Exception:
            pass

        collection.add(
            ids=chunk_ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
        )
>>>>>>> origin/main

        # Update database record
        async with get_connection() as db:
            await db.execute(
                """INSERT OR REPLACE INTO documents
                   (doc_id, filename, file_path, file_type, file_size, user_id, workspace, indexed, chunk_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                (
                    doc_id,
                    file_path.name,
                    str(file_path),
                    suffix,
                    file_path.stat().st_size,
                    user_id,
                    workspace,
                    len(chunks),
                ),
            )
            await db.commit()

        logger.info(f"Indexed '{file_path.name}' → {len(chunks)} chunks")
        return {
            "success": True,
            "doc_id": doc_id,
            "chunks": len(chunks),
            "filename": file_path.name,
        }

    async def process_document(self, doc_id: str, workspace: str = "default") -> str:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT file_path, user_id FROM documents WHERE doc_id = ?", (doc_id,)
            )
            row = await cur.fetchone()
        if not row:
            return f"Document '{doc_id}' not found."
        result = await self.ingest_file(
            Path(row["file_path"]), row["user_id"], workspace, doc_id
        )
        return "success" if result["success"] else result.get("error", "failed")

    async def delete_document(self, doc_id: str, workspace: str = "default") -> None:
        try:
<<<<<<< HEAD
            collection = await self._get_collection_async(workspace)
            _did = doc_id
            _col = collection

            def _chroma_del():
                existing = _col.get(where={"doc_id": _did})
                if existing["ids"]:
                    _col.delete(ids=existing["ids"])

            await asyncio.to_thread(_chroma_del)
=======
            collection = self._get_collection(workspace)
            existing = collection.get(where={"doc_id": doc_id})
            if existing["ids"]:
                collection.delete(ids=existing["ids"])
>>>>>>> origin/main
        except Exception as e:
            logger.warning(f"ChromaDB delete warning: {e}")

        async with get_connection() as db:
            await db.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
            await db.commit()


ingestion_pipeline = IngestionPipeline()
