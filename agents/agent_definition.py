"""
AgentDefinition: Pydantic model and DB helpers for the 6 building blocks.

Building Blocks
---------------
1. Role-playing  — who the agent is (persona, character)
2. Focus         — what domain / task it specialises in
3. Tools         — which platform tools + MCP tools it may call
4. Cooperation   — how it interacts with other agents
5. Guardrails    — hard constraints on behaviour
6. Memory        — which memory systems are active
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, List, Optional

import yaml
from pydantic import BaseModel, Field
from loguru import logger

from config import BASE_DIR
from database.init_db import get_connection

DEFINITIONS_DIR = BASE_DIR / "agents" / "definitions"

_BUILTIN_IDS = {"researcher", "coder", "document_agent", "ansa_agent"}


# ─── Sub-models for each building block ─────────────────────────────────────

class RolePlaying(BaseModel):
    """Block 1 — who the agent IS."""
    persona: str = Field(
        default="",
        description="Short character description, e.g. 'a senior Python engineer with 10 years of experience'",
    )
    tone: str = Field(
        default="professional",
        description="Communication style: professional | casual | technical | concise | detailed",
    )
    language: str = Field(default="English", description="Response language")


class Focus(BaseModel):
    """Block 2 — what the agent DOES."""
    domain: str = Field(
        default="general",
        description="Primary domain: coding | research | document | data | security | general",
    )
    objective: str = Field(
        default="",
        description="One-sentence mission statement for this agent",
    )
    constraints: List[str] = Field(
        default_factory=list,
        description="Domain-level constraints, e.g. 'Only answer questions about Python'",
    )


class ToolsConfig(BaseModel):
    """Block 3 — which tools the agent may use."""
    platform_tools: List[str] = Field(
        default_factory=list,
        description="Names of platform tools (from tool registry)",
    )
    mcp_servers: List[str] = Field(
        default_factory=list,
        description="MCP server IDs whose tools are available",
    )
    allow_shell: bool = Field(default=False)
    allow_filesystem: bool = Field(default=True)
    allow_code_execution: bool = Field(default=False)

<<<<<<< HEAD
    # ── Dynamic tool discovery controls (Block 3 extension) ──────────
    allowed_tool_categories: List[str] = Field(
        default_factory=list,
        description=(
            "Tool categories this agent may access. "
            "Empty list = all categories allowed. "
            "Values: CAE | DATA | KNOWLEDGE | WORKFLOW | FILES | "
            "COMMUNICATION | ADMINISTRATION | DEPLOYMENT | GENERAL"
        ),
    )
    blocked_tool_categories: List[str] = Field(
        default_factory=list,
        description="Tool categories explicitly blocked, even if user has permission.",
    )
    allowed_tools: List[str] = Field(
        default_factory=list,
        description=(
            "Specific tool names or tool_ids that this agent may use. "
            "Empty = all tools within allowed categories."
        ),
    )
    blocked_tools: List[str] = Field(
        default_factory=list,
        description="Specific tool names blocked for this agent (regardless of category).",
    )
    max_tools_per_req: int = Field(
        default=20,
        description="Hard cap on number of tools injected per request.",
    )

=======
>>>>>>> origin/main

class CooperationConfig(BaseModel):
    """Block 4 — how the agent works WITH other agents."""
    can_delegate: bool = Field(
        default=False,
        description="This agent may spin up sub-agents to handle parts of the task",
    )
    can_be_delegated: bool = Field(
        default=True,
        description="Other agents may assign tasks to this agent",
    )
    delegate_to: List[str] = Field(
        default_factory=list,
        description="Agent IDs this agent is allowed to delegate to",
    )
    collaboration_style: str = Field(
        default="sequential",
        description="sequential | parallel | supervisor",
    )
    share_memory: bool = Field(
        default=False,
        description="Share long-term memory with cooperating agents",
    )


class GuardrailsConfig(BaseModel):
    """Block 5 — hard constraints on what the agent may/may not do."""
    forbidden_topics: List[str] = Field(
        default_factory=list,
        description="Topics the agent must refuse, e.g. ['politics', 'personal advice']",
    )
    forbidden_actions: List[str] = Field(
        default_factory=list,
        description="Action verbs to block, e.g. ['delete', 'drop', 'truncate']",
    )
    custom_rules: List[str] = Field(
        default_factory=list,
        description="Free-text rules injected into the system prompt",
    )
    max_response_tokens: int = Field(
        default=2048,
        description="Soft cap on response length",
    )
    require_citations: bool = Field(
        default=False,
        description="Mandate that all factual claims are cited",
    )
    safe_mode: bool = Field(
        default=True,
        description="Refuse harmful, illegal, or clearly unethical requests",
    )


class MemoryConfig(BaseModel):
    """Block 6 — which memory systems are active."""
    short_term: bool = Field(
        default=True,
        description="Maintain a sliding window of recent messages",
    )
    long_term: bool = Field(
        default=False,
        description="Persist key facts to SQLite across sessions",
    )
    semantic: bool = Field(
        default=False,
        description="Store observations in ChromaDB for similarity search",
    )
    long_term_keys: List[str] = Field(
        default_factory=list,
        description="Keys to proactively load from long-term memory at start",
    )
    short_term_window: int = Field(
        default=20,
        description="Number of messages to keep in the short-term window",
    )


# ─── Top-level AgentDefinition ────────────────────────────────────────────────

class AgentDefinition(BaseModel):
    agent_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str = ""
<<<<<<< HEAD
    # Human-readable ID sent as X-Agent-ID to MCP servers for per-agent tool whitelisting.
    # If empty, the platform agent_id UUID is used as the header value.
    mcp_agent_id: str = ""
=======
>>>>>>> origin/main

    # 6 building blocks
    role_playing: RolePlaying = Field(default_factory=RolePlaying)
    focus: Focus = Field(default_factory=Focus)
    tools_config: ToolsConfig = Field(default_factory=ToolsConfig)
    cooperation: CooperationConfig = Field(default_factory=CooperationConfig)
    guardrails: GuardrailsConfig = Field(default_factory=GuardrailsConfig)
    memory_config: MemoryConfig = Field(default_factory=MemoryConfig)

    # Execution settings
    model: str = ""
    system_prompt: str = ""   # explicit override; if blank, built from blocks
    max_iterations: int = 5
    temperature: float = 0.7
    output_format: str = ""   # e.g. "markdown" | "json" | "plain"

    def build_system_prompt(self) -> str:
        """
        Compose the full system prompt from all 6 building blocks.
        An explicit system_prompt overrides the generated one.
        """
        if self.system_prompt.strip():
            return self.system_prompt

        parts: list[str] = []

        # Block 1: Role-playing
        if self.role_playing.persona:
            parts.append(f"You are {self.role_playing.persona}.")
        tone_map = {
            "professional": "Communicate in a professional, clear manner.",
            "casual": "Communicate in a friendly, conversational tone.",
            "technical": "Use precise technical language.",
            "concise": "Be concise — prefer short, direct answers.",
            "detailed": "Provide thorough, detailed responses.",
        }
        if self.role_playing.tone in tone_map:
            parts.append(tone_map[self.role_playing.tone])
        if self.role_playing.language != "English":
            parts.append(f"Respond in {self.role_playing.language}.")

        # Block 2: Focus
        if self.focus.objective:
            parts.append(f"\nYour primary objective: {self.focus.objective}")
        if self.focus.domain != "general":
            parts.append(f"You specialise in {self.focus.domain}.")
        if self.focus.constraints:
            parts.append("Domain constraints:\n" + "\n".join(f"- {c}" for c in self.focus.constraints))

        # Block 3: Tools (inform the agent what it has)
        tool_list = self.tools_config.platform_tools
        if tool_list:
            parts.append(f"\nAvailable tools: {', '.join(tool_list)}.")
        if self.tools_config.mcp_servers:
            parts.append("You also have access to external MCP tools.")

        # Block 4: Cooperation
        if self.cooperation.can_delegate and self.cooperation.delegate_to:
            agents = ", ".join(self.cooperation.delegate_to)
            parts.append(f"\nYou may delegate sub-tasks to: {agents}.")
        if not self.cooperation.can_delegate:
            parts.append("Complete tasks yourself without delegating.")

        # Block 5: Guardrails
        rules: list[str] = []
        if self.guardrails.safe_mode:
            rules.append("Refuse harmful, illegal, or clearly unethical requests.")
        if self.guardrails.require_citations:
            rules.append("Cite sources for all factual claims.")
        if self.guardrails.forbidden_topics:
            topics = ", ".join(self.guardrails.forbidden_topics)
            rules.append(f"Never discuss: {topics}.")
        if self.guardrails.forbidden_actions:
            actions = ", ".join(self.guardrails.forbidden_actions)
            rules.append(f"Never perform these actions: {actions}.")
        if self.guardrails.custom_rules:
            rules.extend(self.guardrails.custom_rules)
        if rules:
            parts.append("\nRules you MUST follow:\n" + "\n".join(f"- {r}" for r in rules))

        # Block 6: Memory (inform agent of memory availability)
        mem_parts: list[str] = []
        if self.memory_config.long_term:
            mem_parts.append("long-term memory (persistent facts)")
        if self.memory_config.semantic:
            mem_parts.append("semantic memory (similarity search)")
        if mem_parts:
            parts.append(f"\nYou have access to: {', '.join(mem_parts)}.")

        # Output format
        if self.output_format == "json":
            parts.append("\nAlways respond with valid JSON.")
        elif self.output_format == "markdown":
            parts.append("\nFormat your response using Markdown.")

        return "\n".join(parts)


# ─── DB helpers ──────────────────────────────────────────────────────────────

def _j(v: Any) -> str:
    return json.dumps(v) if not isinstance(v, str) else v


def _jl(s: str, default: Any = None) -> Any:
    try:
        return json.loads(s)
    except Exception:
        return default


async def save_agent_definition(defn: AgentDefinition, user_id: int) -> str:
    async with get_connection() as db:
        existing = await (await db.execute(
            "SELECT id FROM agent_definitions WHERE agent_id=?", (defn.agent_id,)
        )).fetchone()

        row = (
            defn.name, defn.description,
            defn.role_playing.persona, defn.role_playing.tone, defn.role_playing.language,
            _j(defn.focus.model_dump()),
            defn.focus.domain,
            _j(defn.tools_config.platform_tools),
            _j(defn.tools_config.mcp_servers),
            _j(defn.cooperation.model_dump()),
            _j([r for r in defn.guardrails.model_dump().items()]),  # stored as full json
            _j(defn.guardrails.model_dump()),
            _j(defn.memory_config.model_dump()),
            defn.model, defn.system_prompt,
            defn.max_iterations, defn.temperature, defn.output_format,
        )
<<<<<<< HEAD
        _tc = defn.tools_config
=======
>>>>>>> origin/main

        if existing:
            await db.execute(
                """UPDATE agent_definitions SET
<<<<<<< HEAD
                   name=?, description=?, mcp_agent_id=?,
                   role_playing=?, focus=?, focus_domain=?,
                   tools=?, mcp_servers=?,
                   allowed_tool_categories=?, blocked_tool_categories=?,
                   allowed_tools=?, blocked_tools=?, max_tools_per_req=?,
=======
                   name=?, description=?,
                   role_playing=?, focus=?, focus_domain=?,
                   tools=?, mcp_servers=?,
>>>>>>> origin/main
                   cooperation=?, guardrails=?, memory_config=?,
                   model=?, system_prompt=?,
                   max_iterations=?, temperature=?, output_format=?,
                   updated_at=datetime('now')
                   WHERE agent_id=?""",
                (
<<<<<<< HEAD
                    defn.name, defn.description, defn.mcp_agent_id,
                    _j(defn.role_playing.model_dump()),
                    _j(defn.focus.model_dump()), defn.focus.domain,
                    _j(_tc.platform_tools), _j(_tc.mcp_servers),
                    _j(_tc.allowed_tool_categories), _j(_tc.blocked_tool_categories),
                    _j(_tc.allowed_tools), _j(_tc.blocked_tools), _tc.max_tools_per_req,
=======
                    defn.name, defn.description,
                    _j(defn.role_playing.model_dump()),
                    _j(defn.focus.model_dump()), defn.focus.domain,
                    _j(defn.tools_config.platform_tools),
                    _j(defn.tools_config.mcp_servers),
>>>>>>> origin/main
                    _j(defn.cooperation.model_dump()),
                    _j(defn.guardrails.model_dump()),
                    _j(defn.memory_config.model_dump()),
                    defn.model, defn.system_prompt,
                    defn.max_iterations, defn.temperature, defn.output_format,
                    defn.agent_id,
                ),
            )
        else:
            await db.execute(
                """INSERT INTO agent_definitions
<<<<<<< HEAD
                   (agent_id, name, description, mcp_agent_id,
                    role_playing, focus, focus_domain,
                    tools, mcp_servers,
                    allowed_tool_categories, blocked_tool_categories,
                    allowed_tools, blocked_tools, max_tools_per_req,
=======
                   (agent_id, name, description,
                    role_playing, focus, focus_domain,
                    tools, mcp_servers,
>>>>>>> origin/main
                    cooperation, guardrails, memory_config,
                    model, system_prompt,
                    max_iterations, temperature, output_format,
                    created_by)
<<<<<<< HEAD
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    defn.agent_id, defn.name, defn.description, defn.mcp_agent_id,
                    _j(defn.role_playing.model_dump()),
                    _j(defn.focus.model_dump()), defn.focus.domain,
                    _j(_tc.platform_tools), _j(_tc.mcp_servers),
                    _j(_tc.allowed_tool_categories), _j(_tc.blocked_tool_categories),
                    _j(_tc.allowed_tools), _j(_tc.blocked_tools), _tc.max_tools_per_req,
=======
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    defn.agent_id, defn.name, defn.description,
                    _j(defn.role_playing.model_dump()),
                    _j(defn.focus.model_dump()), defn.focus.domain,
                    _j(defn.tools_config.platform_tools),
                    _j(defn.tools_config.mcp_servers),
>>>>>>> origin/main
                    _j(defn.cooperation.model_dump()),
                    _j(defn.guardrails.model_dump()),
                    _j(defn.memory_config.model_dump()),
                    defn.model, defn.system_prompt,
                    defn.max_iterations, defn.temperature, defn.output_format,
                    user_id,
                ),
            )
        await db.commit()

    save_agent_to_yaml(defn)
    return defn.agent_id


async def load_agent_definition(agent_id: str) -> Optional[AgentDefinition]:
    async with get_connection() as db:
        cur = await db.execute(
            "SELECT * FROM agent_definitions WHERE agent_id=? AND is_active=1",
            (agent_id,),
        )
        row = await cur.fetchone()
    if not row:
        return None
    return _row_to_definition(dict(row))


async def list_agent_definitions() -> list[dict]:
    async with get_connection() as db:
        cur = await db.execute(
            "SELECT agent_id, name, description, focus_domain, model, created_at, updated_at "
            "FROM agent_definitions WHERE is_active=1 ORDER BY name"
        )
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


def _row_to_definition(row: dict) -> AgentDefinition:
    rp_data  = _jl(row.get("role_playing", "{}"), {})
    fc_data  = _jl(row.get("focus", "{}"), {})
    tc_data  = {
<<<<<<< HEAD
        "platform_tools":          _jl(row.get("tools", "[]"), []),
        "mcp_servers":             _jl(row.get("mcp_servers", "[]"), []),
        "allowed_tool_categories": _jl(row.get("allowed_tool_categories", "[]"), []),
        "blocked_tool_categories": _jl(row.get("blocked_tool_categories", "[]"), []),
        "allowed_tools":           _jl(row.get("allowed_tools", "[]"), []),
        "blocked_tools":           _jl(row.get("blocked_tools", "[]"), []),
        "max_tools_per_req":       row.get("max_tools_per_req", 20) or 20,
=======
        "platform_tools": _jl(row.get("tools", "[]"), []),
        "mcp_servers":    _jl(row.get("mcp_servers", "[]"), []),
>>>>>>> origin/main
    }
    co_data  = _jl(row.get("cooperation", "{}"), {})
    gr_data  = _jl(row.get("guardrails", "{}"), {})
    mc_data  = _jl(row.get("memory_config", "{}"), {})

    return AgentDefinition(
        agent_id=row["agent_id"],
        name=row["name"],
        description=row.get("description", ""),
<<<<<<< HEAD
        mcp_agent_id=row.get("mcp_agent_id", ""),
=======
>>>>>>> origin/main
        role_playing=RolePlaying.model_validate(rp_data) if rp_data else RolePlaying(),
        focus=Focus.model_validate(fc_data) if fc_data else Focus(),
        tools_config=ToolsConfig.model_validate(tc_data),
        cooperation=CooperationConfig.model_validate(co_data) if co_data else CooperationConfig(),
        guardrails=GuardrailsConfig.model_validate(gr_data) if gr_data else GuardrailsConfig(),
        memory_config=MemoryConfig.model_validate(mc_data) if mc_data else MemoryConfig(),
        model=row.get("model", ""),
        system_prompt=row.get("system_prompt", ""),
        max_iterations=row.get("max_iterations", 5) or 5,
        temperature=float(row.get("temperature", 0.7) or 0.7),
        output_format=row.get("output_format", ""),
    )


<<<<<<< HEAD
# ─── Training overlay injection ──────────────────────────────────────────────

async def apply_training_overlay(agent_id: str, system_prompt: str) -> str:
    """
    Append learned rules and few-shot examples from the training overlay to the
    system prompt.  Called by every agent node after building its base prompt so
    that human feedback from the Review Queue changes actual agent behaviour.

    agent_id can be a UUID (custom agent) or a fixed name like "researcher",
    "coder", "document_agent", "ansa_agent" for built-in agents.
    """
    if not agent_id:
        return system_prompt
    try:
        from training.training_service import training_service
        overlay = await training_service.get_active_overlay(agent_id)
        if not overlay:
            return system_prompt

        rules    = overlay.get("rules") or []
        examples = overlay.get("few_shot_examples") or []
        if not rules and not examples:
            return system_prompt

        parts = [system_prompt]

        if rules:
            parts.append(
                "\n## Learned Behavioural Rules\n"
                "Apply these rules in every response — they were extracted from "
                "human reviewer feedback on past interactions:"
            )
            for i, rule in enumerate(rules, 1):
                parts.append(f"{i}. {rule}")

        if examples:
            parts.append("\n## Approved Example Interactions")
            for ex in examples[:5]:          # cap at 5 to avoid context bloat
                inp  = ex.get("input", "")
                out  = ex.get("output", "")
                note = ex.get("notes", "")
                if inp and out:
                    parts.append(f"\nUser: {inp}\nAssistant: {out}")
                    if note:
                        parts.append(f"[Reviewer note: {note}]")

        return "\n".join(parts)
    except Exception:
        return system_prompt


=======
>>>>>>> origin/main
# ─── YAML file helpers ────────────────────────────────────────────────────────

def save_agent_to_yaml(defn: AgentDefinition) -> None:
    """Write agent definition to agents/definitions/<agent_id>.yaml."""
    try:
        DEFINITIONS_DIR.mkdir(parents=True, exist_ok=True)
        path = DEFINITIONS_DIR / f"{defn.agent_id}.yaml"
        data = defn.model_dump()
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    except Exception as exc:
        logger.warning(f"Could not write agent YAML for '{defn.agent_id}': {exc}")


async def seed_builtin_agents() -> None:
    """
    Seed agent definitions from agents/definitions/*.yaml into the DB.
    Uses INSERT-only logic: existing rows (including soft-deleted) are never touched,
    so user edits and deletions are always preserved across restarts.
    """
    if not DEFINITIONS_DIR.exists():
        return
    for yaml_path in sorted(DEFINITIONS_DIR.glob("*.yaml")):
        try:
            with open(yaml_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if not data or not data.get("agent_id"):
                continue
            defn = AgentDefinition.model_validate(data)
            async with get_connection() as db:
                existing = await (await db.execute(
                    "SELECT agent_id FROM agent_definitions WHERE agent_id=?",
                    (defn.agent_id,),
                )).fetchone()
                if existing:
                    continue  # never overwrite — user edits win
<<<<<<< HEAD
                tc = defn.tools_config
                await db.execute(
                    """INSERT INTO agent_definitions
                       (agent_id, name, description, mcp_agent_id,
                        role_playing, focus, focus_domain,
                        tools, mcp_servers,
                        allowed_tool_categories, blocked_tool_categories,
                        allowed_tools, blocked_tools, max_tools_per_req,
=======
                await db.execute(
                    """INSERT INTO agent_definitions
                       (agent_id, name, description,
                        role_playing, focus, focus_domain,
                        tools, mcp_servers,
>>>>>>> origin/main
                        cooperation, guardrails, memory_config,
                        model, system_prompt,
                        max_iterations, temperature, output_format,
                        created_by)
<<<<<<< HEAD
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        defn.agent_id, defn.name, defn.description, defn.mcp_agent_id,
                        _j(defn.role_playing.model_dump()),
                        _j(defn.focus.model_dump()), defn.focus.domain,
                        _j(tc.platform_tools), _j(tc.mcp_servers),
                        _j(tc.allowed_tool_categories), _j(tc.blocked_tool_categories),
                        _j(tc.allowed_tools), _j(tc.blocked_tools), tc.max_tools_per_req,
=======
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        defn.agent_id, defn.name, defn.description,
                        _j(defn.role_playing.model_dump()),
                        _j(defn.focus.model_dump()), defn.focus.domain,
                        _j(defn.tools_config.platform_tools),
                        _j(defn.tools_config.mcp_servers),
>>>>>>> origin/main
                        _j(defn.cooperation.model_dump()),
                        _j(defn.guardrails.model_dump()),
                        _j(defn.memory_config.model_dump()),
                        defn.model, defn.system_prompt,
                        defn.max_iterations, defn.temperature, defn.output_format,
                        1,
                    ),
                )
                await db.commit()
                logger.info(f"Seeded agent: {defn.name} ({defn.agent_id})")
        except Exception as exc:
            logger.warning(f"Failed to seed agent from {yaml_path.name}: {exc}")
