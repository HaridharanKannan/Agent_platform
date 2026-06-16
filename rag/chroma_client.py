"""Process-wide ChromaDB PersistentClient singleton.

ChromaDB's HNSW Rust bindings are NOT safe to use from multiple
PersistentClient instances pointing to the same on-disk path.  Running
multiple clients concurrently corrupts the shared HNSW state, producing
errors like ``'RustBindingsAPI' object has no attribute 'bindings'`` and
causing collection queries to hang indefinitely.

All modules (collection_manager, retrieval_engine, ingestion, retrieval,
semantic_memory, episodic_memory) MUST import ``get_chroma_client`` from
here instead of creating their own PersistentClient instances.
"""
from __future__ import annotations

import asyncio
from loguru import logger

from config import BASE_DIR, settings

_chroma_instance = None
_init_lock: asyncio.Lock | None = None


def _create_client():
    """Synchronous initialisation — call only inside asyncio.to_thread()."""
    global _chroma_instance
    import chromadb
    if _chroma_instance is None:
        p = BASE_DIR / settings.storage.vectors
        p.mkdir(parents=True, exist_ok=True)
        _chroma_instance = chromadb.PersistentClient(path=str(p))
        logger.info(f"[chroma_client] PersistentClient initialised at {p}")
    return _chroma_instance


async def get_chroma_client():
    """Return the single process-wide ChromaDB client.

    The first call creates the client in a thread-pool executor so the
    potentially slow HNSW index load never blocks the event loop.
    Subsequent calls are zero-cost (already-initialised singleton).
    Uses an asyncio.Lock so that concurrent first-callers don't race.
    """
    global _chroma_instance, _init_lock

    if _chroma_instance is not None:
        return _chroma_instance

    # Lazy-create the lock inside an async context where there IS an event loop.
    if _init_lock is None:
        _init_lock = asyncio.Lock()

    async with _init_lock:
        if _chroma_instance is None:
            await asyncio.to_thread(_create_client)

    return _chroma_instance
