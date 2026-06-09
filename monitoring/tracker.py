"""
Agent, MCP, and LLM execution trackers.

All recording is fire-and-forget (asyncio.ensure_future) so none of
the tracked code paths are blocked waiting for DB writes.
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from loguru import logger


# ── Agent tracker ────────────────────────────────────────────────────────

class AgentTracker:
    """Records agent execution lifecycle to agent_exec_metrics."""

    async def record_start(
        self,
        agent_name: str,
        session_id: str = "",
        user_id: int = 0,
    ) -> str:
        exec_id = str(uuid.uuid4())
        asyncio.ensure_future(self._write_start(exec_id, agent_name, session_id, user_id))
        return exec_id

    async def record_end(
        self,
        exec_id: str,
        status: str = "success",
        tokens_input: int = 0,
        tokens_output: int = 0,
        tools_called: list | None = None,
        error_msg: str = "",
    ) -> None:
        asyncio.ensure_future(self._write_end(
            exec_id, status, tokens_input, tokens_output,
            tools_called or [], error_msg,
        ))

    @asynccontextmanager
    async def track(self, agent_name: str, session_id: str = "", user_id: int = 0):
        """Async context manager — records start on enter, end on exit."""
        exec_id = await self.record_start(agent_name, session_id, user_id)
        status = "success"
        error_msg = ""
        try:
            yield exec_id
        except Exception as exc:
            status = "error"
            error_msg = str(exc)
            raise
        finally:
            await self.record_end(exec_id, status=status, error_msg=error_msg)

    async def _write_start(
        self, exec_id: str, agent_name: str, session_id: str, user_id: int
    ) -> None:
        try:
            from database.init_db import get_connection
            ts = datetime.now(timezone.utc).isoformat()
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO agent_exec_metrics
                       (execution_id, agent_name, session_id, user_id, start_time, status)
                       VALUES (?, ?, ?, ?, ?, 'running')""",
                    (exec_id, agent_name, session_id, user_id, ts),
                )
                await db.commit()
        except Exception as exc:
            logger.debug(f"AgentTracker write_start: {exc}")

    async def _write_end(
        self,
        exec_id: str,
        status: str,
        tokens_input: int,
        tokens_output: int,
        tools_called: list,
        error_msg: str,
    ) -> None:
        try:
            from database.init_db import get_connection
            ts = datetime.now(timezone.utc).isoformat()
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT start_time FROM agent_exec_metrics WHERE execution_id=?",
                    (exec_id,),
                )
                row = await cur.fetchone()
                duration_ms = 0
                if row and row[0]:
                    try:
                        start = datetime.fromisoformat(row[0].replace("Z", "+00:00"))
                        end = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                        duration_ms = int((end - start).total_seconds() * 1000)
                    except Exception:
                        pass
                await db.execute(
                    """UPDATE agent_exec_metrics
                       SET end_time=?, duration_ms=?, status=?,
                           tokens_input=?, tokens_output=?,
                           tools_called=?, error_msg=?
                       WHERE execution_id=?""",
                    (ts, duration_ms, status, tokens_input, tokens_output,
                     json.dumps(tools_called), error_msg, exec_id),
                )
                await db.commit()
        except Exception as exc:
            logger.debug(f"AgentTracker write_end: {exc}")

    async def get_stats(self, hours: int = 24) -> dict:
        try:
            from database.init_db import get_connection
            window = f"-{hours} hours"
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT
                        COUNT(*) as total,
                        SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success,
                        SUM(CASE WHEN status='error' THEN 1 ELSE 0 END) as errors,
                        AVG(CASE WHEN status='success' THEN duration_ms END) as avg_ms,
                        MAX(duration_ms) as max_ms,
                        SUM(tokens_input) as total_tokens_in,
                        SUM(tokens_output) as total_tokens_out
                       FROM agent_exec_metrics
                       WHERE created_at >= datetime('now', ?)""",
                    (window,),
                )
                summary = dict(await cur.fetchone())

                cur = await db.execute(
                    """SELECT agent_name,
                        COUNT(*) as runs,
                        ROUND(AVG(duration_ms)) as avg_ms,
                        SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success
                       FROM agent_exec_metrics
                       WHERE created_at >= datetime('now', ?)
                       GROUP BY agent_name ORDER BY runs DESC""",
                    (window,),
                )
                by_agent = [dict(r) for r in await cur.fetchall()]

                cur = await db.execute(
                    """SELECT * FROM agent_exec_metrics
                       WHERE created_at >= datetime('now', ?)
                       ORDER BY created_at DESC LIMIT 100""",
                    (window,),
                )
                recent = [dict(r) for r in await cur.fetchall()]

            return {"summary": summary, "by_agent": by_agent, "recent": recent}
        except Exception as exc:
            logger.warning(f"AgentTracker get_stats: {exc}")
            return {"summary": {}, "by_agent": [], "recent": []}

    async def get_hourly_trend(self, hours: int = 24) -> list:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT
                        strftime('%Y-%m-%d %H:00', created_at) AS hour,
                        COUNT(*) AS runs,
                        SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) AS success
                       FROM agent_exec_metrics
                       WHERE created_at >= datetime('now', ?)
                       GROUP BY hour ORDER BY hour""",
                    (f"-{hours} hours",),
                )
                return [dict(r) for r in await cur.fetchall()]
        except Exception as exc:
            logger.debug(f"AgentTracker hourly_trend: {exc}")
            return []


# ── MCP tracker ──────────────────────────────────────────────────────────

class MCPTracker:
    """Records MCP tool call latency and outcome to mcp_exec_metrics."""

    async def record(
        self,
        server_name: str,
        tool_name: str,
        execution_time_ms: int,
        success: bool,
        error_message: str = "",
        session_id: str = "",
        user_id: int = 0,
    ) -> None:
        asyncio.ensure_future(self._write(
            server_name, tool_name, execution_time_ms,
            success, error_message, session_id, user_id,
        ))

    async def _write(
        self,
        server: str,
        tool: str,
        duration: int,
        success: bool,
        error: str,
        session_id: str,
        user_id: int,
    ) -> None:
        try:
            from database.init_db import get_connection
            exec_id = str(uuid.uuid4())
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO mcp_exec_metrics
                       (exec_id, mcp_server, tool_name, session_id, user_id,
                        execution_time_ms, success, error_message)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (exec_id, server, tool, session_id, user_id,
                     duration, 1 if success else 0, error),
                )
                await db.commit()
        except Exception as exc:
            logger.debug(f"MCPTracker write: {exc}")

    async def get_stats(self, hours: int = 24) -> dict:
        try:
            from database.init_db import get_connection
            window = f"-{hours} hours"
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT
                        COUNT(*) as total,
                        SUM(success) as success_count,
                        COUNT(*) - SUM(success) as error_count,
                        ROUND(AVG(execution_time_ms)) as avg_ms,
                        MAX(execution_time_ms) as max_ms,
                        MIN(execution_time_ms) as min_ms
                       FROM mcp_exec_metrics
                       WHERE created_at >= datetime('now', ?)""",
                    (window,),
                )
                summary = dict(await cur.fetchone())

                cur = await db.execute(
                    """SELECT tool_name, mcp_server,
                        COUNT(*) as calls,
                        ROUND(AVG(execution_time_ms)) as avg_ms,
                        SUM(success) as success_count,
                        COUNT(*) - SUM(success) as error_count
                       FROM mcp_exec_metrics
                       WHERE created_at >= datetime('now', ?)
                       GROUP BY tool_name, mcp_server
                       ORDER BY calls DESC LIMIT 30""",
                    (window,),
                )
                by_tool = [dict(r) for r in await cur.fetchall()]

                cur = await db.execute(
                    """SELECT * FROM mcp_exec_metrics
                       WHERE created_at >= datetime('now', ?)
                       ORDER BY created_at DESC LIMIT 100""",
                    (window,),
                )
                recent = [dict(r) for r in await cur.fetchall()]

            return {"summary": summary, "by_tool": by_tool, "recent": recent}
        except Exception as exc:
            logger.warning(f"MCPTracker get_stats: {exc}")
            return {"summary": {}, "by_tool": [], "recent": []}

    async def get_slowest_tools(self, limit: int = 10, hours: int = 24) -> list:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT tool_name, mcp_server,
                        ROUND(AVG(execution_time_ms)) as avg_ms,
                        MAX(execution_time_ms) as max_ms,
                        COUNT(*) as calls
                       FROM mcp_exec_metrics
                       WHERE created_at >= datetime('now', ?)
                       GROUP BY tool_name, mcp_server
                       ORDER BY avg_ms DESC LIMIT ?""",
                    (f"-{hours} hours", limit),
                )
                return [dict(r) for r in await cur.fetchall()]
        except Exception:
            return []

    async def get_failure_trend(self, hours: int = 24) -> list:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT
                        strftime('%Y-%m-%d %H:00', created_at) AS hour,
                        COUNT(*) as calls,
                        COUNT(*) - SUM(success) as errors
                       FROM mcp_exec_metrics
                       WHERE created_at >= datetime('now', ?)
                       GROUP BY hour ORDER BY hour""",
                    (f"-{hours} hours",),
                )
                return [dict(r) for r in await cur.fetchall()]
        except Exception:
            return []


# ── LLM tracker ──────────────────────────────────────────────────────────

class LLMTracker:
    """Records LLM inference latency and token counts to llm_metrics."""

    async def record(
        self,
        model_name: str,
        response_time_ms: int,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        success: bool = True,
        session_id: str = "",
        provider: str = "ollama",
    ) -> None:
        asyncio.ensure_future(self._write(
            model_name, response_time_ms, prompt_tokens,
            completion_tokens, success, session_id, provider,
        ))

    async def _write(
        self,
        model: str,
        duration: int,
        prompt_tokens: int,
        completion_tokens: int,
        success: bool,
        session_id: str,
        provider: str,
    ) -> None:
        try:
            from database.init_db import get_connection
            req_id = str(uuid.uuid4())
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO llm_metrics
                       (request_id, model_name, provider, prompt_tokens,
                        completion_tokens, response_time_ms, success, session_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (req_id, model, provider, prompt_tokens,
                     completion_tokens, duration, 1 if success else 0, session_id),
                )
                await db.commit()
        except Exception as exc:
            logger.debug(f"LLMTracker write: {exc}")

    async def get_stats(self, hours: int = 24) -> dict:
        try:
            from database.init_db import get_connection
            window = f"-{hours} hours"
            async with get_connection() as db:
                cur = await db.execute(
                    """SELECT
                        COUNT(*) as total_requests,
                        SUM(success) as success_count,
                        ROUND(AVG(response_time_ms)) as avg_response_ms,
                        MAX(response_time_ms) as max_response_ms,
                        SUM(prompt_tokens) as total_prompt_tokens,
                        SUM(completion_tokens) as total_completion_tokens,
                        SUM(prompt_tokens + completion_tokens) as total_tokens
                       FROM llm_metrics
                       WHERE created_at >= datetime('now', ?)""",
                    (window,),
                )
                summary = dict(await cur.fetchone())

                cur = await db.execute(
                    """SELECT model_name,
                        COUNT(*) as requests,
                        ROUND(AVG(response_time_ms)) as avg_ms,
                        SUM(prompt_tokens) as prompt_tokens,
                        SUM(completion_tokens) as completion_tokens
                       FROM llm_metrics
                       WHERE created_at >= datetime('now', ?)
                       GROUP BY model_name ORDER BY requests DESC""",
                    (window,),
                )
                by_model = [dict(r) for r in await cur.fetchall()]

                cur = await db.execute(
                    """SELECT
                        strftime('%Y-%m-%d %H:00', created_at) AS hour,
                        COUNT(*) AS requests,
                        ROUND(AVG(response_time_ms)) AS avg_ms,
                        SUM(prompt_tokens + completion_tokens) AS tokens
                       FROM llm_metrics
                       WHERE created_at >= datetime('now', ?)
                       GROUP BY hour ORDER BY hour""",
                    (window,),
                )
                hourly = [dict(r) for r in await cur.fetchall()]

                cur = await db.execute(
                    """SELECT * FROM llm_metrics
                       WHERE created_at >= datetime('now', ?)
                       ORDER BY created_at DESC LIMIT 50""",
                    (window,),
                )
                recent = [dict(r) for r in await cur.fetchall()]

            return {"summary": summary, "by_model": by_model,
                    "hourly": hourly, "recent": recent}
        except Exception as exc:
            logger.warning(f"LLMTracker get_stats: {exc}")
            return {"summary": {}, "by_model": [], "hourly": [], "recent": []}


# ── Singletons ───────────────────────────────────────────────────────────

agent_tracker = AgentTracker()
mcp_tracker = MCPTracker()
llm_tracker = LLMTracker()
