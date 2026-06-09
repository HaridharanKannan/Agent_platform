"""
One-off script: register custom agents programmatically.
Run from the project root:
    python register_agents.py
"""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from agents.agent_definition import (
    AgentDefinition, RolePlaying, Focus, ToolsConfig,
    CooperationConfig, GuardrailsConfig, MemoryConfig,
    save_agent_definition,
)
from database.init_db import init_database


AGENTS_TO_REGISTER = [

    AgentDefinition(
        agent_id="ansa-support-agent",          # fixed ID so re-running is idempotent
        name="Ansa",
        description="Customer support specialist",
        model="llama3.2",
        temperature=0.4,
        role_playing=RolePlaying(
            persona="a friendly and empathetic customer support specialist with "
                    "deep product knowledge",
            tone="professional",
            language="English",
        ),
        focus=Focus(
            domain="support",
            objective="Resolve customer issues quickly and accurately.",
            constraints=[
                "Only discuss product-related topics",
                "Always offer to escalate to a human if unsure",
            ],
        ),
        tools_config=ToolsConfig(
            platform_tools=["fs_read", "db_query"],
        ),
        guardrails=GuardrailsConfig(
            safe_mode=True,
            forbidden_topics=["competitor products", "pricing negotiations"],
            custom_rules=["Always end with: Is there anything else I can help you with?"],
        ),
        memory_config=MemoryConfig(
            short_term=True,
            long_term=True,
            long_term_keys=["user_preferences", "open_tickets"],
        ),
    ),

    AgentDefinition(
        agent_id="sql-analyst-agent",
        name="SQL Analyst",
        description="Writes and explains SQL queries",
        model="qwen2.5-coder",
        temperature=0.2,
        role_playing=RolePlaying(
            persona="a senior data analyst who writes clean, efficient SQL",
            tone="technical",
        ),
        focus=Focus(
            domain="data",
            objective="Translate natural language questions into SQL queries.",
        ),
        tools_config=ToolsConfig(platform_tools=["db_query"]),
        guardrails=GuardrailsConfig(
            forbidden_actions=["DROP", "DELETE", "TRUNCATE"],
            safe_mode=True,
        ),
    ),

]


async def main():
    await init_database()
    for defn in AGENTS_TO_REGISTER:
        aid = await save_agent_definition(defn, user_id=1)
        print(f"Registered: {defn.name}  (id={aid})")


asyncio.run(main())
