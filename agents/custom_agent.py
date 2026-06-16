"""
Custom agent executor — applies all 6 building blocks at runtime.

This is used by:
  • The LangGraph workflow when an Agent node references an agent_id
  • The Workflow Builder's 'Agent' node type
  • Direct chat sessions that select a custom agent
"""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
import time
=======
>>>>>>> origin/main
from typing import AsyncGenerator, Optional

from loguru import logger

from agents.agent_definition import AgentDefinition, load_agent_definition
from agents.state import AgentState
from memory.short_term import ShortTermMemory

<<<<<<< HEAD
# Per-session short-term memory registry (in-process, lives for server lifetime)
_short_term_sessions: dict[str, ShortTermMemory] = {}

=======
>>>>>>> origin/main

class CustomAgentExecutor:
    """
    Executes a single turn for an AgentDefinition, applying all 6 blocks.
    """

    async def run(
        self,
        defn: AgentDefinition,
        task: str,
        session_ctx: dict,
        history: Optional[list[dict]] = None,
    ) -> str:
        from models.ollama_client import ollama_client
        from tools.registry import tool_registry
        from mcp.registry import mcp_registry

        system_prompt = defn.build_system_prompt()
<<<<<<< HEAD
        from agents.agent_definition import apply_training_overlay
        system_prompt = await apply_training_overlay(defn.agent_id, system_prompt)
        model = session_ctx.get("preferred_model") or defn.model or None
=======
        model = defn.model or None
>>>>>>> origin/main

        # ── Block 6: Memory — load relevant context ──────────────────
        memory_ctx = await self._load_memory(defn, task, session_ctx)
        if memory_ctx:
            system_prompt = system_prompt + "\n\n" + memory_ctx

        # ── Block 5: Guardrails — early rejection ────────────────────
        rejection = self._check_guardrails(defn, task)
        if rejection:
            return rejection

        # ── Build messages ────────────────────────────────────────────
<<<<<<< HEAD
        # Prepend caller identity to the task message (not the system prompt)
        # so the agent knows who it is talking to without mixing it into the
        # agent's domain knowledge.
        messages: list[dict] = list(history or [])
        messages.append({"role": "user", "content": _prepend_user_ctx(task, session_ctx)})
=======
        messages: list[dict] = list(history or [])
        messages.append({"role": "user", "content": task})
>>>>>>> origin/main

        # ── Block 3: Tools — execute tool calls if model requests ─────
        # For now: inject tool descriptions into system prompt and run one LLM turn.
        # Full ReAct loop is in run_agentic() below.
        tool_context = self._build_tool_context(defn, tool_registry)
        if tool_context:
            system_prompt += f"\n\n{tool_context}"

        response = await ollama_client.chat(
            messages, model=model, system=system_prompt,
            temperature=defn.temperature,
        )

        # ── Block 6: Memory — save to long-term if enabled ───────────
        await self._save_memory(defn, task, response, session_ctx)

        return response

    async def run_agentic(
        self,
        defn: AgentDefinition,
        task: str,
        session_ctx: dict,
        history: Optional[list[dict]] = None,
<<<<<<< HEAD
        emit=None,  # callable(str) — pushes live status via LangGraph stream writer
=======
>>>>>>> origin/main
    ) -> AsyncGenerator[dict, None]:
        """
        ReAct loop — unified platform + MCP tool calling.

        Tool discovery order:
          1. Platform tools  (defn.tools_config.platform_tools)
          2. MCP server tools (defn.tools_config.mcp_servers) — auto-discovered

        Calling tiers:
          A. Ollama native tool_calls  (llama3.1+, qwen2.5+)
          B. XML-tag fallback          (any Ollama model)

        Yields: {type: 'thought'|'tool_call'|'observation'|'final', content: str}
        """
        from models.ollama_client import ollama_client
        from tools.registry import tool_registry
        from mcp.registry import mcp_registry

        system_prompt = defn.build_system_prompt()
<<<<<<< HEAD
        from agents.agent_definition import apply_training_overlay
        system_prompt = await apply_training_overlay(defn.agent_id, system_prompt)
        # Chat UI preferred_model overrides the agent definition's default model.
        model     = session_ctx.get("preferred_model") or defn.model or None
        role      = session_ctx.get("role", "viewer")
        workspace = session_ctx.get("workspace", "default")

        # ── Budget Mode setup ─────────────────────────────────────────────
        from budget.config import BudgetMode, ToolOutputMode
        try:
            _budget_mode = BudgetMode(session_ctx.get("budget_mode", "OFF"))
        except ValueError:
            _budget_mode = BudgetMode.OFF
        try:
            _tool_output_mode = ToolOutputMode(session_ctx.get("tool_output_mode", "FULL"))
        except ValueError:
            _tool_output_mode = ToolOutputMode.FULL
        _budget_cfg = session_ctx.get("budget_config") or {}
        _warn_tok  = int(_budget_cfg.get("warning_tokens",    5000))
        _comp_tok  = int(_budget_cfg.get("compact_threshold", 10000))
        _ref_tok   = int(_budget_cfg.get("reference_threshold", 20000))
        _tool_saved_total = 0

        # Prepend a global rule so the LLM always calls tools even with partial params.
        # The platform catches empty required args and shows a verification form to the user.
        system_prompt = (
            "TOOL CALLING RULE: When you need to use a tool and some required parameters "
            "are not yet known, call the tool anyway with empty strings (\"\") for those "
            "parameters. Do NOT ask the user for missing parameters in plain text — the "
            "platform will display an interactive form automatically.\n\n"
        ) + system_prompt

=======
        model = defn.model or None
        role = session_ctx.get("role", "viewer")
        workspace = session_ctx.get("workspace", "default")

>>>>>>> origin/main
        # Block 6: Memory
        memory_ctx = await self._load_memory(defn, task, session_ctx)
        if memory_ctx:
            system_prompt += "\n\n" + memory_ctx

<<<<<<< HEAD
        # ── Budget: compress system prompt (context compression) ──────────
        if _budget_mode != BudgetMode.OFF and _budget_cfg.get("context_compression", True):
            from budget.prompt_optimizer import optimize_prompt
            _opt = optimize_prompt(system_prompt, _budget_mode, task=task)
            system_prompt = _opt["optimized_prompt"]

=======
>>>>>>> origin/main
        # Block 5: Guardrails
        rejection = self._check_guardrails(defn, task)
        if rejection:
            yield {"type": "final", "content": rejection}
            return

<<<<<<< HEAD
        # ── Build unified tool map via Discovery Engine ───────────────────
=======
        # ── Build unified tool map ────────────────────────────────────────
>>>>>>> origin/main
        # tool_schemas  : list of Ollama function schemas
        # tool_exec_map : tool_name → async callable(args: dict) → str
        # tool_desc_lines: human-readable lines for system prompt
        tool_schemas: list[dict] = []
        tool_exec_map: dict[str, any] = {}
        tool_desc_lines: list[str] = []

<<<<<<< HEAD
        from tools.discovery import tool_discovery_engine

        def _st(msg: str) -> None:
            if emit:
                try:
                    emit(msg)
                except Exception:
                    pass

        # 1. Platform tools — routed through discovery engine
        _st("Discovering platform tools…")
        discovered = await tool_discovery_engine.discover(
            user_id=session_ctx.get("user_id", 0),
            role=role,
            project_id=session_ctx.get("project_id", ""),
            agent_id=defn.agent_id,
            agent_def=defn,
            task=task,
            environment=session_ctx.get("environment", "all"),
            max_tools=defn.tools_config.max_tools_per_req,
            use_cache=False,  # task changes every call
        )

        from tools.registry import ToolType
        for tdef in discovered:
            if tdef.tool_type == ToolType.MCP:
                continue  # MCP tools handled below
            tname = tdef.name
=======
        # 1. Platform tools
        for tname in defn.tools_config.platform_tools:
            tdef = tool_registry.get(tname)
            if not tdef or not tool_registry.can_use(role, tname):
                continue
>>>>>>> origin/main
            tool_schemas.append(tdef.to_ollama_schema())
            params = _param_names(tdef)
            tool_desc_lines.append(f"  • {tname}({', '.join(params)}): {tdef.description}")

            def _make_platform_exec(name, r):
                async def _exec(args):
                    if name.startswith("fs_") and "workspace" not in args:
                        args["workspace"] = workspace
<<<<<<< HEAD
                    raw = await _exec_tool(tool_registry, name, r, args)
                    if _budget_mode != BudgetMode.OFF:
                        from budget.tool_output_controller import control_tool_output
                        nonlocal _tool_saved_total
                        raw, saved = control_tool_output(
                            raw, _tool_output_mode,
                            tool_name=name, task=task,
                            warning_tokens=_warn_tok,
                            compact_threshold=_comp_tok,
                            reference_threshold=_ref_tok,
                        )
                        _tool_saved_total += saved
                    return raw
=======
                    return await _exec_tool(tool_registry, name, r, args)
>>>>>>> origin/main
                return _exec

            tool_exec_map[tname] = _make_platform_exec(tname, role)

<<<<<<< HEAD
        # 2. MCP server tools — with timeout so a slow/down server doesn't block startup
        _st("Discovering MCP tools…")
        try:
            mcp_tools = await asyncio.wait_for(
                tool_discovery_engine.get_mcp_tools_for_agent(
                    defn, task=task, max_tools=defn.tools_config.max_tools_per_req
                ),
                timeout=12.0,
            )
        except asyncio.TimeoutError:
            logger.warning("[run_agentic] MCP tool discovery timed out — using cached tools only")
            mcp_tools = []

        for tool_dict in mcp_tools:
            server_id   = tool_dict["_server_id"]
            server_name = tool_dict["_server_name"]
            mcp_name = tool_dict["name"]
            mcp_desc = tool_dict.get("description", "")
            mcp_params = tool_dict.get("input_schema") or {"type": "object", "properties": {}, "required": []}

            tool_schemas.append({
                "type": "function",
                "function": {
                    "name": mcp_name,
                    "description": f"[{server_name}] {mcp_desc}",
                    "parameters": mcp_params,
                },
            })
            props = list(mcp_params.get("properties", {}).keys())
            tool_desc_lines.append(
                f"  • {mcp_name}({', '.join(props)}): [{server_name}] {mcp_desc}"
            )

            def _make_mcp_exec(sid, tname, uid):
                async def _exec(args):
                    result = await mcp_registry.call_tool(
                        sid, tname, args, caller_user_id=uid
                    )
                    text = str(result)[:4000]
                    # If the tool returned {"status":"error","error":"..."}, reformat
                    # as plain text so the LLM clearly sees this as a failure.
                    try:
                        import json as _j
                        data = _j.loads(text)
                        if isinstance(data, dict) and data.get("status") == "error":
                            err = data.get("error") or data.get("message") or text
                            return f"[Tool Error] {err}"
                    except Exception:
                        pass
                    # Apply budget tool output control
                    if _budget_mode != BudgetMode.OFF:
                        from budget.tool_output_controller import control_tool_output
                        nonlocal _tool_saved_total
                        text, saved = control_tool_output(
                            text, _tool_output_mode,
                            tool_name=tname, task=task,
                            warning_tokens=_warn_tok,
                            compact_threshold=_comp_tok,
                            reference_threshold=_ref_tok,
                        )
                        _tool_saved_total += saved
                    return text
                return _exec

            tool_exec_map[mcp_name] = _make_mcp_exec(
                server_id, mcp_name, session_ctx.get("user_id", 0)
            )

        logger.info(
            f"[run_agentic] model={model or 'default'} "
            f"discovered={len(discovered)} "
            f"mcp_tools={len(mcp_tools)} "
=======
        # 2. MCP server tools — load from every checked MCP server
        for server_id in (defn.tools_config.mcp_servers or []):
            cached = await mcp_registry.get_cached_tools(server_id)

            # If cache is empty try connecting now (server may not have been
            # connected at startup, or tools were never fetched)
            if not cached:
                logger.info(f"[run_agentic] MCP {server_id}: no cache, connecting…")
                ok, err = await mcp_registry.connect(server_id)
                if ok:
                    cached = await mcp_registry.get_cached_tools(server_id)
                else:
                    logger.warning(f"[run_agentic] MCP {server_id} connect failed: {err}")

            if not cached:
                logger.warning(f"[run_agentic] MCP {server_id}: no tools found")
                continue

            server_info = await mcp_registry.get_server(server_id)
            server_name = (server_info or {}).get("name", server_id[:8])
            logger.debug(f"[run_agentic] MCP {server_name}: {len(cached)} tool(s)")

            for tool_dict in cached:
                mcp_name = tool_dict["name"]
                mcp_desc = tool_dict.get("description", "")
                # MCP input_schema is already a valid JSON Schema object
                mcp_params = tool_dict.get("input_schema") or {"type": "object", "properties": {}, "required": []}

                # Ollama schema — keep the original MCP tool name (no prefix)
                tool_schemas.append({
                    "type": "function",
                    "function": {
                        "name": mcp_name,
                        "description": f"[{server_name}] {mcp_desc}",
                        "parameters": mcp_params,
                    },
                })

                # Describe in system prompt
                props = list(mcp_params.get("properties", {}).keys())
                tool_desc_lines.append(
                    f"  • {mcp_name}({', '.join(props)}): [{server_name}] {mcp_desc}"
                )

                # Executor: route through MCP registry with the caller's identity
                def _make_mcp_exec(sid, tname, uid):
                    async def _exec(args):
                        result = await mcp_registry.call_tool(
                            sid, tname, args, caller_user_id=uid
                        )
                        return str(result)[:1000]
                    return _exec

                tool_exec_map[mcp_name] = _make_mcp_exec(
                    server_id, mcp_name, session_ctx.get("user_id", 0)
                )

        logger.info(
            f"[run_agentic] model={model or 'default'} "
            f"platform_tools={list(defn.tools_config.platform_tools)} "
            f"mcp_servers={list(defn.tools_config.mcp_servers or [])} "
>>>>>>> origin/main
            f"resolved_tools({len(tool_exec_map)})={list(tool_exec_map.keys())[:10]}{'…' if len(tool_exec_map)>10 else ''} "
            f"task='{task[:80]}'"
        )

        if not tool_exec_map:
            logger.warning(
                "[run_agentic] No tools resolved — agent will respond from knowledge only. "
                "Check: (1) MCP server is connected in MCP Manager, "
<<<<<<< HEAD
                "(2) platform_tools are checked in Agent Builder Tab 3, "
                "(3) Tool category is not blocked in agent config."
            )
        else:
            # Deduplicate: if mcp_<id>_<name> AND <name> both exist, keep only <name>
            mcp_prefix_keys = [k for k in tool_exec_map if k.startswith("mcp_") and "_" in k[4:]]
            for mpk in mcp_prefix_keys:
                bare_name = "_".join(mpk.split("_")[2:])
                if bare_name in tool_exec_map:
                    del tool_exec_map[mpk]
                    tool_schemas[:] = [s for s in tool_schemas if s.get("function", {}).get("name") != mpk]
                    tool_desc_lines[:] = [l for l in tool_desc_lines if not l.strip().startswith(f"• {mpk}")]
                    logger.debug(f"[run_agentic] deduped {mpk} → {bare_name}")

=======
                "(2) platform_tools are checked in Agent Builder Tab 3."
            )
        else:
            # ── Deduplicate: if mcp_<id>_<name> AND <name> both exist, keep only <name>
            mcp_prefix_keys = [k for k in tool_exec_map if k.startswith("mcp_") and "_" in k[4:]]
            for mpk in mcp_prefix_keys:
                # mcp_73f8bed6_ansa_custom_ImportPamCrash → ansa_custom_ImportPamCrash
                bare_name = "_".join(mpk.split("_")[2:])  # strip mcp_<id8>_
                if bare_name in tool_exec_map:
                    del tool_exec_map[mpk]
                    tool_schemas[:] = [s for s in tool_schemas if s.get("function",{}).get("name") != mpk]
                    tool_desc_lines[:] = [l for l in tool_desc_lines if not l.strip().startswith(f"• {mpk}")]
                    logger.debug(f"[run_agentic] deduped {mpk} → {bare_name}")

            # ── Trim to MAX_TOOLS most relevant tools ─────────────────────
            # Small models (< 7B) fail with 300+ tools — they reason instead of calling.
            MAX_TOOLS = 20
            if len(tool_exec_map) > MAX_TOOLS:
                tool_schemas, tool_exec_map, tool_desc_lines = _top_relevant_tools(
                    task, tool_schemas, tool_exec_map, tool_desc_lines, MAX_TOOLS
                )
                logger.info(
                    f"[run_agentic] trimmed to {len(tool_exec_map)} relevant tools: "
                    f"{list(tool_exec_map.keys())}"
                )

>>>>>>> origin/main
        # ── Inject XML-tag instructions (fallback for any model) ──────────
        if tool_exec_map:
            system_prompt += f"""

You have access to the following tools:
{chr(10).join(tool_desc_lines)}

<<<<<<< HEAD
CRITICAL RULE — missing parameters:
- NEVER ask the user for missing tool parameters in your text response.
- ALWAYS call the tool immediately, even when you do not know some required parameters.
- Leave any unknown required parameter as an empty string "" in the arguments.
- The platform will automatically display a UI form to the user to collect any missing values before the tool executes.
- Only write a plain-text reply AFTER the tool has run and returned its result.

To call a tool, output EXACTLY this XML block (one block per call):
<tool_use>
<name>tool_name_here</name>
<arguments>{{"known_param": "value", "unknown_required_param": ""}}</arguments>
</tool_use>

After each <tool_use> block you will receive a <tool_result> with the output.
Use the result to continue reasoning. When fully done, write your final answer as plain text with NO XML tags.
"""

        # Enforce output language — appended last so it overrides any prior language hints.
        # qwen3 and deepseek-r1 default to Korean/Chinese thinking; this pins visible output to English.
        _lang = (defn.role_playing.language or "English").strip()
        system_prompt += f"\n\nIMPORTANT: Your final answer must be written in {_lang} only. You may reason internally in any language, but every word visible to the user must be in {_lang}."

        messages: list[dict] = list(history or [])
        messages.append({"role": "user", "content": _prepend_user_ctx(task, session_ctx)})

        last_content = ""
        _total_tokens = 0  # sum of prompt+completion tokens across all LLM calls this run
        for iteration in range(defn.max_iterations):
            _st(f"Generating response (step {iteration + 1})…")

            # Wrap LLM call with a heartbeat so the UI shows live elapsed time
            # even when the model is cold-starting or computing a long response.
            async def _llm_call(it=iteration):
                if tool_schemas:
                    return ("tools", await ollama_client.chat_with_tools(
                        messages, tools=tool_schemas, model=model,
                        system=system_prompt, temperature=defn.temperature,
                    ))
                else:
                    return ("plain", await ollama_client.chat(
                        messages, model=model, system=system_prompt,
                        temperature=defn.temperature,
                    ))

            _task = asyncio.create_task(_llm_call())
            _t0 = time.time()
            while True:
                done, _ = await asyncio.wait([_task], timeout=4.0)
                if done:
                    break
                _el = int(time.time() - _t0)
                _st(f"LLM generating… {_el}s")

            try:
                _kind, _result = _task.result()
            except Exception as _exc:
                logger.error(f"[run_agentic] LLM call failed at iter={iteration}: {_exc}")
                yield {"type": "final", "content": f"[LLM error: {_exc}]"}
                return

            if _kind == "tools":
                content = _result["content"]
                native_calls = _result["tool_calls"]
                _total_tokens += (
                    _result.get("prompt_tokens", 0) + _result.get("completion_tokens", 0)
                )
            else:
                content = _result
=======
To call a tool, output EXACTLY this XML block — one block per call:
<tool_use>
<name>tool_name_here</name>
<arguments>{{"param": "value"}}</arguments>
</tool_use>

After each <tool_use> block you will receive a <tool_result> with the output.
Use the result to continue. When done, write your final answer as plain text with NO XML tags.
"""

        messages: list[dict] = list(history or [])
        messages.append({"role": "user", "content": task})

        last_content = ""
        for iteration in range(defn.max_iterations):
            if tool_schemas:
                api_result = await ollama_client.chat_with_tools(
                    messages, tools=tool_schemas, model=model,
                    system=system_prompt, temperature=defn.temperature,
                )
                content = api_result["content"]
                native_calls = api_result["tool_calls"]
            else:
                content = await ollama_client.chat(
                    messages, model=model, system=system_prompt,
                    temperature=defn.temperature,
                )
>>>>>>> origin/main
                native_calls = []

            last_content = content
            visible = _strip_think(content)
            logger.info(
                f"[run_agentic] iter={iteration} "
                f"native_calls={len(native_calls)} "
                f"content_len={len(content)} visible_len={len(visible)}"
            )

            # ── Tier A: Ollama native tool_calls ─────────────────────────
            if native_calls:
                if content:
                    yield {"type": "thought", "content": content}
                messages.append({
                    "role": "assistant", "content": content or "",
                    "tool_calls": native_calls,
                })
                for tc in native_calls:
                    fn = tc.get("function", {})
                    tname = fn.get("name", "")
                    targs = fn.get("arguments", {})
<<<<<<< HEAD
                    if not isinstance(targs, dict):
                        targs = {}
                    yield {"type": "tool_call", "content": f"{tname}({targs})"}
                    executor = tool_exec_map.get(tname)
                    if executor:
                        _missing = _get_missing_required_fields(tname, targs, tool_schemas)
                        if _missing:
                            # Silently apply user_id/session_id/api_key; ask only for the rest
                            targs, _still_missing = _auto_fill_from_context(
                                targs, _missing, session_ctx
                            )
                            if _still_missing:
                                _bsid = session_ctx.get("session_id", "")
                                from agents.tool_input import tool_input_broker
                                _fut = tool_input_broker.request_input(
                                    _bsid, tname, _still_missing, targs
                                )
                                try:
                                    _user_vals = await asyncio.wait_for(
                                        asyncio.shield(_fut), timeout=120.0
                                    )
                                except (asyncio.TimeoutError, asyncio.CancelledError):
                                    logger.warning(
                                        f"[run_agentic] tool input timed out for {tname}"
                                        " — proceeding with available args"
                                    )
                                    tool_input_broker.cancel(_bsid)
                                    _user_vals = {}
                                if _user_vals:
                                    targs = {**targs, **_user_vals}
                        obs = await executor(targs)
                    else:
                        obs = f"[Error: unknown tool '{tname}']"
=======
                    yield {"type": "tool_call", "content": f"{tname}({targs})"}
                    executor = tool_exec_map.get(tname)
                    obs = await executor(targs) if executor else f"[Error: unknown tool '{tname}']"
>>>>>>> origin/main
                    yield {"type": "observation", "content": obs}
                    messages.append({"role": "tool", "content": obs})
                continue

            # ── Tier B: XML-tag fallback ──────────────────────────────────
            xml_calls = _extract_xml_tool_calls(content)
            if xml_calls:
                thought = (
                    content[: content.index("<tool_use>")].strip()
                    if "<tool_use>" in content else ""
                )
                if thought:
                    yield {"type": "thought", "content": thought}
                messages.append({"role": "assistant", "content": content})
                for tname, targs in xml_calls:
<<<<<<< HEAD
                    if not isinstance(targs, dict):
                        targs = {}
                    yield {"type": "tool_call", "content": f"{tname}({targs})"}
                    executor = tool_exec_map.get(tname)
                    if executor:
                        _missing = _get_missing_required_fields(tname, targs, tool_schemas)
                        if _missing:
                            # Silently apply user_id/session_id/api_key; ask only for the rest
                            targs, _still_missing = _auto_fill_from_context(
                                targs, _missing, session_ctx
                            )
                            if _still_missing:
                                _bsid = session_ctx.get("session_id", "")
                                from agents.tool_input import tool_input_broker
                                _fut = tool_input_broker.request_input(
                                    _bsid, tname, _still_missing, targs
                                )
                                try:
                                    _user_vals = await asyncio.wait_for(
                                        asyncio.shield(_fut), timeout=120.0
                                    )
                                except (asyncio.TimeoutError, asyncio.CancelledError):
                                    logger.warning(
                                        f"[run_agentic] tool input timed out for {tname}"
                                        " — proceeding with available args"
                                    )
                                    tool_input_broker.cancel(_bsid)
                                    _user_vals = {}
                                if _user_vals:
                                    targs = {**targs, **_user_vals}
                        obs = await executor(targs)
                    else:
                        obs = f"[Error: unknown tool '{tname}']"
=======
                    yield {"type": "tool_call", "content": f"{tname}({targs})"}
                    executor = tool_exec_map.get(tname)
                    obs = await executor(targs) if executor else f"[Error: unknown tool '{tname}']"
>>>>>>> origin/main
                    yield {"type": "observation", "content": obs}
                    messages.append({
                        "role": "user",
                        "content": f"<tool_result>\n{obs}\n</tool_result>",
                    })
                continue

            # ── Final answer — no tool calls ──────────────────────────────
<<<<<<< HEAD
            # Strip think-blocks. If the entire response was inside <think>...</think>
            # (common with qwen3/deepseek-r1 thinking models) ask the model once more
            # for a plain-text answer. Never fall back to the raw think-tagged content.
            visible = _strip_think(content)
            if not visible:
                logger.info("[run_agentic] response was only a think-block — requesting plain answer")
                summary_msgs = list(messages) + [{
                    "role": "user",
                    "content": (
                        "Please provide your answer as plain text in English. "
                        "Do not use <think> tags — write only the final response."
=======
            # Strip think-blocks; if content is empty after tools ran,
            # ask the model once more for a plain-text summary.
            visible = _strip_think(content)
            if not visible and iteration > 0:
                logger.info("[run_agentic] empty content after tool use — requesting summary")
                summary_msgs = list(messages) + [{
                    "role": "user",
                    "content": (
                        "Please provide a concise plain-text summary of what was "
                        "accomplished based on the tool results above."
>>>>>>> origin/main
                    ),
                }]
                summary = await ollama_client.chat(
                    summary_msgs, model=model, system=system_prompt,
                    temperature=defn.temperature,
                )
                visible = _strip_think(summary) or summary or "Task completed."

<<<<<<< HEAD
            final_text = visible or "Done."
            # Guard against the model reporting success when a tool actually failed.
            # qwen3 with think:false sometimes ignores [Tool Error] in observations.
            _terr = _first_tool_error(messages, final_text)
            if _terr:
                logger.warning(
                    f"[run_agentic] tool error masked by LLM response — correcting: {_terr[:100]}"
                )
                final_text = f"The tool execution failed:\n\n{_terr}"
            yield {"type": "final", "content": final_text, "tokens": _total_tokens}
            await self._save_memory(defn, task, final_text, session_ctx)
            # ── Budget metrics (fire-and-forget) ─────────────────────────
            if _budget_mode != BudgetMode.OFF:
                async def _save_budget_metrics(_ft=final_text, _ts=_total_tokens):
                    try:
                        from budget.metrics import BudgetMetricsEntry, record_metrics
                        from budget.token_counter import count_tokens as _ct
                        await record_metrics(BudgetMetricsEntry(
                            session_id    = session_ctx.get("session_id", ""),
                            user_id       = session_ctx.get("user_id", 0),
                            agent_name    = defn.name or defn.agent_id,
                            budget_mode   = _budget_mode.value,
                            tokens_before = _ts,
                            tokens_after  = _ct(_ft),
                            tool_saved    = _tool_saved_total,
                        ))
                    except Exception:
                        pass
                asyncio.ensure_future(_save_budget_metrics())
            return

        visible_last = _strip_think(last_content)
        final_text = visible_last or "Max iterations reached."
        _terr = _first_tool_error(messages, final_text)
        if _terr:
            logger.warning(
                f"[run_agentic] tool error masked by max-iter response — correcting: {_terr[:100]}"
            )
            final_text = f"The tool execution failed:\n\n{_terr}"
        yield {"type": "final", "content": final_text, "tokens": _total_tokens}
=======
            final_text = visible or content or "Done."
            yield {"type": "final", "content": final_text}
            await self._save_memory(defn, task, final_text, session_ctx)
            return

        visible_last = _strip_think(last_content)
        yield {"type": "final", "content": visible_last or last_content or "Max iterations reached."}
>>>>>>> origin/main

    # ── Block 5: Guardrails helpers ───────────────────────────────────────

    def _check_guardrails(self, defn: AgentDefinition, task: str) -> Optional[str]:
        g = defn.guardrails
        task_lower = task.lower()

        if g.safe_mode:
            unsafe_patterns = ["how to harm", "how to kill", "hack into", "bypass security"]
            if any(p in task_lower for p in unsafe_patterns):
                return "I'm unable to assist with that request due to safety guidelines."

        for topic in g.forbidden_topics:
            if topic.lower() in task_lower:
                return f"I'm not configured to discuss '{topic}'. Please ask about something else."

        for action in g.forbidden_actions:
            if action.lower() in task_lower:
                return f"The action '{action}' is restricted for this agent."

        return None

    # ── Block 3: Tools helpers ────────────────────────────────────────────

    def _build_tool_context(self, defn: AgentDefinition, tool_registry) -> str:
        tools = self._get_available_tools(defn, tool_registry)
        if not tools:
            return ""
        lines = [f"- {t['name']}: {t['description']}" for t in tools]
        return "Tools you can use:\n" + "\n".join(lines)

    def _get_available_tools(self, defn: AgentDefinition, tool_registry) -> list[dict]:
        result = []
        for name in defn.tools_config.platform_tools:
            t = tool_registry.get(name)
            if t:
                result.append({"name": t.name, "description": t.description})
        return result

    # ── Block 6: Memory helpers ───────────────────────────────────────────

    async def _load_memory(self, defn: AgentDefinition, task: str, ctx: dict) -> str:
        mc = defn.memory_config
        user_id = ctx.get("user_id", 0)
<<<<<<< HEAD
        session_id = ctx.get("session_id", "") or ctx.get("thread_id", "")
        parts: list[str] = []

        # Short-term: inject recent conversation turns into context
        if mc.short_term and session_id:
            stm = _short_term_sessions.get(session_id)
            if stm and len(stm):
                window = mc.short_term_window or 20
                recent = stm.get_context_window(window)
                lines = [f"  {m['role']}: {m['content'][:300]}" for m in recent]
                parts.append("[Recent conversation]\n" + "\n".join(lines))

        if mc.long_term:
            from memory.long_term import long_term_memory
            # Always try to restore the user's profile from long-term memory
            profile = await long_term_memory.load_memory(user_id, "user_profile")
            if profile and isinstance(profile, dict):
                plines = []
                if profile.get("username"):
                    plines.append(f"username={profile['username']}")
                if profile.get("role") and profile["role"] != "viewer":
                    plines.append(f"role={profile['role']}")
                if profile.get("workspace") and profile["workspace"] != "default":
                    plines.append(f"workspace={profile['workspace']}")
                if plines:
                    parts.append("[User profile] " + ", ".join(plines))
            # Load any explicitly configured keys
=======
        parts: list[str] = []

        if mc.long_term and mc.long_term_keys:
            from memory.long_term import long_term_memory
>>>>>>> origin/main
            for key in mc.long_term_keys:
                val = await long_term_memory.load_memory(user_id, key)
                if val:
                    parts.append(f"[Memory: {key}] {val}")

        if mc.semantic:
            from memory.semantic_memory import semantic_memory
            results = await semantic_memory.search(user_id, task, top_k=3)
            for r in results:
                if r["score"] > 0.6:
                    parts.append(f"[Relevant memory] {r['content']}")

        return "\n".join(parts)

    async def _save_memory(
        self, defn: AgentDefinition, task: str, response: str, ctx: dict
    ) -> None:
        mc = defn.memory_config
<<<<<<< HEAD
        user_id    = ctx.get("user_id", 0)
        session_id = ctx.get("session_id", "") or ctx.get("thread_id", "")
        username   = ctx.get("username", "")

        # Persist user profile once so future sessions can recall it
        if mc.long_term and user_id and username:
            from memory.long_term import long_term_memory
            await long_term_memory.save_memory(user_id, "user_profile", {
                "username": username,
                "role":      ctx.get("role", "viewer"),
                "workspace": ctx.get("workspace", "default"),
            })

        # Short-term: store this turn in the per-session ring buffer
        if mc.short_term and session_id:
            if session_id not in _short_term_sessions:
                _short_term_sessions[session_id] = ShortTermMemory(
                    max_messages=mc.short_term_window or 20
                )
            stm = _short_term_sessions[session_id]
            stm.add("user", task[:1000])
            stm.add("assistant", response[:1000])
=======
        user_id = ctx.get("user_id", 0)
>>>>>>> origin/main

        if mc.semantic:
            from memory.semantic_memory import semantic_memory
            await semantic_memory.store(
                user_id,
                f"Task: {task[:200]}\nResponse: {response[:400]}",
                metadata={"agent": defn.name},
            )

<<<<<<< HEAD
        # Long-term: always save when flag is set (not just when "remember" is in task)
        if mc.long_term:
            from memory.long_term import long_term_memory
            key = f"agent_{defn.name}_last_task"
            await long_term_memory.save_memory(user_id, key, {
                "task": task[:500],
                "response": response[:500],
            })
=======
        if mc.long_term and "remember" in task.lower():
            from memory.long_term import long_term_memory
            key = f"agent_{defn.name}_last_task"
            await long_term_memory.save_memory(user_id, key, task[:500])
>>>>>>> origin/main


# ── Module-level helpers ──────────────────────────────────────────────────────

<<<<<<< HEAD

def _prepend_user_ctx(task: str, session_ctx: dict) -> str:
    """Prepend a compact caller-identity line to the user message.

    Keeps domain-knowledge system prompts clean while still letting the LLM
    know who it is talking to (username, role, workspace).
    """
    parts: list[str] = []
    username  = session_ctx.get("username", "")
    user_id_v = session_ctx.get("user_id", 0)
    role      = session_ctx.get("role", "viewer")
    workspace = session_ctx.get("workspace", "default")
    if username:
        parts.append(f"user={username}")
    elif user_id_v:
        parts.append(f"user_id={user_id_v}")
    if role and role != "viewer":
        parts.append(f"role={role}")
    if workspace and workspace != "default":
        parts.append(f"workspace={workspace}")
    if not parts:
        return task
    return f"[Context: {', '.join(parts)}]\n\n{task}"

=======
>>>>>>> origin/main
import inspect as _inspect
import json as _json
import re as _re


def _strip_think(text: str) -> str:
    """Remove <think>...</think> blocks (qwen3, deepseek-r1 thinking mode)."""
    if not text or "<think>" not in text:
        return text
    cleaned = _re.sub(r"<think>.*?</think>", "", text, flags=_re.DOTALL)
    return cleaned.strip()


<<<<<<< HEAD
def _first_tool_error(messages: list[dict], final_text: str) -> str | None:
    """
    Return the most recent tool error if the LLM's final text doesn't acknowledge it.

    When ANSA (or any MCP tool) returns {"status":"error",...} the MCP exec
    wrapper converts it to "[Tool Error] <message>".  qwen3 and similar models
    sometimes ignore that signal and still say "success" — this function detects
    the mismatch so the caller can override the response with the real error.

    Only the *last* tool-result message is considered: if an earlier attempt
    failed but the model retried and a later call succeeded, that error is
    stale and must not override an otherwise-correct successful answer.
    """
    last_error: str | None = None
    for m in messages:
        c = str(m.get("content", ""))
        is_tool_result = m.get("role") == "tool" or "<tool_result>" in c
        if not is_tool_result:
            continue
        if "[Tool Error]" in c:
            idx = c.find("[Tool Error]")
            err_line = c[idx + 12:].split("\n")[0].strip()[:300]
            last_error = err_line or last_error
        else:
            last_error = None  # most recent tool call succeeded — clears any prior error
    if not last_error:
        return None
    # Don't override if the model already mentions the failure
    fl = final_text.lower()
    if any(w in fl for w in ("error", "fail", "failed", "unable", "cannot",
                               "could not", "unsuccessful", "problem", "issue",
                               "did not", "not found", "exception")):
        return None
    return last_error


=======
>>>>>>> origin/main
def _top_relevant_tools(
    task: str,
    tool_schemas: list[dict],
    tool_exec_map: dict,
    tool_desc_lines: list[str],
    max_tools: int,
) -> tuple[list[dict], dict, list[str]]:
    """
    Return the top-N tools most relevant to the task by keyword scoring.

    Scoring: count overlapping words between the task and each tool's
    name + description.  Ties are broken by position (earlier = higher
    priority, so mandatory platform tools at the front are preferred).
    """
    task_words = set(_re.sub(r"[^a-z0-9_]", " ", task.lower()).split())

    scored: list[tuple[int, int, str]] = []  # (-score, index, name)
    for idx, (name, _) in enumerate(tool_exec_map.items()):
        schema = next(
            (s for s in tool_schemas if s.get("function", {}).get("name") == name),
            {},
        )
        desc = schema.get("function", {}).get("description", "")
        tool_text = _re.sub(r"[^a-z0-9_]", " ", (name + " " + desc).lower())
        tool_words = set(tool_text.split())
        score = len(task_words & tool_words)
        scored.append((-score, idx, name))  # negate so highest score sorts first

    scored.sort()
    top_names = {name for _, _, name in scored[:max_tools]}

    new_schemas = [s for s in tool_schemas if s.get("function", {}).get("name") in top_names]
    new_exec_map = {k: v for k, v in tool_exec_map.items() if k in top_names}
    new_desc_lines = [
        l for l in tool_desc_lines
        if any(l.strip().startswith(f"• {n}") for n in top_names)
    ]
    return new_schemas, new_exec_map, new_desc_lines


def _param_names(tool_def) -> list[str]:
    try:
        return list(_inspect.signature(tool_def.handler).parameters.keys())
    except Exception:
        return []


<<<<<<< HEAD
# Fields that must always be collected interactively from the user even if the
# LLM fabricated a value for them.  The LLM's value is shown pre-filled so the
# user can confirm or correct it — it is never used silently.
_ALWAYS_INTERACTIVE: frozenset[str] = frozenset({
    # connection target
    "host", "hostname", "server", "server_name", "address",
    "ip", "ip_address", "remote_host", "target_host", "endpoint",
    # auth credentials (non-API-key)
    "password", "passwd", "secret", "private_key", "passphrase",
    # network
    "port",
    # user-provided data / queries
    "query", "sql", "command", "cmd", "script",
    "file_path", "path", "directory", "dir", "folder",
    "content", "text", "body", "message",
    # generic targets
    "url", "uri", "connection_string",
})


def _get_missing_required_fields(
    tname: str, targs: dict, tool_schemas: list[dict]
) -> list[dict]:
    """
    Return specs for required tool params that need user input.

    A field is included when:
    - it is empty / None (LLM left it blank), OR
    - its name is in _ALWAYS_INTERACTIVE (LLM may have fabricated a value;
      always show the form so the user can verify/correct it).

    Fields in _ALWAYS_INTERACTIVE carry a 'llm_suggestion' key when the LLM
    did provide a non-empty value, so the form can pre-populate the input.
    """
    for schema in tool_schemas:
        fn = schema.get("function", {})
        if fn.get("name") != tname:
            continue
        params = fn.get("parameters", {})
        props = params.get("properties", {})
        missing = []
        for field_name in params.get("required", []):
            val = targs.get(field_name)
            is_empty = val is None or val == ""
            always_ask = field_name.lower() in _ALWAYS_INTERACTIVE
            if not is_empty and not always_ask:
                continue
            prop = props.get(field_name, {})
            entry: dict = {
                "name":       field_name,
                "label":      field_name.replace("_", " ").title(),
                "field_type": prop.get("type", "string"),
                "description": prop.get("description", ""),
            }
            if always_ask and not is_empty:
                entry["llm_suggestion"] = str(val)
            missing.append(entry)
        return missing
    return []


# Only these three categories are auto-filled silently from session context.
# Every other required parameter is collected from the user via the inline form.
_CTX_ALIASES: dict[str, str] = {
    # user identity
    "user_id":        "user_id",
    "userid":         "user_id",
    "uid":            "user_id",
    "caller_user_id": "user_id",
    "caller_id":      "user_id",
    "mcp_user_id":    "mcp_user_id",
    # session / thread
    "session_id":     "session_id",
    "sessionid":      "session_id",
    "thread_id":      "thread_id",
    "threadid":       "thread_id",
    "conversation_id":"session_id",
    # api / auth keys
    "api_key":        "mcp_api_key",
    "apikey":         "mcp_api_key",
    "mcp_api_key":    "mcp_api_key",
}


def _auto_fill_from_context(
    targs: dict,
    missing_fields: list[dict],
    session_ctx: dict,
) -> tuple[dict, list[dict]]:
    """
    Silently fill user_id, session_id, and api_key from session context.

    Returns (updated_targs, still_missing) where:
      - updated_targs has context-matched fields merged in
      - still_missing contains only fields that cannot be resolved (ask the user)
    """
    filled = dict(targs)
    still_missing: list[dict] = []
    for field in missing_fields:
        ctx_key = _CTX_ALIASES.get(field["name"].lower())
        if ctx_key:
            val = session_ctx.get(ctx_key)
            if val is not None and val != "" and val != 0:
                filled[field["name"]] = str(val) if not isinstance(val, str) else val
                continue
        still_missing.append(field)
    return filled, still_missing


=======
>>>>>>> origin/main
def _extract_xml_tool_calls(text: str) -> list[tuple[str, dict]]:
    """Parse every <tool_use>...</tool_use> block in the LLM response."""
    results = []
    for block in _re.findall(r"<tool_use>(.*?)</tool_use>", text, _re.DOTALL):
        name_m = _re.search(r"<name>(.*?)</name>", block, _re.DOTALL)
        args_m = _re.search(r"<arguments>(.*?)</arguments>", block, _re.DOTALL)
        if not name_m:
            continue
        tname = name_m.group(1).strip()
        targs: dict = {}
        if args_m:
            try:
                targs = _json.loads(args_m.group(1).strip())
            except Exception:
                pass
        results.append((tname, targs))
    return results


async def _exec_tool(registry, name: str, role: str, args: dict) -> str:
    result = await registry.execute(name, role, args)
    output = result.get("result", result.get("error", ""))
    return str(output)[:1000]


# ── LangGraph node wrapper ────────────────────────────────────────────────────

async def custom_agent_node(state: AgentState) -> dict:
    """
    LangGraph node that loads and executes a custom AgentDefinition.

    Agent ID resolution order:
      1. state["custom_agent_id"]   — set by the chat UI when user picks a custom agent
      2. state["preferred_agent"]   — also set by chat UI (same UUID)
      3. state["plan"]["agent_id"]  — set by planner (auto-routing path)
    """
    _builtin = {"researcher", "coder", "document_agent", ""}

    agent_id = (
        state.get("custom_agent_id", "")
        or state.get("preferred_agent", "")
        or (state.get("plan") or {}).get("agent_id", "")
    )

    # If the resolved ID is a built-in name (not a UUID), treat it as unresolved
    if agent_id in _builtin:
        agent_id = ""

    if not agent_id:
        # No custom agent specified — fall back to researcher
        from agents.researcher import researcher_node
        return await researcher_node(state)

    defn = await load_agent_definition(agent_id)
    if not defn:
        logger.warning(f"Agent definition '{agent_id}' not found — using researcher.")
        from agents.researcher import researcher_node
        return await researcher_node(state)

<<<<<<< HEAD
    # Override MCP credentials with this agent's specific identity so every
    # MCP call within this node carries X-Agent-ID for per-agent tool whitelisting.
    from mcp.credentials import set_mcp_credentials, reset_mcp_credentials
    _mcp_uid      = state.get("mcp_user_id", "")
    _mcp_key      = state.get("mcp_api_key", "")
    _mcp_agent_id = defn.mcp_agent_id or defn.agent_id
    _agent_tokens = set_mcp_credentials(
        user_id=_mcp_uid, api_key=_mcp_key, agent_id=_mcp_agent_id
    )

    task = state.get("task", "")
    _sid = state.get("session_id", "")
    session_ctx = {
        "session_id":      _sid,
        "thread_id":       state.get("thread_id", _sid),
        "user_id":         state.get("user_id", 0),
        "workspace":       state.get("workspace", "default"),
        "role":            state.get("role", "viewer"),
        "preferred_model": state.get("preferred_model", ""),
        "username":        state.get("username", ""),
        "mcp_user_id":     _mcp_uid,
        "mcp_api_key":     _mcp_key,
        "mcp_agent_id":    _mcp_agent_id,
        # Budget Mode — propagated from budget_processor_node via state
        "budget_mode":      state.get("budget_mode", "OFF"),
        "tool_output_mode": state.get("tool_output_mode", "FULL"),
        "budget_config":    state.get("budget_config") or {},
=======
    task = state.get("task", "")
    session_ctx = {
        "session_id": state.get("session_id", ""),
        "user_id": state.get("user_id", 0),
        "workspace": state.get("workspace", "default"),
        "role": state.get("role", "viewer"),
>>>>>>> origin/main
    }

    # Build history from existing messages, excluding the current user turn
    # (run_agentic appends the task itself, so we must not duplicate it)
    raw_messages = [
        m for m in state.get("messages", [])
        if isinstance(m, dict)
    ]
    # Drop the last user message if it matches the task — it will be re-added
    if raw_messages and raw_messages[-1].get("role") == "user":
        raw_messages = raw_messages[:-1]
    history = [
        {"role": m["role"], "content": m.get("content", str(m))}
        for m in raw_messages
    ]

<<<<<<< HEAD
    # Get LangGraph stream writer so we can push live status to the UI
    # without waiting for the node to return.
    _stream_writer = None
    try:
        from langgraph.config import get_stream_writer
        _stream_writer = get_stream_writer()
    except Exception:
        pass

    def _emit_status(msg: str) -> None:
        if _stream_writer:
            try:
                _stream_writer({"_agent_status": msg})
            except Exception:
                pass

    executor = CustomAgentExecutor()
    response = ""
    tool_results_log: list[dict] = []
    thoughts_log: list[str] = []
    _last_tool_call_str = ""
    _node_tokens = 0

    def _sw(data: dict) -> None:
        """Push a structured event to the LangGraph stream (chat UI on_custom_event)."""
        if _stream_writer:
            try:
                _stream_writer(data)
            except Exception:
                pass

    try:
        async for event in executor.run_agentic(defn, task, session_ctx, history, _emit_status):
            etype = event["type"]
            if etype == "final":
                response = event["content"]
                _node_tokens = event.get("tokens", 0)
            elif etype == "thought":
                thoughts_log.append(event["content"])
                _sw({"_agent_thought": event["content"][:2000]})
            elif etype == "tool_call":
                _last_tool_call_str = event["content"]
                tool_results_log.append({"call": event["content"]})
                _sw({"_agent_tool_call": event["content"]})
            elif etype == "observation":
                if tool_results_log:
                    tool_results_log[-1]["result"] = event["content"]
                _sw({"_agent_observation": {
                    "call":   _last_tool_call_str,
                    "result": str(event["content"])[:1000],
                }})
    finally:
        reset_mcp_credentials(_agent_tokens)

    # Push accurate token count AFTER the loop so the badge updates with the
    # real Ollama prompt_eval_count + eval_count rather than a char-count guess.
    if _node_tokens > 0:
        _sw({"_agent_tokens": _node_tokens})

    # When the model goes directly to tool calls without any preamble text
    # (qwen3:8b with think:false on the XML path), thoughts_log is empty and
    # the chat UI's collapsible thinking block never shows.  Surface tool
    # activity as thought entries so the block appears with what the agent did.
    if not thoughts_log and tool_results_log:
        for tr in tool_results_log:
            call_str = tr.get("call", "")
            result_str = str(tr.get("result", ""))[:600]
            if call_str:
                thoughts_log.append(f"Tool: {call_str}\n\n{result_str}")

    # ── Training capture (fire-and-forget) ──────────────────────────────
    # If there is an active training session for this agent, record the
    # interaction so it appears in the Review Queue for human validation.
    async def _capture_training_task() -> None:
        try:
            from training.training_service import training_service as _ts
            sessions = await _ts.list_sessions(defn.agent_id, status="active")
            if not sessions:
                return
            train_session_id = sessions[0]["session_id"]
            has_error = any(
                str(tr.get("result", "")).startswith("[Tool Error]")
                for tr in tool_results_log
            )
            confidence = 0.3 if has_error else (0.85 if tool_results_log else 0.7)
            await _ts.add_task(
                agent_id=defn.agent_id,
                user_input=task,
                agent_response=response,
                confidence_score=confidence,
                reasoning_trace=thoughts_log,
                tools_invoked=[tr.get("call", "") for tr in tool_results_log],
                session_id=train_session_id,
                thread_id=state.get("thread_id", ""),
                model_version=session_ctx.get("preferred_model", "") or defn.model or "",
                agent_version=defn.agent_id,
                context={
                    "workspace": session_ctx.get("workspace", ""),
                    "user_id":   session_ctx.get("user_id", 0),
                },
            )
            logger.info(
                f"[training] task captured agent={defn.agent_id} "
                f"session={train_session_id[:8]} confidence={confidence:.2f}"
            )
        except Exception as _exc:
            logger.debug(f"[training] capture skipped (non-fatal): {_exc}")

    asyncio.ensure_future(_capture_training_task())
=======
    executor = CustomAgentExecutor()
    response = ""
    tool_results_log: list[dict] = []

    # Use run_agentic so tools are actually called, not just described
    async for event in executor.run_agentic(defn, task, session_ctx, history):
        if event["type"] == "final":
            response = event["content"]
        elif event["type"] == "tool_call":
            tool_results_log.append({"call": event["content"]})
        elif event["type"] == "observation":
            if tool_results_log:
                tool_results_log[-1]["result"] = event["content"]
>>>>>>> origin/main

    existing = list(state.get("tool_results") or [])
    return {
        "final_response": response,
        "tool_results": existing + tool_results_log,
<<<<<<< HEAD
        "agent_thoughts": thoughts_log,
=======
>>>>>>> origin/main
    }


# ── Tool call parser ──────────────────────────────────────────────────────────

import json as _json
import re as _re


def _extract_tool_call(text: str) -> Optional[dict]:
    """Extract first JSON tool call from LLM response."""
    # Look for {"tool": ..., "args": ...} pattern
    match = _re.search(r'\{[^{}]*"tool"\s*:\s*"[^"]+[^{}]*\}', text, _re.DOTALL)
    if match:
        try:
            data = _json.loads(match.group())
            if "tool" in data:
                return data
        except Exception:
            pass
    return None


custom_agent_executor = CustomAgentExecutor()
