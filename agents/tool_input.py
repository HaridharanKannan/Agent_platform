"""Side-channel broker for pausing the ReAct loop to collect user input."""

from __future__ import annotations

import asyncio
from typing import Optional


class ToolInputBroker:
    """
    Keyed by session_id (= thread_id).  run_agentic() calls request_input()
    to pause and register a pending request; the chat UI calls submit() or
    cancel() to resume execution.
    """

    def __init__(self) -> None:
        self._pending: dict[str, dict] = {}

    def request_input(
        self,
        session_id: str,
        tool_name: str,
        fields: list[dict],
        partial_args: dict,
    ) -> "asyncio.Future[dict]":
        """Register a pending request; return a Future that run_agentic() awaits."""
        loop = asyncio.get_event_loop()
        fut: asyncio.Future = loop.create_future()
        self._pending[session_id] = {
            "tool_name": tool_name,
            "fields": fields,
            "partial_args": dict(partial_args),
            "future": fut,
        }
        return fut

    def get_pending(self, session_id: str) -> Optional[dict]:
        """Return pending request info (without the Future) or None."""
        req = self._pending.get(session_id)
        if not req:
            return None
        if req["future"].done():
            self._pending.pop(session_id, None)
            return None
        return {k: v for k, v in req.items() if k != "future"}

    def submit(self, session_id: str, values: dict) -> None:
        """Called by chat UI on form submit — resumes run_agentic() with user values."""
        req = self._pending.pop(session_id, None)
        if req and not req["future"].done():
            req["future"].set_result(values)

    def cancel(self, session_id: str) -> None:
        """Called when user skips or chat panel closes — resumes with empty values."""
        req = self._pending.pop(session_id, None)
        if req and not req["future"].done():
            req["future"].set_result({})


tool_input_broker = ToolInputBroker()
