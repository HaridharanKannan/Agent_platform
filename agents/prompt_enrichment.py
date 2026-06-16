"""LLM-based prompt enrichment.

Rewrites the raw user message into a clearer, more complete prompt via a single
LLM call *before* it is used anywhere downstream — response generation, RAG
queries, tool execution, agent handoff. Distinct from budget mode's
prompt_optimizer (regex-based compression for token reduction); this is an
LLM rewrite aimed at clarity/completeness, not size.
"""

from __future__ import annotations

from loguru import logger

_ENRICH_SYSTEM = """You are a prompt optimization assistant. Rewrite the user's message into a
clearer, more complete, and well-structured prompt for an AI agent to act on.

Rules:
- Preserve the user's exact intent, goals, and constraints — never change what they are asking for.
- Preserve all code, file names, IDs, URLs, numbers, and technical values exactly as written.
- Resolve ambiguity and vague phrasing into specific, actionable language.
- Add missing structure (e.g. bullet points or numbered steps) only if it improves clarity.
- Do not answer the request, do not add commentary, do not add information that wasn't implied.
- Output ONLY the rewritten prompt text — no preamble, no explanation, no surrounding quotes."""


async def enrich_prompt(text: str, model: str = "") -> str:
    """Rewrite `text` via a single LLM call. Falls back to the original text on any failure."""
    text = (text or "").strip()
    if not text:
        return text
    try:
        from models.ollama_client import ollama_client
        from models.model_router import model_router
        use_model = model or model_router.route(text, hint="general")
        result = await ollama_client.chat(
            [{"role": "user", "content": text}],
            model=use_model,
            system=_ENRICH_SYSTEM,
            temperature=0.3,
        )
        result = (result or "").strip()
        if not result or result.startswith("[Error") or result.startswith("[The model"):
            return text
        return result
    except Exception as exc:
        logger.warning(f"[prompt_enrichment] failed, using original prompt: {exc}")
        return text
