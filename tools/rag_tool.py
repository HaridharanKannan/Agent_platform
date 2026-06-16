"""RAG tool: semantic search over indexed documents."""

from __future__ import annotations

import json

from loguru import logger


async def rag_search(
    query: str,
    top_k: int = 5,
    collection_name: str = "default",
) -> str:
    """Search a RAG collection using the collection's configured embedding model and retrieval method.

    Args:
        query:           Search query.
        top_k:           Number of results (default 5).
        collection_name: Name of the collection to search (default 'default').
                         The collection's pipeline model and retrieval method are
                         used automatically — no manual model selection needed.
    """
    try:
        from rag.collection_manager import collection_manager

        # Find the collection by name
        all_colls = await collection_manager.list()
        coll = next((c for c in all_colls if c["name"] == collection_name), None)

        if not coll:
            return (
                f"Collection '{collection_name}' not found. "
                "Check the name in RAG Studio → Collections."
            )

        em   = coll.get("index_embedding_model") or coll.get("embedding_model", "?")
        prov = coll.get("index_embedding_provider") or coll.get("embedding_provider", "")
        logger.info(
            f"rag_search collection='{collection_name}' "
            f"model='{em}' provider='{prov}'"
        )

        results = await collection_manager.search(
            coll["collection_id"], query, top_k=top_k
        )
        if not results:
            return f"No results found for '{query}' in collection '{collection_name}'."

        output = [
            f"[Result {i}] Source: {r.get('source','unknown')} "
            f"(score: {r.get('score',0):.3f})\n{r.get('content','')}"
            for i, r in enumerate(results, 1)
        ]
        return "\n\n---\n\n".join(output)

    except Exception as e:
        logger.error(f"RAG search error: {e}")
        return f"[Error: {e}]"


async def rag_index_document(doc_id: str, workspace: str = "default") -> str:
    """Trigger indexing for a specific document."""
    try:
        from rag.ingestion import ingestion_pipeline
        result = await ingestion_pipeline.process_document(doc_id, workspace)
        return f"Indexed document '{doc_id}': {result}"
    except Exception as e:
        logger.error(f"RAG index error: {e}")
        return f"[Error: {e}]"


def register_rag_tools(registry) -> None:
<<<<<<< HEAD
    from tools.registry import ToolCategory, ToolType
    _kw = dict(tool_type=ToolType.PLATFORM, category=ToolCategory.KNOWLEDGE, source="tools.rag_tool", tags=["rag", "search", "knowledge"])
=======
>>>>>>> origin/main
    registry.register(
        name="rag_search",
        description="Semantic search over indexed documents in the knowledge base",
        permission="tools:rag:search",
        handler=rag_search,
<<<<<<< HEAD
        **_kw,
=======
>>>>>>> origin/main
    )
    registry.register(
        name="rag_index",
        description="Index a document into the vector knowledge base",
        permission="tools:rag:search",
        handler=rag_index_document,
<<<<<<< HEAD
        **_kw,
=======
>>>>>>> origin/main
    )
