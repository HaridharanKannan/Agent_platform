"""Short-term in-process conversation memory (per session)."""

from __future__ import annotations

from collections import deque
from typing import List, Optional

from config import settings


class ShortTermMemory:
    """Ring-buffer of recent messages for one conversation thread."""

    def __init__(self, max_messages: int | None = None):
        self._max = max_messages or settings.memory.max_short_term_messages
        self._messages: deque[dict] = deque(maxlen=self._max)

    def add(self, role: str, content: str, metadata: Optional[dict] = None) -> None:
        self._messages.append({
            "role": role,
            "content": content,
            "metadata": metadata or {},
        })

    def get_messages(self) -> List[dict]:
        return list(self._messages)

    def get_context_window(self, n: int | None = None) -> List[dict]:
        msgs = list(self._messages)
        return msgs[-n:] if n else msgs

    def clear(self) -> None:
        self._messages.clear()

    def to_ollama_format(self) -> List[dict]:
        return [{"role": m["role"], "content": m["content"]} for m in self._messages]

    def __len__(self) -> int:
        return len(self._messages)
