"""
Memory Compression Engine — trims and restructures the 8-layer memory context.

For HIGH / EXTREME modes converts everything into a canonical structured dict:
  {
    "facts":               [],
    "preferences":         [],
    "projects":            [],
    "constraints":         [],
    "decisions":           [],
    "recent_conversation": [],
    "working":             {},
  }
"""

from __future__ import annotations

import json
import re
from typing import Any

from budget.config import BudgetMode
from budget.token_counter import tokens_of

# ── Sentence classifiers ──────────────────────────────────────────────────────

_PREF_KW       = re.compile(r"\b(?:prefer|like|dislike|always use|avoid|hate|love|want|need)\b", re.I)
_CONSTRAINT_KW = re.compile(r"\b(?:must|never|always|only|require|rule|constraint|forbidden|limit)\b", re.I)
_DECISION_KW   = re.compile(r"\b(?:decided|chosen|selected|agreed|approved|rejected|implemented|changed to)\b", re.I)
_PROJECT_KW    = re.compile(r"\b(?:project|task|ticket|sprint|deadline|milestone|feature|module|service)\b", re.I)


def _classify(text: str) -> str:
    t = text.lower()
    if _CONSTRAINT_KW.search(t): return "constraints"
    if _PREF_KW.search(t):       return "preferences"
    if _DECISION_KW.search(t):   return "decisions"
    if _PROJECT_KW.search(t):    return "projects"
    return "facts"


def _sentences(text: str) -> list[str]:
    if not text or not text.strip():
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if len(s.strip()) > 10]


# ── Layer trim tables (how many items to keep per mode) ──────────────────────

_KEEP = {
    #            LOW  MED  HIGH  EXT
    "conversation": (10,  6,   3,   2),
    "semantic":     (10,  5,   3,   2),
    "episodic":     (5,   3,   2,   1),
    "shared_tasks": (3,   3,   1,   1),
    "domain_knowledge": (5, 3, 2,   1),
}

_MODE_IDX = {
    BudgetMode.LOW:     0,
    BudgetMode.MEDIUM:  1,
    BudgetMode.HIGH:    2,
    BudgetMode.EXTREME: 3,
}


def compress_memory_context(
    memory_ctx: dict,
    mode: BudgetMode,
    task: str = "",
) -> tuple[dict, int]:
    """
    Compress the 8-layer memory context for the given budget mode.

    Returns: (compressed_ctx, tokens_saved)
    """
    if mode == BudgetMode.OFF or not memory_ctx:
        return memory_ctx, 0

    original_tokens = tokens_of(memory_ctx)
    idx = _MODE_IDX.get(mode, 1)
    compressed: dict[str, Any] = {}

    # L1 working memory — always kept (tiny)
    compressed["working"] = memory_ctx.get("working", {})

    # L2 conversation — trim oldest turns
    conv = memory_ctx.get("conversation", [])
    if isinstance(conv, list):
        keep_n = _KEEP["conversation"][idx]
        compressed["conversation"] = conv[-keep_n:] if len(conv) > keep_n else conv
    else:
        compressed["conversation"] = conv

    # L3 semantic — keep top-k
    sem = memory_ctx.get("semantic", [])
    if isinstance(sem, list):
        compressed["semantic"] = sem[: _KEEP["semantic"][idx]]
    else:
        compressed["semantic"] = sem

    # L4 episodic — keep most recent
    epi = memory_ctx.get("episodic", [])
    if isinstance(epi, list):
        compressed["episodic"] = epi[: _KEEP["episodic"][idx]]
    else:
        compressed["episodic"] = epi

    # L5 RAG context — handed to knowledge_compressor separately
    compressed["rag"] = memory_ctx.get("rag", [])

    # L6 user profile — always kept (small)
    compressed["user_profile"] = memory_ctx.get("user_profile", {})

    # L7 shared tasks
    st = memory_ctx.get("shared_tasks", [])
    if isinstance(st, list):
        compressed["shared_tasks"] = st[: _KEEP["shared_tasks"][idx]]
    else:
        compressed["shared_tasks"] = st

    # L8 domain knowledge
    dk = memory_ctx.get("domain_knowledge", [])
    if isinstance(dk, list):
        compressed["domain_knowledge"] = dk[: _KEEP["domain_knowledge"][idx]]
    else:
        compressed["domain_knowledge"] = dk

    # HIGH / EXTREME: restructure to flat canonical format
    if mode in (BudgetMode.HIGH, BudgetMode.EXTREME):
        compressed = _to_structured(compressed, task)

    compressed_tokens = tokens_of(compressed)
    saved = max(0, original_tokens - compressed_tokens)
    return compressed, saved


def _to_structured(ctx: dict, task: str) -> dict:
    """Flatten all memory layers into the canonical structured format."""
    out: dict[str, Any] = {
        "facts":       [],
        "preferences": [],
        "projects":    [],
        "constraints": [],
        "decisions":   [],
    }

    def _ingest(text: str) -> None:
        for s in _sentences(str(text)):
            bucket = _classify(s)
            if s not in out[bucket]:
                out[bucket].append(s)

    for item in ctx.get("semantic", []):
        _ingest(item.get("content", "") if isinstance(item, dict) else str(item))

    for ep in ctx.get("episodic", []):
        if isinstance(ep, dict):
            _ingest(ep.get("task", ""))
            _ingest(ep.get("outcome", ""))
        else:
            _ingest(str(ep))

    for dk in ctx.get("domain_knowledge", []):
        if isinstance(dk, dict):
            _ingest(dk.get("content", "") or dk.get("title", ""))
        else:
            _ingest(str(dk))

    profile = ctx.get("user_profile", {})
    if isinstance(profile, dict):
        for k, v in profile.items():
            if v:
                _ingest(f"{k}: {v}")

    # Deduplicate each bucket
    for key in ("facts", "preferences", "projects", "constraints", "decisions"):
        out[key] = list(dict.fromkeys(out[key]))

    # Keep recent conversation & working memory
    out["recent_conversation"] = ctx.get("conversation", [])
    out["working"] = ctx.get("working", {})
    return out
