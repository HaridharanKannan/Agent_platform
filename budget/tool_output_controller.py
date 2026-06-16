"""
Tool Output Controller — controls how tool results are injected into LLM context.

Modes:
  FULL           → inject full output (no change)
  COMPACT        → store full output, inject summary only
  ESSENTIAL      → inject only task-relevant fields
  REFERENCE_ONLY → replace with {tool_result_id, summary}
  EXCLUDE        → do not inject tool output at all

Auto-escalation rules (applied regardless of mode):
  > warning_tokens   → warn (logged)
  > compact_threshold  → force COMPACT
  > reference_threshold → force REFERENCE_ONLY
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from budget.config import ToolOutputMode
from budget.token_counter import count_tokens

# ── In-memory store for REFERENCE_ONLY results ───────────────────────────────

_result_store: dict[str, str] = {}


def store_result(content: str) -> str:
    rid = hashlib.md5(content.encode(), usedforsecurity=False).hexdigest()[:12]
    _result_store[rid] = content
    return rid


def retrieve_result(result_id: str) -> str:
    return _result_store.get(result_id, "")


# ── Summarizers ───────────────────────────────────────────────────────────────

_NUM_RE = re.compile(r"\b\d[\d.,_%]*\b")


def _compact_summary(content: str, max_chars: int = 500) -> str:
    if not content:
        return ""
    # Try JSON first
    try:
        data = json.loads(content)
        return _summarize_json(data, max_chars)
    except Exception:
        pass
    # Plain text: keep lines with numbers or short enough to be useful
    lines = content.splitlines()
    important: list[str] = []
    for line in lines[:30]:
        s = line.strip()
        if s and (_NUM_RE.search(s) or len(s) < 120):
            important.append(s)
    text = "\n".join(important[:10])
    return (text[:max_chars] + "…") if len(text) > max_chars else (text or content[:max_chars])


def _summarize_json(data: Any, max_chars: int) -> str:
    if isinstance(data, list):
        return json.dumps(
            {"count": len(data), "sample": data[:3]}, ensure_ascii=False
        )[:max_chars]
    if isinstance(data, dict):
        out: dict[str, Any] = {}
        for k, v in list(data.items())[:10]:
            if isinstance(v, (str, int, float, bool)) or v is None:
                out[k] = v
            elif isinstance(v, list):
                out[k] = f"[{len(v)} items]"
            elif isinstance(v, dict):
                out[k] = f"{{...{len(v)} keys}}"
        return json.dumps(out, ensure_ascii=False)[:max_chars]
    return str(data)[:max_chars]


def _extract_essential(content: str, task: str) -> str:
    """Keep only task-relevant fields from tool output."""
    task_words = set(re.sub(r"[^a-z0-9]", " ", (task or "").lower()).split())
    try:
        data = json.loads(content)
        if isinstance(data, dict):
            relevant = {
                k: v for k, v in data.items()
                if (task_words and any(w in k.lower() for w in task_words))
                or k in ("status", "result", "error", "message", "data", "output", "value")
            }
            return json.dumps(relevant or data, ensure_ascii=False)[:1000]
    except Exception:
        pass
    lines = content.splitlines()
    rel = [l for l in lines if (task_words and any(w in l.lower() for w in task_words)) or _NUM_RE.search(l)]
    return "\n".join(rel[:15]) or content[:600]


# ── Auto-escalation ───────────────────────────────────────────────────────────

def _effective_mode(
    content: str,
    mode: ToolOutputMode,
    warning_tokens: int,
    compact_threshold: int,
    reference_threshold: int,
) -> ToolOutputMode:
    tokens = count_tokens(content)
    if tokens > reference_threshold:
        return ToolOutputMode.REFERENCE_ONLY
    if tokens > compact_threshold:
        return ToolOutputMode.COMPACT
    return mode   # no auto-escalation needed


# ── Public API ────────────────────────────────────────────────────────────────

def control_tool_output(
    content: str,
    mode: ToolOutputMode,
    tool_name: str = "",
    task: str = "",
    warning_tokens: int = 5000,
    compact_threshold: int = 10000,
    reference_threshold: int = 20000,
) -> tuple[str, int]:
    """
    Apply the tool output mode to content.

    Returns: (injected_content, tokens_saved)
    """
    original_tokens = count_tokens(content)
    effective = _effective_mode(content, mode, warning_tokens, compact_threshold, reference_threshold)

    if effective == ToolOutputMode.FULL:
        return content, 0

    if effective == ToolOutputMode.EXCLUDE:
        return "", original_tokens

    if effective == ToolOutputMode.REFERENCE_ONLY:
        rid = store_result(content)
        injected = json.dumps({
            "tool_result_id": rid,
            "tool_name":      tool_name,
            "summary":        _compact_summary(content, max_chars=200),
        }, ensure_ascii=False)
        return injected, max(0, original_tokens - count_tokens(injected))

    if effective == ToolOutputMode.COMPACT:
        summary = _compact_summary(content, max_chars=500)
        return summary, max(0, original_tokens - count_tokens(summary))

    if effective == ToolOutputMode.ESSENTIAL:
        essential = _extract_essential(content, task)
        return essential, max(0, original_tokens - count_tokens(essential))

    return content, 0
