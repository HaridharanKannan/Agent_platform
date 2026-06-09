"""Research agent: RAG retrieval + LLM synthesis."""

from __future__ import annotations

from loguru import logger

from agents.state import AgentState
from models.ollama_client import ollama_client
from models.model_router import model_router
from rag.retrieval import retriever

_BASE_SYSTEM = """You are a research assistant. Use the provided context documents to answer
the user's question thoroughly and accurately. If context is provided, cite it. If insufficient,
say so clearly. Be factual, structured, and concise."""


async def researcher_node(state: AgentState) -> dict:
    task      = state.get("task", "")
    workspace = state.get("workspace", "default")
    mem_ctx   = state.get("memory_context") or {}
    logger.info(f"[Researcher] task='{task[:80]}'")

    # ── Build personalised system prompt from memory context ─────────────
    from memory.user_profile import user_profile_memory
    from memory.shared_tasks import shared_task_repo
    from memory.domain_knowledge import domain_knowledge_store

    system_parts = [_BASE_SYSTEM]

    profile = mem_ctx.get("user_profile") or {}
    profile_text = user_profile_memory.format_for_prompt(profile)
    if profile_text:
        system_parts.append(profile_text)

    shared = mem_ctx.get("shared_tasks") or []
    shared_text = shared_task_repo.format_for_prompt(shared)
    if shared_text:
        system_parts.append(shared_text)

    dk = mem_ctx.get("domain_knowledge") or []
    dk_text = domain_knowledge_store.format_for_prompt(dk)
    if dk_text:
        system_parts.append(dk_text)

    system_prompt = "\n\n".join(system_parts)

    # ── RAG retrieval — all RAG Studio collections ────────────────────────
    docs = await retriever.search_unified(query=task, workspace=workspace)

    context_text = ""
    if docs:
        context_parts = []
        for i, d in enumerate(docs, 1):
            context_parts.append(
                f"[Doc {i}] Source: {d['source']} (relevance: {d['score']:.2f})\n{d['content']}"
            )
        context_text = "\n\n---\n\n".join(context_parts)

    if context_text:
        user_msg = f"Context:\n{context_text}\n\nQuestion: {task}"
    else:
        user_msg = (
            f"Question: {task}\n\n"
            "(No documents found. To add context, create a collection in "
            "RAG Studio and index your documents there.)"
        )

    model    = state.get("preferred_model") or model_router.route(task, hint="research")
    messages = [{"role": "user", "content": user_msg}]
    response = await ollama_client.chat(messages, model=model, system=system_prompt)

    return {
        "research_results":    docs,
        "retrieved_documents": docs,
        "final_response":      response,
    }
