"""
Agent-to-agent delegation tool.

Allows a supervisor agent (CAE Assistant) to call specialist agents by name,
pass a task description, and receive the specialist's full response.
Enables true LLM-driven multi-agent orchestration.
"""
from __future__ import annotations

from loguru import logger

# Registry of known CAE specialist agents (for validation + help text)
_CAE_AGENTS = {
    "ansa_agent":           "ANSA pre-processing: geometry, meshing, connections, deck export",
    "ansa_coder_agent":     "ANSA Python/MPython scripting and automation",
    "animator_agent":       "Post-processing: results, animations, intrusions, energy balance",
    "correlation_agent":    "Test vs simulation correlation, CORA scoring, recommendations",
    "rear_crash_expert":    "Rear crash: FMVSS 301, RCAR, ECE R32, AZT, pole impact",
    "frontal_crash_expert": "Frontal crash: NCAP FWRB/MPDB, IIHS MO/SOI, ODB, FMVSS 208",
    "model_study_agent":    "Sensitivity analysis, model validation, DoE, robustness",
    "hpc_agent":            "HPC/Linux/Cloud infrastructure: SSH, job submission (Slurm/PBS/LSF), "
                            "file transfer, GPU monitoring, simulation monitoring, cluster management",
}


async def call_agent(agent_id: str, task: str, context: str = "") -> str:
    """
    Delegate a sub-task to a specialist CAE agent.

    Args:
        agent_id: Agent to call. One of: ansa_agent, ansa_coder_agent,
                  animator_agent, correlation_agent, rear_crash_expert,
                  frontal_crash_expert, model_study_agent.
        task: Detailed task description for the specialist.
        context: Optional project context (vehicle program, load case, solver,
                 current model state, targets) to help the specialist.

    Returns:
        The specialist agent's complete response.
    """
    if not agent_id:
        return "[call_agent error: agent_id is required]"

    if not task:
        return "[call_agent error: task description is required]"

    # Helpful error if agent_id is not a known CAE agent
    if agent_id not in _CAE_AGENTS:
        known = ", ".join(_CAE_AGENTS.keys())
        return (
            f"[call_agent error: unknown agent '{agent_id}'. "
            f"Available agents: {known}]"
        )

    try:
        from agents.agent_definition import load_agent_definition
        defn = await load_agent_definition(agent_id)
        if not defn:
            return (
                f"[call_agent error: Agent '{agent_id}' is not configured yet. "
                f"Go to Agent Builder to configure it, or use the CAE Workflow page.]"
            )

        from agents.custom_agent import CustomAgentExecutor
        executor = CustomAgentExecutor()

        full_task = task
        if context:
            full_task = f"{task}\n\n---\nProject context provided by orchestrator:\n{context}"

        logger.info(f"[delegation] → {agent_id}: {task[:100]}…")

        response = ""
        async for event in executor.run_agentic(defn, full_task, {}, []):
            if event["type"] == "final":
                response = event["content"]
                break

        if not response:
            return f"[Agent '{agent_id}' completed but returned no response]"

        logger.info(f"[delegation] ← {agent_id}: {len(response)} chars")
        return response

    except Exception as exc:
        logger.error(f"call_agent('{agent_id}') failed: {exc}")
        return f"[call_agent error — '{agent_id}' raised: {exc}]"


async def list_available_agents(filter_domain: str = "") -> str:
    """
    List all configured CAE specialist agents with their capabilities.

    Args:
        filter_domain: Optional domain filter (e.g. 'pre-processing', 'crash', 'post').

    Returns:
        Formatted list of available agents and their descriptions.
    """
    try:
        from agents.agent_definition import list_agent_definitions
        all_defns = {r["agent_id"] for r in await list_agent_definitions()}

        lines = ["Available CAE specialist agents:\n"]
        for aid, desc in _CAE_AGENTS.items():
            status = "✓ configured" if aid in all_defns else "○ not configured"
            if filter_domain and filter_domain.lower() not in desc.lower():
                continue
            lines.append(f"  • {aid:25s} [{status}] — {desc}")

        return "\n".join(lines)
    except Exception as exc:
        return f"[list_available_agents error: {exc}]"


def register_delegation_tools(registry) -> None:
    from tools.registry import ToolCategory, ToolType

    _kw = dict(
        tool_type=ToolType.PLATFORM,
        category=ToolCategory.WORKFLOW,
        source="tools.agent_delegation_tool",
    )

    registry.register(
        name="call_agent",
        description=(
            "Delegate a sub-task to a specialist CAE agent and get their response. "
            "Use this to route pre-processing tasks to ansa_agent, post-processing "
            "to animator_agent, test correlation to correlation_agent, crash load case "
            "expertise to rear_crash_expert or frontal_crash_expert, scripting to "
            "ansa_coder_agent, and model studies to model_study_agent."
        ),
        permission="tools:agents:delegate",
        handler=call_agent,
        tags=["delegation", "orchestration", "multi-agent", "cae"],
        metadata={
            "param_agent_id": (
                "Specialist agent ID. One of: ansa_agent, ansa_coder_agent, "
                "animator_agent, correlation_agent, rear_crash_expert, "
                "frontal_crash_expert, model_study_agent, hpc_agent"
            ),
            "param_task": "Full task description for the specialist agent",
            "param_context": (
                "Optional project context: vehicle program, load case, solver, "
                "current model state, performance targets"
            ),
        },
        **_kw,
    )

    registry.register(
        name="list_available_agents",
        description=(
            "List all configured CAE specialist agents with their capabilities. "
            "Use this to discover which agents are available before delegating."
        ),
        permission="tools:agents:delegate",
        handler=list_available_agents,
        tags=["delegation", "discovery", "cae"],
        metadata={
            "param_filter_domain": "Optional filter: 'pre-processing', 'crash', 'post', 'study'",
        },
        **_kw,
    )
