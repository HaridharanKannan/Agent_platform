"""
Agent Builder UI — create and edit agents with all 6 building blocks:

  1. Role-playing   — persona, tone, language
  2. Focus          — domain, objective, domain constraints
  3. Tools          — platform tools + MCP server tools
  4. Cooperation    — delegation rules, collaboration style
  5. Guardrails     — forbidden topics/actions, custom rules, safety
  6. Memory         — short-term, long-term, semantic settings
"""

from __future__ import annotations

import asyncio
import json

from nicegui import ui, app

from agents.agent_definition import (
    AgentDefinition, RolePlaying, Focus, ToolsConfig,
    CooperationConfig, GuardrailsConfig, MemoryConfig,
    save_agent_definition, load_agent_definition, list_agent_definitions,
    _BUILTIN_IDS,
)
from config import settings


<<<<<<< HEAD
# ── Contextual help helper ────────────────────────────────────────────────────

def _help(title: str, steps: list[str], tips: list[str] | None = None) -> None:
    """Collapsible guide card — starts collapsed so it doesn't crowd the UI."""
    _open = [False]
    with ui.element("div").style(
        "background:#0d1117;border:1px solid #21262d;border-radius:8px;"
        "margin-bottom:10px;overflow:hidden;cursor:pointer;"
    ) as _card:
        with ui.row().classes("items-center gap-2").style("padding:7px 12px;") as _hdr:
            ui.icon("help_outline", size="0.85rem").style("color:#3b82f6;flex-shrink:0;")
            ui.label(f"Guide: {title}").style(
                "font-size:.72rem;font-weight:600;color:#60a5fa;flex:1;"
            )
            _chev = ui.label("▶").style("font-size:.6rem;color:#3b82f6;")
        with ui.element("div").style(
            "padding:6px 14px 12px 36px;"
        ) as _body:
            for i, step in enumerate(steps, 1):
                with ui.row().classes("items-start gap-2").style("margin-bottom:4px;"):
                    ui.label(f"{i}.").style(
                        "font-size:.7rem;color:#3b82f6;font-weight:700;"
                        "flex-shrink:0;min-width:14px;margin-top:1px;"
                    )
                    ui.label(step).style(
                        "font-size:.7rem;color:#8b949e;line-height:1.55;"
                    )
            if tips:
                ui.element("div").style(
                    "height:1px;background:#21262d;margin:6px 0;"
                )
                for tip in tips:
                    with ui.row().classes("items-start gap-2").style("margin-bottom:3px;"):
                        ui.label("💡").style("font-size:.65rem;flex-shrink:0;margin-top:1px;")
                        ui.label(tip).style(
                            "font-size:.68rem;color:#6e7681;line-height:1.5;"
                        )
        _body.set_visibility(False)

        def _toggle(b=_body, c=_chev, s=_open):
            s[0] = not s[0]
            b.set_visibility(s[0])
            c.text = "▼" if s[0] else "▶"

        _hdr.on("click", _toggle)


=======
>>>>>>> origin/main
def _require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


# ─── Helpers ─────────────────────────────────────────────────────────────────

async def _delete_agent(agent_id: str) -> None:
    from database.init_db import get_connection
    async with get_connection() as db:
        await db.execute(
            "UPDATE agent_definitions SET is_active=0 WHERE agent_id=?", (agent_id,)
        )
        await db.commit()


# ─── Page ────────────────────────────────────────────────────────────────────

@ui.page("/agents")
async def agents_page():
<<<<<<< HEAD
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("agents"):
        return

=======
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
>>>>>>> origin/main
    nav_bar("agents")

    user_id = app.storage.user.get("user_id", 1)

    # Shared reactive state
    current_defn: dict[str, AgentDefinition | None] = {"v": None}

    with ui.column().classes("w-full p-6 gap-4"):
        ui.label("Agent Builder").classes("text-2xl font-bold text-gray-800")
        ui.label(
            "Build agents from 6 building blocks: Role · Focus · Tools · Cooperation · Guardrails · Memory"
        ).classes("text-sm text-gray-500 -mt-2")

        with ui.splitter(value=30).classes("w-full") as spl:

            # ────────────────────────────────────────────────────────
            # LEFT PANEL: agent list
            # ────────────────────────────────────────────────────────
            with spl.before:
                list_col = ui.column().classes("w-full gap-2 pr-2")

                async def refresh_list():
                    agents = await list_agent_definitions()
                    list_col.clear()
                    with list_col:
                        with ui.row().classes("w-full items-center justify-between mb-2"):
                            ui.label("Agents").classes("text-lg font-semibold")
                            ui.button(
                                "+ New",
                                on_click=lambda: asyncio.ensure_future(open_new()),
                            ).classes("bg-blue-600 text-white text-sm").props("dense")

                        if not agents:
                            ui.label("No agents yet.").classes("text-gray-400 text-sm")

                        # Sort: built-ins first, then custom alphabetically
                        builtin_agents = [a for a in agents if a["agent_id"] in _BUILTIN_IDS]
                        custom_agents_list = [a for a in agents if a["agent_id"] not in _BUILTIN_IDS]
                        if builtin_agents:
                            ui.label("Built-in").classes("text-xs font-semibold text-gray-400 uppercase tracking-wider mt-1 mb-0.5")
                        for ag in builtin_agents + (
                            [None] if custom_agents_list else []
                        ) + custom_agents_list:
                            if ag is None:
                                ui.label("Custom").classes("text-xs font-semibold text-gray-400 uppercase tracking-wider mt-2 mb-0.5")
                                continue
                            is_builtin = ag["agent_id"] in _BUILTIN_IDS
                            icon_name = "settings_suggest" if is_builtin else "smart_toy"
                            icon_color = "text-indigo-500" if is_builtin else "text-blue-500"
                            with ui.card().classes(
                                "w-full cursor-pointer hover:shadow-md transition-all border"
                            ).on("click", lambda a=ag: asyncio.ensure_future(open_agent(a["agent_id"]))):
                                with ui.row().classes("items-start gap-2"):
                                    ui.icon(icon_name, size="1.4rem").classes(f"{icon_color} mt-1 flex-shrink-0")
                                    with ui.column().classes("gap-0 flex-1 min-w-0"):
                                        with ui.row().classes("items-center gap-1"):
                                            ui.label(ag["name"]).classes("font-semibold text-gray-800 text-sm")
                                            if is_builtin:
                                                ui.chip("built-in", color="indigo").props("dense outline")
                                        if ag.get("description"):
                                            ui.label(ag["description"][:60]).classes("text-xs text-gray-500")
                                        with ui.row().classes("gap-1 mt-1"):
                                            domain = ag.get("focus_domain", "general")
                                            ui.chip(domain, color="blue").props("dense outline")
                                            if ag.get("model"):
                                                ui.chip(ag["model"][:16], color="purple").props("dense outline")

                await refresh_list()

            # ────────────────────────────────────────────────────────
            # RIGHT PANEL: editor
            # ────────────────────────────────────────────────────────
            with spl.after:
                editor_col = ui.column().classes("w-full pl-2")

                with editor_col:
                    ui.label("← Select or create an agent").classes("text-gray-400 text-sm pt-8")

                async def open_new():
                    current_defn["v"] = AgentDefinition(name="New Agent")
                    await render_editor()

                async def open_agent(agent_id: str):
                    defn = await load_agent_definition(agent_id)
                    current_defn["v"] = defn or AgentDefinition(name="Agent")
                    await render_editor()

                # ── form inputs shared across tabs (bound on render) ──
                form: dict = {}

                async def render_editor():
                    defn = current_defn["v"]
                    if not defn:
                        return

                    # Load available Ollama models for the selector
                    from models.ollama_client import ollama_client as _oc
                    _available_models = await _oc.list_models()
                    _model_opts = {"": f"Default — auto ({settings.models.general})"}
                    for _m in _available_models:
                        _model_opts[_m] = _m

                    editor_col.clear()
                    _is_builtin_agent = defn.agent_id in _BUILTIN_IDS

                    with editor_col:
                        # Built-in notice banner
                        if _is_builtin_agent:
                            with ui.row().classes("w-full items-center gap-2 p-2 mb-2 rounded").style(
                                "background:#eef2ff;border:1px solid #c7d2fe;"
                            ):
                                ui.icon("settings_suggest", size="1rem").style("color:#4f46e5;")
                                ui.label(
                                    "Built-in agent — edits are saved to DB and YAML file. "
                                    "Core logic lives in agents/"
                                    + defn.agent_id + ".py."
                                ).style("font-size:.72rem;color:#3730a3;")

                        # Header row — name + model selector always visible
                        with ui.row().classes("w-full items-center gap-3 mb-3"):
                            title_inp = ui.input(
                                "Agent Name",
                                value=defn.name,
                            ).classes("flex-1 text-lg font-bold").props("outlined dense borderless")
                            form["name"] = title_inp

                            # ── Model selector — top-level so it's always visible ──
                            _cur_model = defn.model or ""
                            if _cur_model and _cur_model not in _model_opts:
                                _model_opts[_cur_model] = f"{_cur_model} (saved)"

                            with ui.column().classes("gap-0 min-w-44"):
                                model_sel_hdr = ui.select(
                                    options=_model_opts,
                                    value=_cur_model,
                                    label="Model",
                                ).props("outlined dense options-dense").classes("w-full")
                                form["model"] = model_sel_hdr
                                if not _available_models:
                                    ui.label("Ollama offline").classes("text-xs text-orange-400 text-center")

                        desc_inp = ui.input(
                            "Short description",
                            value=defn.description,
                        ).classes("w-full").props("outlined dense")
                        form["description"] = desc_inp

                        # ── Tab navigation bar ────────────────────────
<<<<<<< HEAD
                        _TAB_NAMES = ["role","focus","tools","coop","guard","memory","test","training"]
=======
                        _TAB_NAMES = ["role","focus","tools","coop","guard","memory","test"]
>>>>>>> origin/main
                        _tab_panels: dict = {}   # name → ui.column
                        _active_tab = {"v": "role"}

                        def _switch_tab(name: str):
                            _active_tab["v"] = name
                            for n, col in _tab_panels.items():
                                col.set_visibility(n == name)
                            for btn in _tab_btns:
                                is_active = btn._props.get("data-tab") == name
                                btn.classes(
                                    replace="bg-blue-600 text-white" if is_active
                                    else "bg-gray-100 text-gray-600"
                                )

                        _tab_btns = []
                        _TAB_DEFS = [
<<<<<<< HEAD
                            ("role",     "1 · Role",        "person"),
                            ("focus",    "2 · Focus",       "my_location"),
                            ("tools",    "3 · Tools",       "build"),
                            ("coop",     "4 · Cooperation", "group"),
                            ("guard",    "5 · Guardrails",  "security"),
                            ("memory",   "6 · Memory",      "psychology"),
                            ("test",     "Test",            "play_arrow"),
                            ("training", "Training",        "school"),
=======
                            ("role",   "1 · Role",        "person"),
                            ("focus",  "2 · Focus",       "my_location"),
                            ("tools",  "3 · Tools",       "build"),
                            ("coop",   "4 · Cooperation", "group"),
                            ("guard",  "5 · Guardrails",  "security"),
                            ("memory", "6 · Memory",      "psychology"),
                            ("test",   "Test",            "play_arrow"),
>>>>>>> origin/main
                        ]
                        with ui.row().classes("w-full gap-1 mt-2 flex-wrap border-b pb-1"):
                            for _tname, _tlabel, _ticon in _TAB_DEFS:
                                _btn = ui.button(
                                    _tlabel,
                                    icon=_ticon,
                                    on_click=lambda t=_tname: _switch_tab(t),
                                ).props(f"dense flat data-tab={_tname}").classes(
                                    "bg-blue-600 text-white" if _tname == "role"
                                    else "bg-gray-100 text-gray-600"
                                )
                                _tab_btns.append(_btn)

                        # ── Tab content containers ─────────────────────
                        # Each tab is a plain column; only the active one is visible.
                        # This avoids the NiceGUI tab_panels CSS bleed-through inside splitters.
                        with ui.column().classes("w-full border rounded-lg p-4 mt-1"):

                            # ═══════════════════════════════════════════
                            # TAB 1 — ROLE-PLAYING
                            # ═══════════════════════════════════════════
                            _tab_panels["role"] = ui.column().classes("w-full gap-3")
                            with _tab_panels["role"]:
<<<<<<< HEAD
                                _help("Role — Agent Persona", [
                                    "Give your agent a name and persona — this shapes HOW it communicates (tone, style, language).",
                                    "Set Role Name to a short descriptor like 'ANSA Engineer' or 'Customer Support Bot'.",
                                    "Choose a Tone: 'professional' for business, 'friendly' for consumer, 'technical' for engineers.",
                                    "Set Language — the agent will always respond in this language regardless of what the user writes.",
                                    "Description is the agent's self-introduction — it appears in the agent list.",
                                ], tips=[
                                    "Persona affects communication style only — knowledge and tools are configured in other tabs.",
                                    "A clear, specific role name helps users understand when to use this agent.",
                                ])
=======
>>>>>>> origin/main
                                ui.label("Define who this agent IS").classes("text-xs text-gray-400 mb-3")

                                with ui.card().classes("w-full bg-blue-50 border-0 mb-3"):
                                    with ui.row().classes("items-center gap-2 mb-1"):
                                        ui.icon("person", color="blue")
                                        ui.label("Persona").classes("font-semibold")
                                    ui.label(
                                        "Describe the agent's character, expertise, and background."
                                    ).classes("text-xs text-gray-500 mb-2")
                                    persona_inp = ui.textarea(
                                        value=defn.role_playing.persona,
                                        placeholder="a senior Python engineer with 10 years of backend experience, "
                                                    "expert in FastAPI, SQLAlchemy, and distributed systems",
                                    ).classes("w-full").props("outlined rows=3")
                                    form["persona"] = persona_inp

                                with ui.row().classes("gap-4 flex-wrap"):
                                    with ui.card().classes("flex-1 min-w-48 bg-gray-50 border-0"):
                                        ui.label("Communication Tone").classes("font-semibold mb-2 text-sm")
                                        tone_sel = ui.select(
                                            options={
                                                "professional": "Professional",
                                                "casual": "Casual & Friendly",
                                                "technical": "Technical & Precise",
                                                "concise": "Concise (brief answers)",
                                                "detailed": "Detailed (thorough)",
                                            },
                                            value=defn.role_playing.tone or "professional",
                                        ).classes("w-full").props("outlined dense")
                                        form["tone"] = tone_sel

                                    with ui.card().classes("flex-1 min-w-48 bg-gray-50 border-0"):
                                        ui.label("Response Language").classes("font-semibold mb-2 text-sm")
                                        lang_inp = ui.input(
                                            value=defn.role_playing.language or "English",
                                            placeholder="English, French, Spanish…",
                                        ).classes("w-full").props("outlined dense")
                                        form["language"] = lang_inp

                                # Live preview
                                with ui.expansion("Preview system prompt segment", icon="preview"):
                                    preview_lbl = ui.label("").classes(
                                        "text-xs font-mono whitespace-pre-wrap text-gray-600 p-2 bg-gray-100 rounded w-full"
                                    )
                                    def update_preview():
                                        rp = RolePlaying(
                                            persona=persona_inp.value,
                                            tone=tone_sel.value,
                                            language=lang_inp.value,
                                        )
                                        tmp = AgentDefinition(name="x", role_playing=rp)
                                        preview_lbl.text = tmp.build_system_prompt()[:400]
                                    ui.button("Refresh Preview", on_click=update_preview).props("flat dense")

                            # ═══════════════════════════════════════════
                            # TAB 2 — FOCUS
                            # ═══════════════════════════════════════════
                            _tab_panels["focus"] = ui.column().classes("w-full gap-3")
                            _tab_panels["focus"].set_visibility(False)
                            with _tab_panels["focus"]:
<<<<<<< HEAD
                                _help("Focus — Domain & Objective", [
                                    "Define WHAT the agent knows and is responsible for — its area of expertise.",
                                    "Primary Objective: one clear sentence describing the agent's main job (e.g. 'Help engineers run ANSA simulations').",
                                    "Domain: the subject area (e.g. 'Finite Element Analysis', 'Customer Support', 'Data Science').",
                                    "Operational Constraints: what the agent should NOT do (e.g. 'Do not provide medical advice').",
                                    "Max Iterations: how many tool-call cycles the agent can make per request (3-5 is usually enough).",
                                ], tips=[
                                    "A narrow, specific focus makes the agent more reliable than a broad, general one.",
                                    "Constraints here act as soft guardrails — hard limits go in the Guardrails tab.",
                                ])
=======
>>>>>>> origin/main
                                ui.label("Define WHAT the agent does").classes("text-xs text-gray-400 mb-3")

                                with ui.card().classes("w-full bg-green-50 border-0 mb-3"):
                                    with ui.row().classes("items-center gap-2 mb-1"):
                                        ui.icon("my_location", color="green")
                                        ui.label("Domain & Mission").classes("font-semibold")

                                    with ui.row().classes("gap-3 flex-wrap"):
                                        domain_sel = ui.select(
                                            label="Primary Domain",
                                            options={
                                                "general":   "General Purpose",
                                                "coding":    "Software / Coding",
                                                "research":  "Research & Analysis",
                                                "document":  "Document Processing",
                                                "data":      "Data & Analytics",
                                                "security":  "Security & DevSecOps",
                                                "devops":    "DevOps & Infrastructure",
                                                "support":   "Customer Support",
                                                "writing":   "Content & Writing",
                                            },
                                            value=defn.focus.domain or "general",
                                        ).classes("flex-1 min-w-48").props("outlined dense")
                                        form["domain"] = domain_sel

                                        if _available_models:
                                            ui.label(
                                                f"{len(_available_models)} model(s) available — select in header above"
                                            ).classes("text-xs text-gray-400 flex-1 min-w-48 self-center")

                                    objective_inp = ui.input(
                                        label="Mission (one sentence)",
                                        value=defn.focus.objective or "",
                                        placeholder="Analyse Python codebases and suggest performance improvements.",
                                    ).classes("w-full mt-2").props("outlined dense")
                                    form["objective"] = objective_inp

                                with ui.card().classes("w-full bg-gray-50 border-0 mb-3"):
                                    ui.label("Domain Constraints").classes("font-semibold mb-1 text-sm")
                                    ui.label("Things the agent ONLY does within its domain.").classes("text-xs text-gray-500 mb-2")
                                    constraints_val = "\n".join(defn.focus.constraints)
                                    constraints_inp = ui.textarea(
                                        value=constraints_val,
                                        placeholder="Only answer Python-related questions\nRefuse non-technical requests",
                                    ).classes("w-full").props("outlined rows=3")
                                    ui.label("One constraint per line.").classes("text-xs text-gray-400")
                                    form["constraints"] = constraints_inp

                                with ui.card().classes("w-full bg-gray-50 border-0"):
                                    ui.label("Output Format").classes("font-semibold mb-2 text-sm")
                                    fmt_sel = ui.select(
                                        options={"": "Auto", "markdown": "Markdown", "json": "JSON", "plain": "Plain text"},
                                        value=defn.output_format or "",
                                    ).classes("w-full").props("outlined dense")
                                    form["output_format"] = fmt_sel

                                    with ui.row().classes("gap-4 mt-2"):
                                        temp_inp = ui.number(
                                            label="Temperature",
                                            value=defn.temperature,
                                            min=0.0, max=2.0, step=0.1,
                                            format="%.1f",
                                        ).classes("flex-1").props("outlined dense")
                                        form["temperature"] = temp_inp

                                        iter_inp = ui.number(
                                            label="Max Iterations (ReAct)",
                                            value=defn.max_iterations,
                                            min=1, max=20, step=1,
                                        ).classes("flex-1").props("outlined dense")
                                        form["max_iterations"] = iter_inp

                            # ═══════════════════════════════════════════
                            # TAB 3 — TOOLS
                            # ═══════════════════════════════════════════
                            _tab_panels["tools"] = ui.column().classes("w-full gap-3")
                            _tab_panels["tools"].set_visibility(False)
                            with _tab_panels["tools"]:
<<<<<<< HEAD
                                _help("Tools — Integrations", [
                                    "Select which tools this agent is allowed to use when answering requests.",
                                    "Platform Tools: built-in capabilities like file access, code execution, web search.",
                                    "MCP Servers: external tools from connected MCP servers (configure servers in the MCP Manager page first).",
                                    "Check only the tools this agent actually needs — fewer tools = fewer mistakes.",
                                    "Save the agent, then use the Test tab to verify tools work as expected.",
                                ], tips=[
                                    "If MCP servers do not appear, go to /mcp and connect the server first.",
                                    "The agent sees only the tools you enable here — it cannot use others.",
                                    "Tool permissions are also enforced server-side via the MCP user/agent ID.",
                                ])
=======
>>>>>>> origin/main
                                ui.label("Grant the agent access to specific tools").classes("text-xs text-gray-400 mb-3")

                                from tools.registry import tool_registry
                                # Exclude MCP-injected tools — they are managed via
                                # the "MCP Server Access" section below, not here.
                                all_tools = [
                                    t for t in tool_registry.list_tools()
                                    if t["permission"] != "tools:mcp:execute"
                                ]
                                enabled_tools = set(defn.tools_config.platform_tools)
                                tool_checks: dict[str, ui.checkbox] = {}

                                # Group tools by permission prefix
                                groups: dict[str, list] = {}
                                for t in all_tools:
                                    prefix = t["permission"].split(":")[1] if ":" in t["permission"] else "other"
                                    groups.setdefault(prefix, []).append(t)

                                for group_name, group_tools in sorted(groups.items()):
                                    with ui.card().classes("w-full mb-3"):
                                        with ui.row().classes("items-center gap-2 mb-2"):
                                            ui.icon("folder", size="1rem").classes("text-gray-500")
                                            ui.label(group_name.capitalize()).classes("font-semibold text-sm")
                                        for t in group_tools:
                                            with ui.row().classes("items-start gap-2 py-1"):
                                                cb = ui.checkbox(
                                                    value=t["name"] in enabled_tools,
                                                ).props("dense")
                                                tool_checks[t["name"]] = cb
                                                with ui.column().classes("gap-0"):
                                                    ui.label(t["name"]).classes("text-sm font-medium font-mono")
                                                    ui.label(t["description"]).classes("text-xs text-gray-500")
                                                    if t.get("requires_approval"):
                                                        ui.chip("requires approval", color="orange").props("dense outline")

                                form["tool_checks"] = tool_checks

                                # MCP server tools
                                ui.separator().classes("my-3")
                                ui.label("MCP Server Access").classes("font-semibold text-sm mb-2")
                                mcp_server_checks: dict[str, ui.checkbox] = {}
                                mcp_col = ui.column().classes("w-full gap-2")
                                form["mcp_server_checks"] = mcp_server_checks

                                async def load_mcp():
                                    from mcp.registry import mcp_registry
                                    servers = await mcp_registry.list_servers()
                                    enabled_mcps = set(defn.tools_config.mcp_servers)
                                    mcp_col.clear()
                                    with mcp_col:
                                        if not servers:
                                            ui.label("No MCP servers configured. Add them in the MCP page.").classes("text-gray-400 text-sm")
                                        for s in servers:
                                            with ui.row().classes("items-center gap-3 py-1"):
                                                cb = ui.checkbox(value=s["server_id"] in enabled_mcps).props("dense")
                                                mcp_server_checks[s["server_id"]] = cb
                                                ui.icon("electrical_services", size="1rem").classes("text-cyan-500")
                                                with ui.column().classes("gap-0"):
                                                    ui.label(f"{s['name']}").classes("text-sm font-medium")
                                                    tools_count = len(s.get("tools_cache", []))
                                                    status = "connected" if s.get("is_connected") else "disconnected"
                                                    ui.label(f"{s['transport']} · {tools_count} tools · {status}").classes("text-xs text-gray-400")
                                asyncio.ensure_future(load_mcp())

                            # ═══════════════════════════════════════════
                            # TAB 4 — COOPERATION
                            # ═══════════════════════════════════════════
                            _tab_panels["coop"] = ui.column().classes("w-full gap-3")
                            _tab_panels["coop"].set_visibility(False)
                            with _tab_panels["coop"]:
<<<<<<< HEAD
                                _help("Cooperation — Multi-Agent Delegation", [
                                    "Configure whether this agent can hand off tasks to other agents.",
                                    "Enable delegation if this agent acts as a coordinator that routes tasks to specialists.",
                                    "Select which agents this agent is allowed to delegate to.",
                                    "Set delegation conditions: e.g. 'delegate coding tasks to the Coder agent'.",
                                ], tips=[
                                    "For simple, single-purpose agents, leave delegation disabled.",
                                    "Circular delegation (A→B→A) can cause infinite loops — avoid it.",
                                ])
=======
>>>>>>> origin/main
                                ui.label("Configure how this agent works WITH other agents").classes("text-xs text-gray-400 mb-3")

                                with ui.card().classes("w-full bg-yellow-50 border-0 mb-3"):
                                    with ui.row().classes("items-center gap-2 mb-2"):
                                        ui.icon("group", color="orange")
                                        ui.label("Delegation Rights").classes("font-semibold")

                                    with ui.row().classes("gap-6 flex-wrap"):
                                        with ui.column().classes("gap-1"):
                                            ui.label("Can delegate tasks to other agents").classes("text-sm")
                                            can_delegate_cb = ui.switch(
                                                value=defn.cooperation.can_delegate
                                            )
                                            form["can_delegate"] = can_delegate_cb

                                        with ui.column().classes("gap-1"):
                                            ui.label("Can receive delegated tasks").classes("text-sm")
                                            can_be_delegated_cb = ui.switch(
                                                value=defn.cooperation.can_be_delegated
                                            )
                                            form["can_be_delegated"] = can_be_delegated_cb

                                        with ui.column().classes("gap-1"):
                                            ui.label("Share memory with co-agents").classes("text-sm")
                                            share_memory_cb = ui.switch(
                                                value=defn.cooperation.share_memory
                                            )
                                            form["share_memory"] = share_memory_cb

                                with ui.card().classes("w-full bg-gray-50 border-0 mb-3"):
                                    ui.label("Collaboration Style").classes("font-semibold mb-2 text-sm")
                                    style_sel = ui.select(
                                        options={
                                            "sequential":  "Sequential — one agent at a time",
                                            "parallel":    "Parallel — multiple agents run concurrently",
                                            "supervisor":  "Supervisor — this agent orchestrates others",
                                        },
                                        value=defn.cooperation.collaboration_style or "sequential",
                                    ).classes("w-full").props("outlined dense")
                                    form["collab_style"] = style_sel

                                with ui.card().classes("w-full bg-gray-50 border-0"):
                                    ui.label("Allowed Delegate-To Agents").classes("font-semibold mb-1 text-sm")
                                    ui.label("Agent IDs this agent may delegate to (one per line).").classes("text-xs text-gray-500 mb-2")
                                    delegate_inp = ui.textarea(
                                        value="\n".join(defn.cooperation.delegate_to),
                                        placeholder="agent-id-1\nagent-id-2",
                                    ).classes("w-full").props("outlined rows=3")
                                    form["delegate_to"] = delegate_inp

                            # ═══════════════════════════════════════════
                            # TAB 5 — GUARDRAILS
                            # ═══════════════════════════════════════════
                            _tab_panels["guard"] = ui.column().classes("w-full gap-3")
                            _tab_panels["guard"].set_visibility(False)
                            with _tab_panels["guard"]:
<<<<<<< HEAD
                                _help("Guardrails — Safety & Limits", [
                                    "Define what the agent must never do, regardless of what the user asks.",
                                    "Forbidden Topics: list topics the agent should refuse (e.g. 'competitors', 'legal advice').",
                                    "Forbidden Actions: specific operations to block (e.g. 'delete files', 'send emails').",
                                    "Safe Mode: enable to automatically block common harmful request patterns.",
                                    "Custom Rules: free-text rules in plain English that override default behaviour.",
                                ], tips=[
                                    "Guardrails apply before the agent processes the request — they are fast and reliable.",
                                    "Be specific in forbidden topics — 'finance' blocks everything; 'personal financial advice' is more targeted.",
                                ])
=======
>>>>>>> origin/main
                                ui.label("Set hard constraints on agent behaviour").classes("text-xs text-gray-400 mb-3")

                                with ui.card().classes("w-full bg-red-50 border-0 mb-3"):
                                    with ui.row().classes("items-center gap-2 mb-2"):
                                        ui.icon("security", color="red")
                                        ui.label("Safety Switches").classes("font-semibold")
                                    with ui.row().classes("gap-6 flex-wrap"):
                                        with ui.column().classes("gap-1"):
                                            ui.label("Safe mode (block harmful requests)").classes("text-sm")
                                            safe_mode_cb = ui.switch(value=defn.guardrails.safe_mode)
                                            form["safe_mode"] = safe_mode_cb

                                        with ui.column().classes("gap-1"):
                                            ui.label("Require citations for facts").classes("text-sm")
                                            citations_cb = ui.switch(value=defn.guardrails.require_citations)
                                            form["require_citations"] = citations_cb

                                with ui.row().classes("gap-3 flex-wrap w-full"):
                                    with ui.card().classes("flex-1 min-w-48 bg-gray-50 border-0"):
                                        ui.label("Forbidden Topics").classes("font-semibold mb-1 text-sm")
                                        ui.label("Agent refuses to discuss these (one per line).").classes("text-xs text-gray-500 mb-2")
                                        forbidden_topics_inp = ui.textarea(
                                            value="\n".join(defn.guardrails.forbidden_topics),
                                            placeholder="politics\npersonal medical advice",
                                        ).classes("w-full").props("outlined rows=4")
                                        form["forbidden_topics"] = forbidden_topics_inp

                                    with ui.card().classes("flex-1 min-w-48 bg-gray-50 border-0"):
                                        ui.label("Forbidden Actions").classes("font-semibold mb-1 text-sm")
                                        ui.label("Block operations containing these verbs.").classes("text-xs text-gray-500 mb-2")
                                        forbidden_actions_inp = ui.textarea(
                                            value="\n".join(defn.guardrails.forbidden_actions),
                                            placeholder="delete\ndrop\ntruncate\nrm -rf",
                                        ).classes("w-full").props("outlined rows=4")
                                        form["forbidden_actions"] = forbidden_actions_inp

                                with ui.card().classes("w-full bg-gray-50 border-0 mt-3"):
                                    ui.label("Custom Rules").classes("font-semibold mb-1 text-sm")
                                    ui.label("Free-text rules injected directly into the system prompt.").classes("text-xs text-gray-500 mb-2")
                                    custom_rules_inp = ui.textarea(
                                        value="\n".join(defn.guardrails.custom_rules),
                                        placeholder="Always respond in bullet points\nNever provide financial advice",
                                    ).classes("w-full").props("outlined rows=3")
                                    form["custom_rules"] = custom_rules_inp

                                    max_tokens_inp = ui.number(
                                        label="Max response tokens (soft cap)",
                                        value=defn.guardrails.max_response_tokens,
                                        min=128, max=32000, step=256,
                                    ).classes("w-full mt-2").props("outlined dense")
                                    form["max_response_tokens"] = max_tokens_inp

                            # ═══════════════════════════════════════════
                            # TAB 6 — MEMORY
                            # ═══════════════════════════════════════════
                            _tab_panels["memory"] = ui.column().classes("w-full gap-3")
                            _tab_panels["memory"].set_visibility(False)
                            with _tab_panels["memory"]:
<<<<<<< HEAD
                                _help("Memory — What the Agent Remembers", [
                                    "Short-term memory: the agent remembers recent messages within a conversation (window size = number of turns).",
                                    "Long-term memory: facts saved across sessions — the agent recalls user preferences and past outcomes.",
                                    "Semantic memory: stores embeddings so the agent can retrieve relevant past information by meaning, not just keywords.",
                                    "Enable only what you need — all three enabled gives the richest context but uses more tokens.",
                                ], tips=[
                                    "For a stateless FAQ bot, disable all memory layers.",
                                    "For a personal assistant, enable all three.",
                                    "Short-term window of 10-20 messages is usually enough — larger windows use more tokens.",
                                ])
=======
>>>>>>> origin/main
                                ui.label("Control which memory systems the agent uses").classes("text-xs text-gray-400 mb-3")

                                with ui.row().classes("gap-3 flex-wrap w-full"):

                                    # Short-term
                                    with ui.card().classes("flex-1 min-w-56 border-2 border-blue-200"):
                                        with ui.row().classes("items-center gap-2 mb-2"):
                                            ui.icon("chat_bubble", color="blue", size="1.3rem")
                                            ui.label("Short-Term").classes("font-bold text-blue-700")
                                        ui.label("Sliding message window for current session. Fast, ephemeral.").classes("text-xs text-gray-500 mb-3")
                                        st_cb = ui.switch("Enable", value=defn.memory_config.short_term)
                                        form["short_term"] = st_cb
                                        st_window = ui.number(
                                            label="Window size (messages)",
                                            value=defn.memory_config.short_term_window,
                                            min=5, max=100, step=5,
                                        ).classes("w-full mt-2").props("outlined dense")
                                        form["short_term_window"] = st_window

                                    # Long-term
                                    with ui.card().classes("flex-1 min-w-56 border-2 border-green-200"):
                                        with ui.row().classes("items-center gap-2 mb-2"):
                                            ui.icon("storage", color="green", size="1.3rem")
                                            ui.label("Long-Term").classes("font-bold text-green-700")
                                        ui.label("Persistent key-value facts stored in SQLite. Survives restarts.").classes("text-xs text-gray-500 mb-3")
                                        lt_cb = ui.switch("Enable", value=defn.memory_config.long_term)
                                        form["long_term"] = lt_cb
                                        lt_keys_inp = ui.input(
                                            label="Pre-load keys (comma-separated)",
                                            value=", ".join(defn.memory_config.long_term_keys),
                                            placeholder="user_preferences, project_context",
                                        ).classes("w-full mt-2").props("outlined dense")
                                        form["long_term_keys"] = lt_keys_inp

                                    # Semantic
                                    with ui.card().classes("flex-1 min-w-56 border-2 border-purple-200"):
                                        with ui.row().classes("items-center gap-2 mb-2"):
                                            ui.icon("psychology", color="purple", size="1.3rem")
                                            ui.label("Semantic").classes("font-bold text-purple-700")
                                        ui.label("Vector memory in ChromaDB. Stores observations; retrieved by similarity.").classes("text-xs text-gray-500 mb-3")
                                        sm_cb = ui.switch("Enable", value=defn.memory_config.semantic)
                                        form["semantic"] = sm_cb

                                # System prompt explicit override
                                ui.separator().classes("my-4")
                                with ui.expansion("Advanced: explicit system prompt override", icon="code").classes("w-full"):
                                    ui.label("If set, this replaces the auto-generated prompt from the 6 blocks.").classes("text-xs text-gray-400 mb-2")
                                    sp_inp = ui.textarea(
                                        value=defn.system_prompt,
                                        placeholder="Leave blank to use auto-generated prompt from blocks above.",
                                    ).classes("w-full").props("outlined rows=5")
                                    form["system_prompt"] = sp_inp

                            # ═══════════════════════════════════════════
                            # TAB: TEST
                            # ═══════════════════════════════════════════
                            _tab_panels["test"] = ui.column().classes("w-full gap-3")
                            _tab_panels["test"].set_visibility(False)
                            with _tab_panels["test"]:
<<<<<<< HEAD
                                _help("Test — Try Your Agent", [
                                    "Type a message and press Enter to run the agent — you'll see its full ReAct loop.",
                                    "Watch the pipeline area to see which tools were called and what they returned.",
                                    "If the agent gives a wrong answer, note the failure and add a Knowledge entry or go to Training.",
                                    "Use the model selector to test the same agent with different LLMs.",
                                    "The test runs are NOT saved to training data unless you create a training session first.",
                                ], tips=[
                                    "Test with edge cases and adversarial inputs — try to make it fail.",
                                    "If the agent loops or times out, reduce Max Iterations in the Focus tab.",
                                    "Check the Thinking block (▶) to see the agent's reasoning before tool calls.",
                                ])
=======
>>>>>>> origin/main
                                ui.label("Run a live test against this agent (auto-saves first)").classes("text-xs text-gray-400 mb-3")

                                task_inp = ui.input(
                                    "Task / prompt",
                                    placeholder="Write a Python function that reverses a string",
                                ).classes("w-full").props("outlined dense")

                                use_react = ui.checkbox("Use ReAct loop (tool calling)", value=False)

                                output_area = ui.column().classes(
                                    "w-full mt-3 gap-2 p-3 bg-gray-50 border rounded min-h-24"
                                )
                                output_area.set_visibility(False)

                                async def run_test():
                                    await do_save()  # save before test
                                    defn2 = current_defn["v"]
                                    if not defn2:
                                        return
                                    task = task_inp.value.strip()
                                    if not task:
                                        return

                                    output_area.set_visibility(True)
                                    output_area.clear()

                                    ctx = {
                                        "user_id": user_id,
                                        "session_id": "test",
                                        "workspace": "default",
                                        "role": "admin",
                                    }

                                    from agents.custom_agent import CustomAgentExecutor
                                    executor = CustomAgentExecutor()

                                    with output_area:
                                        status_lbl = ui.label("⏳ Running…").classes("text-sm text-blue-600")
                                        response_lbl = ui.label("").classes("text-sm whitespace-pre-wrap font-mono")

                                    if use_react.value:
                                        async for event in executor.run_agentic(defn2, task, ctx):
                                            t = event["type"]
                                            c = event["content"]
                                            with output_area:
                                                if t == "thought":
                                                    ui.label(f"💭 {c[:200]}").classes("text-xs text-gray-500 border-l-2 border-blue-200 pl-2")
                                                elif t == "tool_call":
                                                    ui.label(f"🔧 {c}").classes("text-xs font-mono text-orange-600")
                                                elif t == "observation":
                                                    ui.label(f"👁 {c[:200]}").classes("text-xs text-green-600")
                                                elif t == "final":
                                                    response_lbl.text = c
                                    else:
                                        result = await executor.run(defn2, task, ctx)
                                        response_lbl.text = result

                                    status_lbl.text = "✓ Done"

                                ui.button("▶ Run Test", icon="play_arrow",
                                          on_click=run_test).classes("bg-green-600 text-white mt-2").props("dense")

<<<<<<< HEAD
                            # ═══════════════════════════════════════════
                            # TAB: TRAINING
                            # ═══════════════════════════════════════════
                            _tab_panels["training"] = ui.column().classes("w-full gap-3")
                            _tab_panels["training"].set_visibility(False)
                            with _tab_panels["training"]:
                                _help("Training — Improve Your Agent Over Time", [
                                    "Training is a 5-step cycle: Collect → Review → Learn → Evaluate → Deploy.",
                                    "Step 1 (Dashboard): Create a training session to start capturing interactions.",
                                    "Step 2 (Review Queue): Approve good responses and reject/correct bad ones.",
                                    "Step 3 (Learning): Verify the rules the agent extracted from your feedback.",
                                    "Step 4 (Evaluation): Run benchmark tests to measure accuracy with a scored dataset.",
                                    "Step 5 (Deployment): When readiness ≥ 60%, create a version and promote it.",
                                ], tips=[
                                    "You need at least 10-20 reviewed examples before the readiness score becomes meaningful.",
                                    "Training is iterative — run several collect→review→evaluate cycles for best results.",
                                ])
                                if defn.agent_id:
                                    try:
                                        from ui.training_panel import render_training_tab
                                        training_container = ui.column().classes("w-full gap-2")
                                        with training_container:
                                            ui.label("Loading training panel…").classes("text-gray-400 text-xs")

                                        async def _load_training_panel(
                                            _agent_id=defn.agent_id, _user_id=user_id, _col=training_container
                                        ):
                                            await render_training_tab(_col, _agent_id, _user_id)

                                        asyncio.ensure_future(_load_training_panel())
                                    except ImportError:
                                        ui.label(
                                            "Training panel not available — training module not installed."
                                        ).classes("text-orange-400 text-sm p-4")
                                else:
                                    ui.label(
                                        "Save the agent first to enable the Training panel."
                                    ).classes("text-gray-400 text-sm p-4")

=======
>>>>>>> origin/main
                        # ── Save / Delete buttons ─────────────────────
                        with ui.row().classes("gap-3 mt-4"):

                            async def do_save():
                                defn = current_defn["v"]
                                if not defn:
                                    return
                                # Harvest all form values
                                defn.name = form.get("name", ui.input()).value or defn.name
                                defn.description = form.get("description", ui.input()).value or ""

                                rp = defn.role_playing
                                rp.persona = form.get("persona", ui.textarea()).value or ""
                                rp.tone = form.get("tone", ui.select(options=[])).value or "professional"
                                rp.language = form.get("language", ui.input()).value or "English"

                                fc = defn.focus
                                fc.domain = form.get("domain", ui.select(options=[])).value or "general"
                                fc.objective = form.get("objective", ui.input()).value or ""
                                raw_c = form.get("constraints", ui.textarea()).value or ""
                                fc.constraints = [l.strip() for l in raw_c.splitlines() if l.strip()]

                                _m_widget = form.get("model")
                                defn.model = (_m_widget.value if _m_widget else "") or ""
                                defn.output_format = form.get("output_format", ui.select(options=[])).value or ""
                                temp_val = form.get("temperature")
                                defn.temperature = float(temp_val.value) if temp_val else 0.7
                                iter_val = form.get("max_iterations")
                                defn.max_iterations = int(iter_val.value) if iter_val else 5

                                tc = defn.tools_config
                                tc.platform_tools = [n for n, cb in form.get("tool_checks", {}).items() if cb.value]
                                tc.mcp_servers = [sid for sid, cb in form.get("mcp_server_checks", {}).items() if cb.value]

                                co = defn.cooperation
                                cd = form.get("can_delegate"); co.can_delegate = cd.value if cd else False
                                cbd = form.get("can_be_delegated"); co.can_be_delegated = cbd.value if cbd else True
                                sm = form.get("share_memory"); co.share_memory = sm.value if sm else False
                                cs = form.get("collab_style"); co.collaboration_style = cs.value if cs else "sequential"
                                raw_d = form.get("delegate_to", ui.textarea()).value or ""
                                co.delegate_to = [l.strip() for l in raw_d.splitlines() if l.strip()]

                                gr = defn.guardrails
                                sfm = form.get("safe_mode"); gr.safe_mode = sfm.value if sfm else True
                                cit = form.get("require_citations"); gr.require_citations = cit.value if cit else False
                                raw_ft = form.get("forbidden_topics", ui.textarea()).value or ""
                                gr.forbidden_topics = [l.strip() for l in raw_ft.splitlines() if l.strip()]
                                raw_fa = form.get("forbidden_actions", ui.textarea()).value or ""
                                gr.forbidden_actions = [l.strip() for l in raw_fa.splitlines() if l.strip()]
                                raw_cr = form.get("custom_rules", ui.textarea()).value or ""
                                gr.custom_rules = [l.strip() for l in raw_cr.splitlines() if l.strip()]
                                mrt = form.get("max_response_tokens")
                                gr.max_response_tokens = int(mrt.value) if mrt else 2048

                                mc = defn.memory_config
                                stcb = form.get("short_term"); mc.short_term = stcb.value if stcb else True
                                stw = form.get("short_term_window"); mc.short_term_window = int(stw.value) if stw else 20
                                ltcb = form.get("long_term"); mc.long_term = ltcb.value if ltcb else False
                                raw_lk = form.get("long_term_keys", ui.input()).value or ""
                                mc.long_term_keys = [k.strip() for k in raw_lk.split(",") if k.strip()]
                                semcb = form.get("semantic"); mc.semantic = semcb.value if semcb else False

                                sp_widget = form.get("system_prompt")
                                defn.system_prompt = sp_widget.value if sp_widget else ""

                                await save_agent_definition(defn, user_id)
                                ui.notify(f"Agent '{defn.name}' saved!", type="positive")
                                await refresh_list()

                            ui.button("💾 Save Agent", on_click=do_save).classes("bg-blue-600 text-white")

                            if defn.agent_id:
                                async def do_delete(aid=defn.agent_id):
                                    await _delete_agent(aid)
                                    current_defn["v"] = None
                                    editor_col.clear()
                                    with editor_col:
                                        ui.label("Agent deleted. Create a new one →").classes("text-gray-400 text-sm")
                                    ui.notify("Agent deleted", type="warning")
                                    await refresh_list()

                                ui.button("🗑 Delete", on_click=do_delete).classes("bg-red-100 text-red-700").props("flat")

                            # Full system prompt preview button
                            async def preview_prompt():
                                await do_save()
                                defn2 = current_defn["v"]
                                if defn2:
                                    prompt = defn2.build_system_prompt()
                                    with ui.dialog() as dlg, ui.card().classes("w-full max-w-2xl"):
                                        ui.label("Generated System Prompt").classes("text-lg font-bold mb-2")
                                        ui.label(prompt).classes("text-sm whitespace-pre-wrap font-mono bg-gray-50 p-3 rounded max-h-96 overflow-auto")
                                        ui.button("Close", on_click=dlg.close).props("flat")
                                    dlg.open()

                            ui.button("👁 Preview Prompt", on_click=preview_prompt).props("flat")
