"""LangGraph workflow: main orchestration graph."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import AsyncGenerator, Optional

from loguru import logger
from langgraph.graph import StateGraph, END, START
from langgraph.types import Command

from agents.state import AgentState
<<<<<<< HEAD
from budget.middleware import budget_processor_node
=======
>>>>>>> origin/main
from agents.planner import planner_node
from agents.researcher import researcher_node
from agents.coder import coder_node
from agents.document_agent import document_agent_node
from agents.approval_node import approval_node
from agents.custom_agent import custom_agent_node
from agents.ansa_agent import ansa_agent_node
<<<<<<< HEAD
from agents.animator_agent import animator_agent_node
from agents.cae_orchestrator import cae_orchestrator_node
=======
>>>>>>> origin/main
from config import BASE_DIR, settings


# ------------------------------------------------------------------
# Memory nodes (load before reasoning, save after formatting)
# ------------------------------------------------------------------

async def memory_load_node(state: AgentState) -> dict:
    """L1-L5: load all memory layers and attach them to state."""
<<<<<<< HEAD
    logger.info(f"[memory_load] starting sid={state.get('session_id','')[:8]}")
=======
>>>>>>> origin/main
    try:
        from memory.memory_service import memory_service
        ctx = await memory_service.load_agent_context(
            session_id=state.get("session_id", ""),
            user_id=state.get("user_id", 0),
            task=state.get("task", ""),
            workspace=state.get("workspace", "default"),
        )
        return {"memory_context": ctx}
    except Exception as exc:
        logger.warning(f"memory_load_node error (non-fatal): {exc}")
        return {"memory_context": {}}


async def memory_save_node(state: AgentState) -> dict:
    """Fire-and-forget memory save — doesn't block the response stream."""
    import asyncio

    async def _save():
        try:
            from memory.memory_service import memory_service
            await memory_service.save_agent_context(
                session_id=state.get("session_id", ""),
                user_id=state.get("user_id", 0),
                task=state.get("task", ""),
                response=state.get("final_response", ""),
                tool_results=state.get("tool_results", []),
                workspace=state.get("workspace", "default"),
            )
        except Exception as exc:
            logger.warning(f"memory_save_node error (non-fatal): {exc}")

    asyncio.ensure_future(_save())   # runs in background, does not delay response
    return {}


# ------------------------------------------------------------------
# Response formatter node
# ------------------------------------------------------------------

async def response_formatter_node(state: AgentState) -> dict:
    """Finalize the response, add to messages list."""
    from langchain_core.messages import AIMessage

    response = state.get("final_response", "")
    if not response:
        errors = state.get("errors", [])
        if errors:
            response = f"The agent encountered errors:\n" + "\n".join(errors)
        else:
            response = "Task completed. No specific output was generated."

    approved = state.get("approved", True)
    decision = state.get("approval_decision", "")

    if decision == "reject":
        response = "Action was rejected by the user. No changes were made."

    return {
        "final_response": response,
        "messages": [{"role": "assistant", "content": response}],
    }


# ------------------------------------------------------------------
# Error handler node
# ------------------------------------------------------------------

async def error_node(state: AgentState) -> dict:
    errors = state.get("errors", [])
    response = "An error occurred during processing:\n" + "\n".join(errors)
    return {"final_response": response}


# ------------------------------------------------------------------
# Routing functions
# ------------------------------------------------------------------

<<<<<<< HEAD
_BUILTIN_AGENTS = {
    "researcher", "coder", "document_agent",
    "ansa_agent", "animator_agent", "cae_orchestrator",
}
=======
_BUILTIN_AGENTS = {"researcher", "coder", "document_agent", "ansa_agent"}
>>>>>>> origin/main


def route_after_memory_load(state: AgentState) -> str:
    """
    When the user explicitly selected an agent, bypass the planner entirely
    and route straight to that agent.  Only run the planner when no preference
    is given (Auto routing).
    """
    preferred = state.get("preferred_agent", "")
    if preferred in _BUILTIN_AGENTS:
        return preferred
    if preferred:                        # custom agent UUID
        return "custom_agent"
    return "planner"                     # no preference → let planner decide


def route_to_ansa(state: AgentState) -> str:
    """Routing helper — ANSA agent goes directly to response_formatter."""
    if state.get("requires_approval", False):
        return "approval_node"
    return "response_formatter"


def route_after_planner(state: AgentState) -> str:
    """Routing from planner — only reached when preferred_agent is empty."""
    # If planner identified a custom agent, route there
    next_agent = state.get("next_agent", "")
    if next_agent == "custom":
        return "custom_agent"

    task_type = state.get("task_type", "general")
    routing = {
        "research": "researcher",
        "coding": "coder",
        "document": "document_agent",
        "general": "researcher",
    }
    return routing.get(task_type, "researcher")


def route_after_agent(state: AgentState) -> str:
    if state.get("requires_approval", False):
        return "approval_node"
    return "response_formatter"


def route_after_approval(state: AgentState) -> str:
    decision = state.get("approval_decision", "")
    if decision == "reject":
        return "response_formatter"
    return "response_formatter"


# ------------------------------------------------------------------
# Graph builder
# ------------------------------------------------------------------

def _build_graph() -> StateGraph:
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("memory_load", memory_load_node)
<<<<<<< HEAD
    workflow.add_node("budget_processor", budget_processor_node)
=======
>>>>>>> origin/main
    workflow.add_node("planner", planner_node)
    workflow.add_node("researcher", researcher_node)
    workflow.add_node("coder", coder_node)
    workflow.add_node("document_agent", document_agent_node)
    workflow.add_node("custom_agent", custom_agent_node)
    workflow.add_node("ansa_agent", ansa_agent_node)
<<<<<<< HEAD
    workflow.add_node("animator_agent", animator_agent_node)
    workflow.add_node("cae_orchestrator", cae_orchestrator_node)
=======
>>>>>>> origin/main
    workflow.add_node("approval_node", approval_node)
    workflow.add_node("response_formatter", response_formatter_node)
    workflow.add_node("memory_save", memory_save_node)
    workflow.add_node("error_node", error_node)

<<<<<<< HEAD
    # Entry point: load memory → compress via budget processor → route to agent
    workflow.add_edge(START, "memory_load")
    workflow.add_edge("memory_load", "budget_processor")
    workflow.add_conditional_edges(
        "budget_processor",
        route_after_memory_load,
        {
            "planner":          "planner",
            "researcher":       "researcher",
            "coder":            "coder",
            "document_agent":   "document_agent",
            "custom_agent":     "custom_agent",
            "ansa_agent":       "ansa_agent",
            "animator_agent":   "animator_agent",
            "cae_orchestrator": "cae_orchestrator",
=======
    # Entry point: load memory, then route — skip planner if agent is explicit
    workflow.add_edge(START, "memory_load")
    workflow.add_conditional_edges(
        "memory_load",
        route_after_memory_load,
        {
            "planner":        "planner",
            "researcher":     "researcher",
            "coder":          "coder",
            "document_agent": "document_agent",
            "custom_agent":   "custom_agent",
            "ansa_agent":     "ansa_agent",
>>>>>>> origin/main
        },
    )

    # Route from planner to specialized agent (only reached when Auto routing)
    workflow.add_conditional_edges(
        "planner",
        route_after_planner,
        {
            "researcher":     "researcher",
            "coder":          "coder",
            "document_agent": "document_agent",
            "custom_agent":   "custom_agent",
        },
    )

    # Each agent may need approval or can go directly to response
<<<<<<< HEAD
    for agent in ["researcher", "coder", "document_agent", "custom_agent", "animator_agent"]:
=======
    for agent in ["researcher", "coder", "document_agent", "custom_agent"]:
>>>>>>> origin/main
        workflow.add_conditional_edges(
            agent,
            route_after_agent,
            {
                "approval_node":      "approval_node",
                "response_formatter": "response_formatter",
            },
        )

<<<<<<< HEAD
    # CAE orchestrator manages its own sub-agents internally; goes straight to formatter
    workflow.add_edge("cae_orchestrator", "response_formatter")

=======
>>>>>>> origin/main
    # ANSA agent — uses requires_approval flag (set by ansa_dynamic_call)
    workflow.add_conditional_edges(
        "ansa_agent",
        route_to_ansa,
        {
            "approval_node":      "approval_node",
            "response_formatter": "response_formatter",
        },
    )

    # After approval, always format response
    workflow.add_edge("approval_node", "response_formatter")
    # Save memory after formatting, then end
    workflow.add_edge("response_formatter", "memory_save")
    workflow.add_edge("memory_save", END)
    workflow.add_edge("error_node", END)

    return workflow


class AgentGraph:
    def __init__(self):
        self._compiled = None
        self._checkpointer = None
        self._conn = None  # persistent aiosqlite connection

    async def initialize(self) -> None:
        import aiosqlite
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

        db_path = BASE_DIR / settings.database.path
        db_path.parent.mkdir(parents=True, exist_ok=True)

<<<<<<< HEAD
        checkpoint_path = db_path.parent / "checkpoints.db"
        self._conn = await aiosqlite.connect(str(checkpoint_path))

        # Give SQLite a 15-second timeout before reporting "database is locked"
        # instead of blocking forever.  WAL mode with a shared connection can
        # deadlock if a previous run crashed mid-write.
        await self._conn.execute("PRAGMA busy_timeout = 15000")
        # Flush any leftover WAL frames from a previous crashed session so the
        # next writer does not have to wait for stale read locks.
        await self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        await self._conn.execute("PRAGMA journal_mode = WAL")
        await self._conn.execute("PRAGMA synchronous = NORMAL")

        self._checkpointer = AsyncSqliteSaver(self._conn)
        # Create checkpoint tables if they don't exist yet (required by AsyncSqliteSaver).
        await self._checkpointer.setup()

        workflow = _build_graph()
        self._compiled = workflow.compile(checkpointer=self._checkpointer)
        logger.info("AgentGraph initialized with SQLite checkpointer (busy_timeout=15s).")
=======
        # Keep a dedicated persistent connection for the checkpointer
        checkpoint_path = db_path.parent / "checkpoints.db"
        self._conn = await aiosqlite.connect(str(checkpoint_path))
        self._checkpointer = AsyncSqliteSaver(self._conn)

        workflow = _build_graph()
        self._compiled = workflow.compile(checkpointer=self._checkpointer)
        logger.info("AgentGraph initialized with SQLite checkpointer.")
>>>>>>> origin/main

    @property
    def compiled(self):
        if self._compiled is None:
            raise RuntimeError("AgentGraph not initialized. Call await agent_graph.initialize() first.")
        return self._compiled

    async def run(
        self,
        state: AgentState,
        thread_id: str,
    ) -> AgentState:
        from mcp.credentials import set_mcp_credentials, reset_mcp_credentials

        agent_name = (
            state.get("preferred_agent") or
            state.get("task_type") or
            "auto"
        )
        exec_id = ""
        try:
            from monitoring.tracker import agent_tracker
            exec_id = await agent_tracker.record_start(
                agent_name=agent_name,
                session_id=state.get("session_id", ""),
                user_id=state.get("user_id", 0),
            )
        except Exception:
            pass

        tokens = set_mcp_credentials(
            user_id=state.get("mcp_user_id", ""),
            api_key=state.get("mcp_api_key", ""),
<<<<<<< HEAD
            agent_id=state.get("mcp_agent_id", ""),
=======
>>>>>>> origin/main
        )
        status = "success"
        error_msg = ""
        try:
            config = {"configurable": {"thread_id": thread_id}}
            result = await self._compiled.ainvoke(state, config=config)
            return result
        except Exception as exc:
            status = "error"
            error_msg = str(exc)
            raise
        finally:
            reset_mcp_credentials(tokens)
            if exec_id:
                try:
                    from monitoring.tracker import agent_tracker
                    tools_called = []
                    if "result" in dir():
                        tools_called = result.get("tool_results", []) if isinstance(result, dict) else []  # type: ignore[name-defined]
                    await agent_tracker.record_end(
                        exec_id=exec_id,
                        status=status,
                        error_msg=error_msg,
                        tools_called=[t.get("tool") if isinstance(t, dict) else str(t)
                                      for t in tools_called],
                    )
                except Exception:
                    pass

    async def stream_run(
        self,
        state: AgentState,
        thread_id: str,
    ) -> AsyncGenerator[dict, None]:
        from mcp.credentials import set_mcp_credentials, reset_mcp_credentials
        tokens = set_mcp_credentials(
            user_id=state.get("mcp_user_id", ""),
            api_key=state.get("mcp_api_key", ""),
<<<<<<< HEAD
            agent_id=state.get("mcp_agent_id", ""),
=======
>>>>>>> origin/main
        )
        try:
            config = {"configurable": {"thread_id": thread_id}}
            async for event in self._compiled.astream_events(state, config=config, version="v2"):
                yield event
        finally:
            reset_mcp_credentials(tokens)

    async def resume(
        self,
        thread_id: str,
        decision: str,
    ) -> AgentState:
        config = {"configurable": {"thread_id": thread_id}}
        result = await self._compiled.ainvoke(
            Command(resume=decision),
            config=config,
        )
        return result

    async def get_state(self, thread_id: str) -> Optional[dict]:
        config = {"configurable": {"thread_id": thread_id}}
        try:
            snapshot = await self._compiled.aget_state(config)
            return snapshot.values if snapshot else None
        except Exception:
            return None


agent_graph = AgentGraph()
