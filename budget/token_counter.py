"""Token estimation — 1 token ≈ 4 chars (English average, no external deps)."""

from __future__ import annotations
import json


def count_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


def tokens_of(obj) -> int:
    if isinstance(obj, str):
        return count_tokens(obj)
    try:
        return count_tokens(json.dumps(obj, default=str))
    except Exception:
        return count_tokens(str(obj))
