"""Research agent: RAG retrieval + LLM synthesis."""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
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

<<<<<<< HEAD
    # ── Budget Mode context ───────────────────────────────────────────────
    from budget.config import BudgetMode, ToolOutputMode
    try:
        budget_mode = BudgetMode(state.get("budget_mode", "OFF"))
    except ValueError:
        budget_mode = BudgetMode.OFF
    budget_cfg  = state.get("budget_config") or {}

=======
>>>>>>> origin/main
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
<<<<<<< HEAD
    from agents.agent_definition import apply_training_overlay
    _agent_id = state.get("preferred_agent", "") or "researcher"
    system_prompt = await apply_training_overlay(_agent_id, system_prompt)

    # ── Prompt optimization (LOW / MEDIUM apply lightweight cleanup) ──────
    if budget_mode != BudgetMode.OFF and budget_cfg.get("context_compression", True):
        from budget.prompt_optimizer import optimize_prompt
        result = optimize_prompt(system_prompt, budget_mode, task=task)
        system_prompt = result["optimized_prompt"]
=======
>>>>>>> origin/main

    # ── RAG retrieval — all RAG Studio collections ────────────────────────
    docs = await retriever.search_unified(query=task, workspace=workspace)

<<<<<<< HEAD
    rag_saved = 0
    if docs and budget_mode != BudgetMode.OFF and budget_cfg.get("knowledge_compression", True):
        from budget.knowledge_compressor import compress_rag_docs
        docs, rag_saved = compress_rag_docs(docs, budget_mode, task=task)

=======
>>>>>>> origin/main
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
<<<<<<< HEAD

    from budget.token_counter import count_tokens
    tokens_before = count_tokens(system_prompt) + count_tokens(user_msg)

    response = await ollama_client.chat(messages, model=model, system=system_prompt)

    # ── Record budget metrics (fire-and-forget) ───────────────────────────
    if budget_mode != BudgetMode.OFF:
        async def _save_metrics():
            try:
                from budget.metrics import BudgetMetricsEntry, record_metrics
                tokens_after = count_tokens(response)
                await record_metrics(BudgetMetricsEntry(
                    session_id    = state.get("session_id", ""),
                    user_id       = state.get("user_id", 0),
                    agent_name    = "researcher",
                    budget_mode   = budget_mode.value,
                    tokens_before = tokens_before,
                    tokens_after  = tokens_after,
                    memory_saved  = state.get("_budget_memory_saved", 0),
                    rag_saved     = rag_saved,
                ))
            except Exception:
                pass
        asyncio.ensure_future(_save_metrics())

=======
    response = await ollama_client.chat(messages, model=model, system=system_prompt)

>>>>>>> origin/main
    return {
        "research_results":    docs,
        "retrieved_documents": docs,
        "final_response":      response,
    }
