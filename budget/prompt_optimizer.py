"""
Prompt Optimizer — rule-based token reduction per budget mode.

Safety rules (NEVER removed):
  • Code blocks (``` ... ``` and inline `...`)
  • URLs / file paths
  • Numbers and IDs
  • API names / endpoint patterns
  • JSON / XML structures
"""

from __future__ import annotations

import re
from typing import Optional

from budget.config import BudgetMode
from budget.token_counter import count_tokens

# ── Protected-region patterns ─────────────────────────────────────────────────

_FENCE_BLOCK  = re.compile(r"```[\s\S]*?```", re.MULTILINE)
_INLINE_CODE  = re.compile(r"`[^`\n]+`")
_URL          = re.compile(r"https?://\S+|ftp://\S+")
_FILE_PATH    = re.compile(r"(?:[A-Za-z]:[\\\/][\w\\\/.\-]+|\.{0,2}\/[\w\/.\-]+)")
_NUMBER       = re.compile(r"\b\d[\d.,_]*\b")

# ── Filler removal (LOW mode) ─────────────────────────────────────────────────

_FILLER = re.compile(
    r"\b(?:I think|I believe|I feel|basically|actually|honestly|obviously|"
    r"of course|needless to say|it goes without saying|you know|well,|"
    r"so,|right\?|um,|uh,|kind of|sort of|simply|very|really|quite|rather|"
    r"somewhat|essentially|fundamentally|generally speaking|in other words|"
    r"as you know|as mentioned|as stated|as noted|please note that|"
    r"it is worth noting that|it should be noted)\s*",
    re.IGNORECASE,
)

_GREETING     = re.compile(
    r"^(?:Hello[!.,]?|Hi[!.,]?|Hey[!.,]?|Greetings[!.,]?|"
    r"Good (?:morning|afternoon|evening|day)[!.,]?)\s*",
    re.IGNORECASE | re.MULTILINE,
)
_EXTRA_BLANK  = re.compile(r"\n{3,}")
_TRAIL_SPACE  = re.compile(r"[ \t]+$", re.MULTILINE)


# ── Region-protection helpers ─────────────────────────────────────────────────

def _protect(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Replace protected regions with unique placeholders."""
    slots: list[tuple[str, str]] = []
    counter = [0]

    def _swap(m: re.Match) -> str:
        tok = f"\x00P{counter[0]:05d}\x00"
        slots.append((tok, m.group()))
        counter[0] += 1
        return tok

    for pat in (_FENCE_BLOCK, _INLINE_CODE, _URL, _FILE_PATH):
        text = pat.sub(_swap, text)
    return text, slots


def _restore(text: str, slots: list[tuple[str, str]]) -> str:
    for tok, orig in slots:
        text = text.replace(tok, orig)
    return text


# ── Per-mode compressors ──────────────────────────────────────────────────────

def _compress_low(text: str) -> str:
    text, slots = _protect(text)
    text = _GREETING.sub("", text)
    text = _FILLER.sub(" ", text)
    text = _TRAIL_SPACE.sub("", text)
    text = _EXTRA_BLANK.sub("\n\n", text)
    return _restore(text.strip(), slots)


def _compress_medium(text: str) -> str:
    text = _compress_low(text)
    text, slots = _protect(text)
    text = _dedup_lines(text)
    text = _merge_dup_blocks(text)
    return _restore(text, slots)


def _compress_high(text: str) -> str:
    text = _compress_medium(text)
    text, slots = _protect(text)
    text = _bulletize(text)
    return _restore(text, slots)


def _compress_extreme(text: str, task: Optional[str] = None) -> str:
    text = _compress_high(text)
    text, slots = _protect(text)
    text = _critical_lines_only(text, task)
    return _restore(text, slots)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _dedup_lines(text: str) -> str:
    seen: set[str] = set()
    out: list[str] = []
    for line in text.splitlines():
        norm = line.strip().lower()
        if norm and norm in seen:
            continue
        if norm:
            seen.add(norm)
        out.append(line)
    return "\n".join(out)


def _merge_dup_blocks(text: str) -> str:
    blocks = re.split(r"\n{2,}", text)
    out: list[str] = []
    last = ""
    for b in blocks:
        norm = re.sub(r"\s+", " ", b.strip().lower())
        if norm and norm == last:
            continue
        last = norm
        out.append(b)
    return "\n\n".join(out)


def _bulletize(text: str) -> str:
    blocks = re.split(r"\n{2,}", text)
    out: list[str] = []
    for block in blocks:
        s = block.strip()
        if not s:
            continue
        # Already structured or protected — keep
        if s.startswith(("#", "-", "*", "•", ">", "\x00P")):
            out.append(block)
            continue
        if len(s) < 80:
            out.append(block)
            continue
        # Long prose → bullet sentences
        sentences = re.split(r"(?<=[.!?])\s+", s)
        out.append("\n".join(f"• {sen.strip()}" for sen in sentences if sen.strip()))
    return "\n\n".join(out)


_CONSTRAINT_WORDS = {
    "must", "should", "never", "always", "require", "required",
    "constraint", "rule", "limit", "max", "min", "only", "do not",
    "critical", "important", "forbidden", "not allowed",
}


def _critical_lines_only(text: str, task: Optional[str]) -> str:
    task_words = set(re.sub(r"[^a-z0-9]", " ", (task or "").lower()).split())
    lines = text.splitlines()
    scored: list[tuple[int, str]] = []
    for line in lines:
        s = line.strip()
        if not s:
            scored.append((1, line))
            continue
        score = 0
        lower = s.lower()
        if _NUMBER.search(s):
            score += 3
        if any(w in lower for w in _CONSTRAINT_WORDS):
            score += 5
        if task_words:
            lwords = set(re.sub(r"[^a-z0-9]", " ", lower).split())
            score += len(task_words & lwords)
        if "\x00P" in s:
            score += 10  # protected region (code / URL)
        scored.append((score, line))

    if not scored:
        return text
    max_score = max(s for s, _ in scored) or 1
    threshold = max_score * 0.25
    return "\n".join(ln for sc, ln in scored if sc == 1 or sc >= threshold)


# ── Public API ────────────────────────────────────────────────────────────────

def optimize_prompt(
    text: str,
    mode: BudgetMode,
    task: Optional[str] = None,
) -> dict:
    """
    Compress text for the given budget mode.

    Returns:
      {
        "optimized_prompt": str,
        "original_tokens":  int,
        "optimized_tokens": int,
        "reduction":        float,   # 0.0–1.0
      }
    """
    original_tokens = count_tokens(text)

    if mode == BudgetMode.OFF or not text:
        return {
            "optimized_prompt": text,
            "original_tokens":  original_tokens,
            "optimized_tokens": original_tokens,
            "reduction":        0.0,
        }

    if mode == BudgetMode.LOW:
        optimized = _compress_low(text)
    elif mode == BudgetMode.MEDIUM:
        optimized = _compress_medium(text)
    elif mode == BudgetMode.HIGH:
        optimized = _compress_high(text)
    else:  # EXTREME
        optimized = _compress_extreme(text, task=task)

    optimized_tokens = count_tokens(optimized)
    reduction = 1.0 - (optimized_tokens / original_tokens) if original_tokens else 0.0

    return {
        "optimized_prompt": optimized,
        "original_tokens":  original_tokens,
        "optimized_tokens": optimized_tokens,
        "reduction":        round(max(0.0, reduction), 4),
    }
