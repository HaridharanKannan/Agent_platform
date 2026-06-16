"""
RAG / Knowledge Compression Engine.

Extracts: facts, requirements, procedures, relationships, numbers, technical details.
Removes:  marketing text, repetition, boilerplate, examples (unless required).
"""

from __future__ import annotations

import json
import re
from typing import Any

from budget.config import BudgetMode
from budget.token_counter import tokens_of

# ── Scoring patterns ──────────────────────────────────────────────────────────

_BOILERPLATE = re.compile(
    r"(?:copyright|all rights reserved|terms of service|privacy policy|"
    r"®|™|©|click here|read more|learn more|subscribe|follow us|"
    r"our mission|we are committed|world-class|best-in-class|industry-leading|"
    r"cutting-edge|state-of-the-art|revolutionary)",
    re.IGNORECASE,
)

_NUMBER_IN_LINE = re.compile(r"\b\d[\d.,_%]*\b")
_TECH_TERM = re.compile(
    r"\b(?:API|endpoint|schema|parameter|config|database|table|index|"
    r"function|method|class|module|package|version|v\d+\.\d+|"
    r"HTTP|REST|JSON|XML|SQL|regex|auth|token|key|algorithm)\b",
    re.IGNORECASE,
)
_PROCEDURE_KW = re.compile(
    r"^\s*(?:step \d|first,|second,|then,|next,|finally,|\d+\.|[a-z]\))",
    re.IGNORECASE | re.MULTILINE,
)
_REQUIREMENT_KW = re.compile(
    r"\b(?:must|shall|should|required|mandatory|critical|ensure|verify|constraint)\b",
    re.IGNORECASE,
)


def _score_line(line: str) -> int:
    if _BOILERPLATE.search(line):
        return -100
    score = 0
    if _NUMBER_IN_LINE.search(line):
        score += 4
    if _TECH_TERM.search(line):
        score += 3
    if _PROCEDURE_KW.search(line):
        score += 3
    if _REQUIREMENT_KW.search(line):
        score += 5
    return score


def _filter_content(content: str, min_score: int = 0) -> str:
    lines = content.splitlines()
    kept: list[str] = []
    for line in lines:
        s = line.strip()
        if not s:
            kept.append("")
            continue
        if _score_line(s) < min_score:
            continue
        kept.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


# ── Char limit per mode ───────────────────────────────────────────────────────

_MAX_CHARS = {
    BudgetMode.LOW:     2000,
    BudgetMode.MEDIUM:  1200,
    BudgetMode.HIGH:    600,
    BudgetMode.EXTREME: None,   # structured JSON — no char limit
}

_MIN_SCORE = {
    BudgetMode.LOW:     -100,   # only remove boilerplate
    BudgetMode.MEDIUM:  0,      # remove boilerplate + score-0 lines
    BudgetMode.HIGH:    2,      # keep only lines with score >= 2
    BudgetMode.EXTREME: None,   # structural extraction
}


def compress_rag_docs(
    docs: list[dict],
    mode: BudgetMode,
    task: str = "",
) -> tuple[list[dict], int]:
    """
    Compress RAG retrieved documents for the given budget mode.

    Each doc must have at minimum {"content": str, ...}.
    Returns: (compressed_docs, tokens_saved)
    """
    if mode == BudgetMode.OFF or not docs:
        return docs, 0

    original_tokens = tokens_of(docs)
    task_words = set(re.sub(r"[^a-z0-9]", " ", (task or "").lower()).split())

    compressed: list[dict] = []
    for doc in docs:
        content = str(doc.get("content", ""))
        if mode == BudgetMode.EXTREME:
            new_content = _structured_summary(content, task_words)
        else:
            max_chars = _MAX_CHARS[mode]
            min_score = _MIN_SCORE[mode]
            new_content = _filter_content(content, min_score)
            if max_chars:
                new_content = new_content[:max_chars]
        compressed.append({**doc, "content": new_content})

    compressed_tokens = tokens_of(compressed)
    return compressed, max(0, original_tokens - compressed_tokens)


def _structured_summary(content: str, task_words: set[str]) -> str:
    """Convert a doc to a minimal structured JSON summary."""
    facts:        list[str] = []
    requirements: list[str] = []
    numbers:      list[str] = []

    for line in content.splitlines():
        s = line.strip()
        if not s or _BOILERPLATE.search(s):
            continue
        if _NUMBER_IN_LINE.search(s):
            numbers.append(s[:150])
        if _REQUIREMENT_KW.search(s):
            requirements.append(s[:150])
        elif _TECH_TERM.search(s) or (task_words and any(w in s.lower() for w in task_words)):
            facts.append(s[:150])

    return json.dumps({
        "facts":        facts[:8],
        "requirements": requirements[:5],
        "numbers":      numbers[:5],
    }, ensure_ascii=False)
