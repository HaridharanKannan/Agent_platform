"""Context Window & Token Management Service.

Provides token estimation, per-category context breakdown, utilisation
snapshots, forecasting, and optimisation recommendations for every
session without blocking the main execution path.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from loguru import logger

from database.init_db import get_connection

# ── Model context-window catalogue (tokens) ──────────────────────────────────
# Fallback sizes for common Ollama model families.
_MODEL_CTX: dict[str, int] = {
    "llama3.2":          131072,
    "llama3.1":          131072,
    "llama3":             8192,
    "llama2":             4096,
    "mistral":            32768,
    "mixtral":            32768,
    "gemma2":              8192,
    "gemma":               8192,
    "qwen2.5":           131072,
    "qwen2":              32768,
    "qwen":                8192,
    "phi3":              131072,
    "phi":                 2048,
    "codellama":          16384,
    "deepseek-coder":     16384,
    "deepseek":           32768,
    "command-r":         131072,
    "aya":                 8192,
    "vicuna":              4096,
    "default":           131072,
}

def _ctx_for_model(model: str) -> int:
    """Return max context tokens for a given model name."""
    m = model.lower()
    for key, size in _MODEL_CTX.items():
        if key in m:
            return size
    return _MODEL_CTX["default"]


def estimate_tokens(text: str) -> int:
    """Approximate token count: ~4 chars per token (GPT-standard heuristic)."""
    if not text:
        return 0
    return max(1, len(text) // 4)


def _hash_content(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()[:16]


# ── System-prompt baseline (estimated once per model) ───────────────────────
_SYSTEM_PROMPT_ESTIMATE = 350   # tokens — conservative baseline


class ContextManager:
    """Central service for context-window state and token analytics."""

    # ------------------------------------------------------------------ #
    # Core breakdown                                                       #
    # ------------------------------------------------------------------ #

    async def get_context_breakdown(
        self,
        session_id: str,
        user_id: int,
        model_name: str = "",
        thread_id: str = "",
    ) -> dict:
        """Return a complete context breakdown for the given session."""
        model = model_name or await self._current_model(session_id)
        max_ctx = _ctx_for_model(model)

        # Fetch messages for this session / thread
        messages = await self._fetch_messages(session_id, user_id, thread_id)

        user_tokens      = 0
        assistant_tokens = 0
        for msg in messages:
            t = estimate_tokens(msg.get("content", ""))
            if msg.get("role") == "user":
                user_tokens += t
            elif msg.get("role") == "assistant":
                assistant_tokens += t

        # Tool calls / results embedded in messages (stored in metadata JSON)
        tool_tokens = await self._estimate_tool_tokens(session_id)
        memory_tokens, rag_tokens, mcp_tokens = await self._estimate_context_layer_tokens(
            session_id, user_id
        )

        system_tokens = _SYSTEM_PROMPT_ESTIMATE
        total_used = (
            system_tokens + user_tokens + assistant_tokens
            + tool_tokens + memory_tokens + rag_tokens + mcp_tokens
        )
        remaining = max(0, max_ctx - total_used)
        utilization = round(total_used / max_ctx * 100, 1) if max_ctx else 0.0

        return {
            "model_name":               model,
            "max_context_tokens":       max_ctx,
            "tokens_used":              total_used,
            "tokens_remaining":         remaining,
            "context_utilization_pct":  utilization,
            "breakdown": {
                "system_prompt_tokens":      system_tokens,
                "user_messages_tokens":      user_tokens,
                "assistant_messages_tokens": assistant_tokens,
                "tool_calls_tokens":         tool_tokens,
                "memory_tokens":             memory_tokens,
                "rag_tokens":               rag_tokens,
                "mcp_tokens":               mcp_tokens,
            },
            "message_count": len(messages),
            "session_id":    session_id,
            "timestamp":     datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------ #
    # Forecasting                                                          #
    # ------------------------------------------------------------------ #

    async def get_token_forecast(
        self,
        session_id: str,
        user_id: int,
        model_name: str = "",
        thread_id: str = "",
    ) -> dict:
        """Estimate remaining interactions before context exhaustion."""
        bd = await self.get_context_breakdown(session_id, user_id, model_name, thread_id)
        remaining = bd["tokens_remaining"]
        msg_count = max(1, bd["message_count"])
        avg_tokens_per_exchange = bd["tokens_used"] / max(1, msg_count)

        if avg_tokens_per_exchange <= 0:
            avg_tokens_per_exchange = 400

        messages_remaining = int(remaining / avg_tokens_per_exchange)
        pct = bd["context_utilization_pct"]

        if pct < 50:
            status = "healthy"
        elif pct < 75:
            status = "moderate"
        elif pct < 90:
            status = "warning"
        else:
            status = "critical"

        return {
            "messages_remaining":       messages_remaining,
            "avg_tokens_per_exchange":  round(avg_tokens_per_exchange, 0),
            "tokens_remaining":         remaining,
            "utilization_pct":          pct,
            "status":                   status,
            "recommended_action":       self._recommend_action(pct),
            "context_exhaustion_eta":   (
                "~" + str(messages_remaining) + " messages"
                if messages_remaining < 1000 else "far future"
            ),
        }

    # ------------------------------------------------------------------ #
    # Optimisation engine                                                  #
    # ------------------------------------------------------------------ #

    async def get_optimisation_plan(
        self,
        session_id: str,
        user_id: int,
        model_name: str = "",
    ) -> dict:
        """Return a concrete optimisation plan before the next LLM call."""
        bd = await self.get_context_breakdown(session_id, user_id, model_name)
        pct = bd["context_utilization_pct"]
        remaining = bd["tokens_remaining"]
        used = bd["tokens_used"]

        actions = []
        if pct >= 95:
            actions.append({"priority": 1, "action": "switch_to_compact",
                            "description": "Context critically full — switch to compacted memory now."})
        elif pct >= 85:
            actions.append({"priority": 2, "action": "compress",
                            "description": "Compress conversation history (abstractive strategy recommended)."})
        elif pct >= 70:
            actions.append({"priority": 3, "action": "summarize",
                            "description": "Summarise older turns to free context headroom."})
        elif pct >= 50:
            actions.append({"priority": 4, "action": "archive",
                            "description": "Archive low-importance messages to long-term store."})
        else:
            actions.append({"priority": 5, "action": "no_action",
                            "description": "Context healthy — no optimisation required."})

        return {
            "current_tokens":          used,
            "available_tokens":        remaining,
            "utilization_pct":         pct,
            "predicted_response_tokens": 512,
            "recommended_action":      actions[0]["action"] if actions else "no_action",
            "actions":                 actions,
            "breakdown":               bd["breakdown"],
        }

    # ------------------------------------------------------------------ #
    # Snapshots                                                            #
    # ------------------------------------------------------------------ #

    async def save_snapshot(
        self,
        session_id: str,
        user_id: int,
        model_name: str = "",
        thread_id: str = "",
    ) -> str:
        """Persist a context snapshot and return its ID."""
        bd = await self.get_context_breakdown(session_id, user_id, model_name, thread_id)
        snap_id = str(uuid.uuid4())
        bk = bd["breakdown"]
        try:
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO context_snapshots
                       (snapshot_id, session_id, user_id, model_name,
                        max_context_tokens, tokens_used, tokens_remaining,
                        utilization_pct, system_tokens, user_msg_tokens,
                        assistant_msg_tokens, tool_tokens, memory_tokens,
                        rag_tokens, mcp_tokens, snapshot_data)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (snap_id, session_id, user_id, bd["model_name"],
                     bd["max_context_tokens"], bd["tokens_used"],
                     bd["tokens_remaining"], bd["context_utilization_pct"],
                     bk["system_prompt_tokens"], bk["user_messages_tokens"],
                     bk["assistant_messages_tokens"], bk["tool_calls_tokens"],
                     bk["memory_tokens"], bk["rag_tokens"], bk["mcp_tokens"],
                     json.dumps(bd)),
                )
                await db.commit()
        except Exception as exc:
            logger.warning(f"ContextManager.save_snapshot: {exc}")
        return snap_id

    async def list_snapshots(
        self,
        session_id: str,
        user_id: int,
        limit: int = 50,
    ) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT snapshot_id, model_name, max_context_tokens, tokens_used,
                          tokens_remaining, utilization_pct, created_at
                   FROM context_snapshots
                   WHERE session_id=? AND user_id=?
                   ORDER BY created_at DESC LIMIT ?""",
                (session_id, user_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_snapshot_history(
        self,
        user_id: int,
        hours: int = 24,
    ) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT snapshot_id, session_id, model_name, tokens_used,
                          utilization_pct, created_at
                   FROM context_snapshots
                   WHERE user_id=?
                     AND created_at >= datetime('now', ?)
                   ORDER BY created_at DESC LIMIT 500""",
                (user_id, f"-{hours} hours"),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Memory growth analytics                                              #
    # ------------------------------------------------------------------ #

    async def get_memory_analytics(self, user_id: int, days: int = 30) -> dict:
        """Aggregate memory growth statistics across all types."""
        async with get_connection() as db:
            # Message growth by day
            cur = await db.execute(
                """SELECT date(created_at) AS day,
                          COUNT(*) AS messages,
                          SUM(LENGTH(content)/4) AS est_tokens
                   FROM chat_history
                   WHERE user_id=? AND created_at >= datetime('now', ?)
                   GROUP BY day ORDER BY day""",
                (user_id, f"-{days} days"),
            )
            daily_growth = [dict(r) for r in await cur.fetchall()]

            # Total token estimates per role
            cur = await db.execute(
                """SELECT role, COUNT(*) AS cnt,
                          SUM(LENGTH(content)/4) AS est_tokens
                   FROM chat_history WHERE user_id=?
                   GROUP BY role""",
                (user_id,),
            )
            by_role = [dict(r) for r in await cur.fetchall()]

            # Memory versions compression ratios
            cur = await db.execute(
                """SELECT strategy, AVG(compression_ratio) AS avg_ratio,
                          COUNT(*) AS cnt
                   FROM memory_versions WHERE user_id=?
                   GROUP BY strategy""",
                (user_id,),
            )
            by_strategy = [dict(r) for r in await cur.fetchall()]

        return {
            "daily_growth":   daily_growth,
            "by_role":        by_role,
            "by_strategy":    by_strategy,
        }

    # ------------------------------------------------------------------ #
    # Platform-level context overview (admin)                              #
    # ------------------------------------------------------------------ #

    async def get_platform_context_overview(self) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT COUNT(*) AS total_snapshots,
                          AVG(utilization_pct) AS avg_utilization,
                          MAX(utilization_pct) AS peak_utilization,
                          AVG(tokens_used) AS avg_tokens_used
                   FROM context_snapshots
                   WHERE created_at >= datetime('now','-24 hours')"""
            )
            snap_row = dict(await cur.fetchone())

            cur = await db.execute(
                "SELECT COUNT(*) AS total_versions FROM memory_versions WHERE is_active=1"
            )
            ver_row = dict(await cur.fetchone())

            cur = await db.execute(
                """SELECT AVG(compression_ratio) AS avg_compression
                   FROM memory_versions WHERE strategy != 'raw'"""
            )
            comp_row = dict(await cur.fetchone())

        return {
            **snap_row,
            **ver_row,
            "avg_compression_ratio": comp_row.get("avg_compression") or 1.0,
        }

    # ------------------------------------------------------------------ #
    # Internal helpers                                                     #
    # ------------------------------------------------------------------ #

    async def _fetch_messages(
        self, session_id: str, user_id: int, thread_id: str = ""
    ) -> list[dict]:
        async with get_connection() as db:
            if thread_id:
                cur = await db.execute(
                    """SELECT role, content FROM chat_history
                       WHERE thread_id=? ORDER BY created_at""",
                    (thread_id,),
                )
            else:
                cur = await db.execute(
                    """SELECT role, content FROM chat_history
                       WHERE session_id=? AND user_id=?
                       ORDER BY created_at DESC LIMIT 200""",
                    (session_id, user_id),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def _estimate_tool_tokens(self, session_id: str) -> int:
        """Sum tool-call metadata tokens for a session."""
        try:
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT metadata FROM chat_history
                       WHERE session_id=? AND metadata != '{}'""",
                    (session_id,),
                )
                rows = await cur.fetchall()
            total = 0
            for r in rows:
                meta = json.loads(r["metadata"] or "{}")
                tools = meta.get("tool_calls", []) or meta.get("tool_results", [])
                total += estimate_tokens(json.dumps(tools))
            return total
        except Exception:
            return 0

    async def _estimate_context_layer_tokens(
        self, session_id: str, user_id: int
    ) -> tuple[int, int, int]:
        """Rough token estimate for memory/RAG/MCP injected context."""
        try:
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT COUNT(*) AS cnt FROM semantic_memories WHERE user_id=? AND status='active'",
                    (user_id,),
                )
                fact_cnt = (await cur.fetchone())["cnt"]
        except Exception:
            fact_cnt = 0

        memory_tokens = fact_cnt * 25       # ~25 tokens per fact injected
        rag_tokens    = 0                   # tracked separately per query
        mcp_tokens    = 0
        return memory_tokens, rag_tokens, mcp_tokens

    async def _current_model(self, session_id: str) -> str:
        """Look up the most recently used model for the session from llm_metrics."""
        try:
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT model_name FROM llm_metrics
                       WHERE session_id=? ORDER BY created_at DESC LIMIT 1""",
                    (session_id,),
                )
                row = await cur.fetchone()
            return row["model_name"] if row else "default"
        except Exception:
            return "default"

    @staticmethod
    def _recommend_action(pct: float) -> str:
        if pct >= 95:
            return "switch_to_compact"
        if pct >= 85:
            return "compress"
        if pct >= 70:
            return "summarize"
        if pct >= 50:
            return "archive"
        return "no_action"


context_manager = ContextManager()
