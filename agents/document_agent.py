"""Document agent: process, extract, and answer from documents."""

from __future__ import annotations

from loguru import logger

from agents.state import AgentState
from models.ollama_client import ollama_client
from models.model_router import model_router
from rag.retrieval import retriever

_BASE_SYSTEM = """You are a document analysis expert. When provided with document excerpts:
1. Extract key information relevant to the query
2. Summarize clearly and concisely
3. Identify entities, dates, facts, and relationships
4. If asked to compare documents, organize findings clearly
5. Quote sources when relevant"""


async def document_agent_node(state: AgentState) -> dict:
    task      = state.get("task", "")
    workspace = state.get("workspace", "default")
    mem_ctx   = state.get("memory_context") or {}
    logger.info(f"[DocumentAgent] task='{task[:80]}'")

    # ── Build personalised system prompt from memory context ─────────────
    from memory.user_profile import user_profile_memory
    from memory.shared_tasks import shared_task_repo
    from memory.domain_knowledge import domain_knowledge_store

    system_parts = [_BASE_SYSTEM]

    profile_text = user_profile_memory.format_for_prompt(mem_ctx.get("user_profile") or {})
    if profile_text:
        system_parts.append(profile_text)

    shared_text = shared_task_repo.format_for_prompt(mem_ctx.get("shared_tasks") or [])
    if shared_text:
        system_parts.append(shared_text)

    dk_text = domain_knowledge_store.format_for_prompt(mem_ctx.get("domain_knowledge") or [])
    if dk_text:
        system_parts.append(dk_text)

    system_prompt = "\n\n".join(system_parts)
<<<<<<< HEAD
    from agents.agent_definition import apply_training_overlay
    _agent_id = state.get("preferred_agent", "") or "document_agent"
    system_prompt = await apply_training_overlay(_agent_id, system_prompt)
=======
>>>>>>> origin/main

    # ── RAG retrieval ─────────────────────────────────────────────────────
    docs = await retriever.search_unified(query=task, workspace=workspace, top_k=8)

    if not docs:
        return {
            "retrieved_documents": [],
            "final_response": (
                "No documents found. "
                "Create a collection in RAG Studio and index your documents there "
                "to make them searchable by this agent."
            ),
        }

    context = "\n\n===\n\n".join(
        f"[Document {i}: {d['source']}]\n{d['content']}"
        for i, d in enumerate(docs, 1)
    )

    model    = state.get("preferred_model") or model_router.route(task, hint="document")
    messages = [{"role": "user", "content": f"Documents:\n\n{context}\n\nQuery: {task}"}]
    response = await ollama_client.chat(messages, model=model, system=system_prompt)

    return {
        "retrieved_documents": docs,
        "final_response":      response,
    }
