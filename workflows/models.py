"""Pydantic models for visual workflows — Enterprise Workflow Studio."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
<<<<<<< HEAD
from pydantic import BaseModel, Field, model_validator
=======
from pydantic import BaseModel, Field
>>>>>>> origin/main


class NodePosition(BaseModel):
    x: float = 0.0
    y: float = 0.0


class WorkflowNode(BaseModel):
    id: str
    type: str
    label: str
    position: NodePosition = Field(default_factory=NodePosition)
    config: Dict[str, Any] = Field(default_factory=dict)
    # Visual metadata
    color: str = ""
    group_id: str = ""
    collapsed: bool = False
    note: str = ""


class WorkflowEdge(BaseModel):
    id: str
    source: str
    source_handle: str = "output"
    target: str
    target_handle: str = "input"
    label: str = ""
    condition: str = ""

<<<<<<< HEAD
    @model_validator(mode="before")
    @classmethod
    def _normalise_handles(cls, v: Any) -> Any:
        """Accept camelCase handle names sent by the JS studio."""
        if isinstance(v, dict):
            if "sourceHandle" in v and "source_handle" not in v:
                v = dict(v, source_handle=v["sourceHandle"])
            if "targetHandle" in v and "target_handle" not in v:
                v = dict(v, target_handle=v["targetHandle"])
        return v

=======
>>>>>>> origin/main

class WorkflowGraph(BaseModel):
    nodes: List[WorkflowNode] = Field(default_factory=list)
    edges: List[WorkflowEdge] = Field(default_factory=list)
    # Canvas state persisted with graph
    viewport: Dict[str, Any] = Field(default_factory=lambda: {"x": 0, "y": 0, "scale": 1.0})
    groups: List[Dict[str, Any]] = Field(default_factory=list)
    sticky_notes: List[Dict[str, Any]] = Field(default_factory=list)


class Workflow(BaseModel):
    workflow_id: str
    name: str
    description: str = ""
    graph: WorkflowGraph = Field(default_factory=WorkflowGraph)
    status: str = "draft"       # draft | published | archived
    current_version: int = 1
    category: str = "general"
    tags: List[str] = Field(default_factory=list)
    created_by: int = 0
    created_at: str = ""
    updated_at: str = ""


# ── Full node type catalog ────────────────────────────────────────────────────

# Agent node types
AGENT_NODE_TYPES = {
    "agent":            {"label": "Agent",          "icon": "🤖", "color": "#1e3a5f"},
    "planner_agent":    {"label": "Planner Agent",  "icon": "📋", "color": "#1e3a5f"},
    "research_agent":   {"label": "Research Agent", "icon": "🔬", "color": "#1e3a5f"},
    "developer_agent":  {"label": "Dev Agent",      "icon": "💻", "color": "#1e3a5f"},
    "reviewer_agent":   {"label": "Reviewer Agent", "icon": "✅", "color": "#1e3a5f"},
    "architect_agent":  {"label": "Architect Agent","icon": "🏗️", "color": "#1e3a5f"},
    "custom_agent":     {"label": "Custom Agent",   "icon": "⚙️", "color": "#1e3a5f"},
}

# MCP node types
MCP_NODE_TYPES = {
    "mcp_tool":     {"label": "MCP Tool",     "icon": "🔌", "color": "#065666"},
    "mcp_server":   {"label": "MCP Server",   "icon": "🖥️",  "color": "#065666"},
    "mcp_workflow": {"label": "MCP Workflow", "icon": "🔗", "color": "#065666"},
}

# Tool node types
TOOL_NODE_TYPES = {
    "api_tool":      {"label": "API Call",       "icon": "🌐", "color": "#7b341e"},
    "python_tool":   {"label": "Python Script",  "icon": "🐍", "color": "#7b341e"},
    "shell_tool":    {"label": "Shell Command",  "icon": "💲", "color": "#7b341e"},
    "database_tool": {"label": "Database Query", "icon": "🗄️",  "color": "#7b341e"},
    "file_tool":     {"label": "File Operation", "icon": "📁", "color": "#7b341e"},
    "search_tool":   {"label": "Search",         "icon": "🔎", "color": "#7b341e"},
    "custom_tool":   {"label": "Custom Tool",    "icon": "🔧", "color": "#7b341e"},
}

# Memory node types
MEMORY_NODE_TYPES = {
    "memory_retrieve":       {"label": "Retrieve Memory",  "icon": "📤", "color": "#521b41"},
    "memory_store":          {"label": "Store Memory",     "icon": "📥", "color": "#521b41"},
    "memory_update":         {"label": "Update Memory",    "icon": "✏️",  "color": "#521b41"},
    "memory_semantic":       {"label": "Semantic Search",  "icon": "🧠", "color": "#521b41"},
    "memory_episodic":       {"label": "Episodic Search",  "icon": "📚", "color": "#521b41"},
}

# RAG node types
RAG_NODE_TYPES = {
    "rag_retrieval":       {"label": "RAG Retrieval",     "icon": "🔍", "color": "#1d4044"},
    "rag_query_expand":    {"label": "Query Expansion",   "icon": "📡", "color": "#1d4044"},
    "rag_reranker":        {"label": "Reranker",          "icon": "📊", "color": "#1d4044"},
    "rag_context_builder": {"label": "Context Builder",   "icon": "📄", "color": "#1d4044"},
    "rag_citation":        {"label": "Citation Builder",  "icon": "📎", "color": "#1d4044"},
}

# Logic node types
LOGIC_NODE_TYPES = {
    "condition":    {"label": "Condition",       "icon": "⚡", "color": "#2d3748"},
    "switch":       {"label": "Switch",          "icon": "🔀", "color": "#2d3748"},
    "router":       {"label": "Router",          "icon": "🔄", "color": "#2d3748"},
    "if_else":      {"label": "If / Else",       "icon": "❓", "color": "#2d3748"},
    "parallel":     {"label": "Parallel Branch", "icon": "⫸",  "color": "#2d3748"},
    "merge":        {"label": "Merge",           "icon": "⫶",  "color": "#2d3748"},
    "loop":         {"label": "Loop",            "icon": "🔁", "color": "#2d3748"},
    "iterator":     {"label": "Iterator",        "icon": "📌", "color": "#2d3748"},
}

# Human-in-the-loop node types
HITL_NODE_TYPES = {
    "approval":    {"label": "Approval Gate", "icon": "✋", "color": "#744210"},
    "review":      {"label": "Review & Edit", "icon": "👁️",  "color": "#744210"},
    "feedback":    {"label": "Feedback",      "icon": "💬", "color": "#744210"},
    "manual_task": {"label": "Manual Task",   "icon": "📝", "color": "#744210"},
}

# Event trigger node types
EVENT_NODE_TYPES = {
    "file_arrival":   {"label": "File Arrival",   "icon": "📂", "color": "#2c5f2e"},
    "webhook":        {"label": "Webhook",         "icon": "🪝", "color": "#2c5f2e"},
    "schedule_event": {"label": "Schedule Trigger","icon": "⏰", "color": "#2c5f2e"},
    "db_change":      {"label": "DB Change",       "icon": "🔔", "color": "#2c5f2e"},
    "custom_event":   {"label": "Custom Event",    "icon": "📡", "color": "#2c5f2e"},
}

# Core flow / LLM node types
FLOW_NODE_TYPES = {
    "start":     {"label": "Start",    "icon": "▶",  "color": "#276749"},
    "end":       {"label": "End",      "icon": "■",  "color": "#742a2a"},
    "llm":       {"label": "LLM Call", "icon": "💬", "color": "#44337a"},
    "code":      {"label": "Code",     "icon": "📟", "color": "#1a365d"},
    "transform": {"label": "Transform","icon": "⚙️",  "color": "#1a365d"},
    "note":      {"label": "Note",     "icon": "🗒️",  "color": "#2d3a1e"},
}

ALL_NODE_TYPES: dict = {
    **AGENT_NODE_TYPES, **MCP_NODE_TYPES, **TOOL_NODE_TYPES,
    **MEMORY_NODE_TYPES, **RAG_NODE_TYPES, **LOGIC_NODE_TYPES,
    **HITL_NODE_TYPES, **EVENT_NODE_TYPES, **FLOW_NODE_TYPES,
}

NODE_CATALOG = [
    {"group": "Agent",       "types": AGENT_NODE_TYPES},
    {"group": "MCP",         "types": MCP_NODE_TYPES},
    {"group": "Tools",       "types": TOOL_NODE_TYPES},
    {"group": "Memory",      "types": MEMORY_NODE_TYPES},
    {"group": "RAG",         "types": RAG_NODE_TYPES},
    {"group": "Logic",       "types": LOGIC_NODE_TYPES},
    {"group": "Human-Loop",  "types": HITL_NODE_TYPES},
    {"group": "Events",      "types": EVENT_NODE_TYPES},
    {"group": "Flow",        "types": FLOW_NODE_TYPES},
]

# Port definitions: which handles each node type exposes
NODE_PORTS: dict[str, dict] = {
    # ── Flow
    "start":            {"in": [],                    "out": ["output"]},
    "end":              {"in": ["input"],              "out": []},
    "llm":              {"in": ["input"],              "out": ["output"]},
    "code":             {"in": ["input"],              "out": ["output", "error"]},
    "transform":        {"in": ["input"],              "out": ["output"]},
    "note":             {"in": [],                    "out": []},
    # ── Agents
    "agent":            {"in": ["input"],              "out": ["output", "error"]},
    "planner_agent":    {"in": ["input"],              "out": ["plan", "error"]},
    "research_agent":   {"in": ["input"],              "out": ["findings", "error"]},
    "developer_agent":  {"in": ["input"],              "out": ["code", "error"]},
    "reviewer_agent":   {"in": ["input"],              "out": ["approved", "rejected"]},
    "architect_agent":  {"in": ["input"],              "out": ["design", "error"]},
    "custom_agent":     {"in": ["input"],              "out": ["output", "error"]},
    # ── MCP
    "mcp_tool":         {"in": ["input"],              "out": ["output", "error"]},
    "mcp_server":       {"in": ["input"],              "out": ["output"]},
    "mcp_workflow":     {"in": ["input"],              "out": ["output", "error"]},
    # ── Tools
    "api_tool":         {"in": ["input"],              "out": ["output", "error"]},
    "python_tool":      {"in": ["input"],              "out": ["output", "error"]},
    "shell_tool":       {"in": ["input"],              "out": ["output", "error"]},
    "database_tool":    {"in": ["input"],              "out": ["rows", "error"]},
    "file_tool":        {"in": ["input"],              "out": ["output", "error"]},
    "search_tool":      {"in": ["input"],              "out": ["results", "error"]},
    "custom_tool":      {"in": ["input"],              "out": ["output", "error"]},
    # ── Memory
    "memory_retrieve":  {"in": ["input"],              "out": ["output"]},
    "memory_store":     {"in": ["input"],              "out": ["output"]},
    "memory_update":    {"in": ["input"],              "out": ["output"]},
    "memory_semantic":  {"in": ["input"],              "out": ["results"]},
    "memory_episodic":  {"in": ["input"],              "out": ["results"]},
    # ── RAG
    "rag_retrieval":    {"in": ["input"],              "out": ["context", "error"]},
    "rag_query_expand": {"in": ["input"],              "out": ["queries"]},
    "rag_reranker":     {"in": ["input", "queries"],   "out": ["reranked"]},
    "rag_context_builder":{"in": ["input"],            "out": ["context"]},
    "rag_citation":     {"in": ["input"],              "out": ["cited"]},
    # ── Logic
    "condition":        {"in": ["input"],              "out": ["true", "false"]},
    "switch":           {"in": ["input"],              "out": ["case_1", "case_2", "case_3", "default"]},
    "router":           {"in": ["input"],              "out": ["route_a", "route_b", "route_c"]},
    "if_else":          {"in": ["input"],              "out": ["then", "else"]},
    "parallel":         {"in": ["input"],              "out": ["branch_1", "branch_2", "branch_3"]},
    "merge":            {"in": ["input_1", "input_2", "input_3"], "out": ["merged"]},
    "loop":             {"in": ["input"],              "out": ["continue", "done"]},
    "iterator":         {"in": ["input"],              "out": ["item", "done"]},
    # ── HITL
    "approval":         {"in": ["input"],              "out": ["approved", "rejected"]},
    "review":           {"in": ["input"],              "out": ["accepted", "revised"]},
    "feedback":         {"in": ["input"],              "out": ["output"]},
    "manual_task":      {"in": ["input"],              "out": ["done", "skipped"]},
    # ── Events
    "file_arrival":     {"in": [],                    "out": ["triggered"]},
    "webhook":          {"in": [],                    "out": ["payload"]},
    "schedule_event":   {"in": [],                    "out": ["triggered"]},
    "db_change":        {"in": [],                    "out": ["payload"]},
    "custom_event":     {"in": [],                    "out": ["payload"]},
}
