"""
Context Compression Engine — final pass over assembled system + user content.

Removes: greetings, repetition, merged duplicate instructions.
Keeps:   active task, constraints, required outputs, relevant memory/knowledge.
"""

from __future__ import annotations

import re

from budget.config import BudgetMode
from budget.token_counter import count_tokens

_GREETING = re.compile(
    r"(?:^|\n)\s*(?:Hello|Hi|Hey|Good (?:morning|afternoon|evening))[!.,]?\s*",
    re.IGNORECASE,
)
_EXTRA_NL = re.compile(r"\n{3,}")
_CONSTRAINT_WORDS = frozenset({
    "must", "never", "always", "only", "require", "rule",
    "limit", "not", "forbidden", "critical", "important",
})


def compress_context(
    system_prompt: str,
    user_message: str,
    mode: BudgetMode,
    task: str = "",
) -> tuple[str, str, int]:
    """
    Compress system_prompt and user_message for the given mode.

    Returns: (system_prompt, user_message, tokens_saved)
    """
    if mode == BudgetMode.OFF:
        return system_prompt, user_message, 0

    original_tokens = count_tokens(system_prompt) + count_tokens(user_message)

    fns = {
        BudgetMode.LOW:     _low,
        BudgetMode.MEDIUM:  _medium,
        BudgetMode.HIGH:    lambda t: _high(t, task),
        BudgetMode.EXTREME: lambda t: _extreme(t, task),
    }
    fn = fns[mode]
    new_sys = fn(system_prompt)
    new_usr = fn(user_message)

    saved = max(0, original_tokens - count_tokens(new_sys) - count_tokens(new_usr))
    return new_sys, new_usr, saved


# ── Per-mode compressors ──────────────────────────────────────────────────────

def _low(text: str) -> str:
    text = _GREETING.sub("", text)
    text = _EXTRA_NL.sub("\n\n", text)
    return text.strip()


def _medium(text: str) -> str:
    text = _low(text)
    blocks = re.split(r"\n{2,}", text)
    seen: set[str] = set()
    out: list[str] = []
    for b in blocks:
        norm = re.sub(r"\s+", " ", b.strip().lower())
        if norm and norm in seen:
            continue
        if norm:
            seen.add(norm)
        out.append(b)
    return "\n\n".join(out)


def _high(text: str, task: str) -> str:
    text = _medium(text)
    if not task:
        return text
    task_words = set(re.sub(r"[^a-z0-9]", " ", task.lower()).split())
    blocks = re.split(r"\n{2,}", text)
    kept: list[str] = []
    for b in blocks:
        lower = b.lower()
        bwords = set(re.sub(r"[^a-z0-9]", " ", lower).split())
        if bwords & task_words or bwords & _CONSTRAINT_WORDS or len(b.strip()) < 80:
            kept.append(b)
    return "\n\n".join(kept) if kept else text


def _extreme(text: str, task: str) -> str:
    text = _high(text, task)
    task_words = set(re.sub(r"[^a-z0-9]", " ", (task or "").lower()).split())
    lines = text.splitlines()
    kept: list[str] = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        words = set(re.sub(r"[^a-z0-9]", " ", s.lower()).split())
        if (words & _CONSTRAINT_WORDS) or (task_words and words & task_words) or len(s) < 60:
            kept.append(s)
    return "\n".join(kept) if kept else text
