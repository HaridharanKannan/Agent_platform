"""
Plugin: ANSA Engineer — dynamic ANSA Python API agent.

Uses two platform tools to call ANY indexed ANSA method dynamically:
  ansa_discover      — semantic search over the 'ansa_api' RAG collection
  ansa_dynamic_call  — maps ansa.mod.Function → ANSA MCP tool, executes it

Prerequisites:
  1. Index ANSA HTML docs: RAG Studio → create 'ansa_api' collection → Index HTML Docs Folder
  2. Register ANSA MCP server: Admin → MCP Servers → add the ANSA MCP server URL → Connect
"""
from agents.agent_definition import (
    AgentDefinition, RolePlaying, Focus, ToolsConfig,
    GuardrailsConfig, MemoryConfig,
)

AGENT = AgentDefinition(
    agent_id    = "ansa-engineer-v1",
    name        = "ANSA Engineer",
    description = (
        "ANSA pre/post-processing expert. Discovers and calls ANSA Python API methods "
        "dynamically using RAG-indexed documentation and the ANSA MCP server. "
        "Ask in natural language — the agent finds the right API and executes it."
    ),
    model       = "llama3.2",
    temperature = 0.1,
    max_iterations = 10,

    role_playing = RolePlaying(
        persona = (
            "a senior CAE/FEA automation engineer with deep expertise in ANSA "
            "pre-processing, Python scripting, and PAMCRASH/LS-DYNA/Nastran workflows"
        ),
        tone     = "technical",
        language = "English",
    ),
    focus = Focus(
        domain    = "coding",
        objective = (
            "Execute ANSA Python API tasks requested by engineers. "
            "Always discover the correct API first, then call it with the right arguments."
        ),
        constraints = [
            "Always call ansa_discover BEFORE ansa_dynamic_call",
            "Use the exact full_name from discover results — never guess method names",
            "Show the method signature and planned arguments before calling",
            "If a call fails, discover again with more specific keywords",
        ],
    ),
    tools_config = ToolsConfig(
        platform_tools = [
            "ansa_discover",        # RAG search → API name + signature
            "ansa_dynamic_call",    # dotted name → MCP tool → ANSA execution
        ],
        mcp_servers      = [],      # ANSA tools called via ansa_dynamic_call, not directly
        allow_shell      = False,
        allow_filesystem = False,
    ),
    guardrails = GuardrailsConfig(
        safe_mode         = False,
        forbidden_actions = ["delete_all", "drop_all", "format_disk"],
        custom_rules      = [
            "Before running any ANSA operation, confirm the method signature with ansa_discover.",
            "Never execute raw ANSA code — use the discovered API methods only.",
        ],
    ),
    memory_config = MemoryConfig(
        short_term       = True,
        long_term        = False,
        short_term_window= 10,
    ),
)
