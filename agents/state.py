"""LangGraph shared state definition."""

from __future__ import annotations

from typing import Annotated, Any, List, Optional
from typing_extensions import TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    # Identity
    session_id: str
    user_id: int
    username: str
    role: str
    workspace: str
    thread_id: str

    # Task
    task: str
    task_type: str          # "research" | "coding" | "document" | "general"
    plan: dict              # structured plan from planner

    # Agent outputs
    research_results: List[dict]
    generated_code: str
    retrieved_documents: List[dict]
    tool_results: List[dict]

    # Approval workflow
    approval_requests: List[dict]
    pending_tool: str
    pending_args: dict
    requires_approval: bool
    approved: bool
    approval_decision: str  # "approve" | "reject"

    # Conversation messages (accumulated via add_messages reducer)
    messages: Annotated[list, add_messages]

    # Output
    final_response: str
    errors: List[str]

    # Control
    iteration_count: int
    next_agent: str         # routing hint

<<<<<<< HEAD
    # CAE orchestrator results
    cae_plan: list           # list of SubTaskRecord dicts from cae_orchestrator

=======
>>>>>>> origin/main
    # User selections from chat UI
    preferred_agent: str    # "" | "researcher" | "coder" | "document_agent" | <custom agent_id>
    preferred_model: str    # "" | specific ollama model name
    custom_agent_id: str    # set when preferred_agent is a custom agent UUID

    # Per-user MCP credentials (loaded from session at login, used as x-user-id / x-api-key)
<<<<<<< HEAD
    mcp_user_id:  str
    mcp_api_key:  str
    # Agent MCP identity sent as X-Agent-ID for per-agent tool whitelisting on MCP servers
    mcp_agent_id: str
=======
    mcp_user_id: str
    mcp_api_key: str
>>>>>>> origin/main

    # Memory context — loaded by memory_load_node, consumed by agents
    memory_context: dict    # {working, conversation, semantic, episodic, rag}

<<<<<<< HEAD
    # LLM reasoning traces — collected by custom_agent_node, shown in chat UI
    agent_thoughts: List[str]

    # Budget Mode — set by budget_processor_node, consumed by agent nodes
    budget_mode:      str   # "OFF"|"LOW"|"MEDIUM"|"HIGH"|"EXTREME"
    tool_output_mode: str   # "FULL"|"COMPACT"|"ESSENTIAL"|"REFERENCE_ONLY"|"EXCLUDE"
    budget_config:    dict  # full BudgetConfig serialized to dict

    # Internal accumulator: tokens saved by memory compression (not user-facing)
    _budget_memory_saved: int

=======
>>>>>>> origin/main

def initial_state(
    task: str,
    session_id: str,
    user_id: int,
    username: str,
    role: str,
    workspace: str,
    thread_id: str,
) -> AgentState:
    return AgentState(
        session_id=session_id,
        user_id=user_id,
        username=username,
        role=role,
        workspace=workspace,
        thread_id=thread_id,
        task=task,
        task_type="general",
        plan={},
        research_results=[],
        generated_code="",
        retrieved_documents=[],
        tool_results=[],
        approval_requests=[],
        pending_tool="",
        pending_args={},
        requires_approval=False,
        approved=False,
        approval_decision="",
        messages=[],
        final_response="",
        errors=[],
        iteration_count=0,
        next_agent="",
        preferred_agent="",
        preferred_model="",
        custom_agent_id="",
        mcp_user_id="",
        mcp_api_key="",
<<<<<<< HEAD
        mcp_agent_id="",
        memory_context={},
        budget_mode="OFF",
        tool_output_mode="FULL",
        budget_config={},
        _budget_memory_saved=0,
=======
        memory_context={},
>>>>>>> origin/main
    )
