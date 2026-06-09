"""
Custom agent executor — applies all 6 building blocks at runtime.

This is used by:
  • The LangGraph workflow when an Agent node references an agent_id
  • The Workflow Builder's 'Agent' node type
  • Direct chat sessions that select a custom agent
"""

from __future__ import annotations

from typing import AsyncGenerator, Optional

from loguru import logger

from agents.agent_definition import AgentDefinition, load_agent_definition
from agents.state import AgentState
from memory.short_term import ShortTermMemory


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
        model = defn.model or None

        # ── Block 6: Memory — load relevant context ──────────────────
        memory_ctx = await self._load_memory(defn, task, session_ctx)
        if memory_ctx:
            system_prompt = system_prompt + "\n\n" + memory_ctx

        # ── Block 5: Guardrails — early rejection ────────────────────
        rejection = self._check_guardrails(defn, task)
        if rejection:
            return rejection

        # ── Build messages ────────────────────────────────────────────
        messages: list[dict] = list(history or [])
        messages.append({"role": "user", "content": task})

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
        model = defn.model or None
        role = session_ctx.get("role", "viewer")
        workspace = session_ctx.get("workspace", "default")

        # Block 6: Memory
        memory_ctx = await self._load_memory(defn, task, session_ctx)
        if memory_ctx:
            system_prompt += "\n\n" + memory_ctx

        # Block 5: Guardrails
        rejection = self._check_guardrails(defn, task)
        if rejection:
            yield {"type": "final", "content": rejection}
            return

        # ── Build unified tool map ────────────────────────────────────────
        # tool_schemas  : list of Ollama function schemas
        # tool_exec_map : tool_name → async callable(args: dict) → str
        # tool_desc_lines: human-readable lines for system prompt
        tool_schemas: list[dict] = []
        tool_exec_map: dict[str, any] = {}
        tool_desc_lines: list[str] = []

        # 1. Platform tools
        for tname in defn.tools_config.platform_tools:
            tdef = tool_registry.get(tname)
            if not tdef or not tool_registry.can_use(role, tname):
                continue
            tool_schemas.append(tdef.to_ollama_schema())
            params = _param_names(tdef)
            tool_desc_lines.append(f"  • {tname}({', '.join(params)}): {tdef.description}")

            def _make_platform_exec(name, r):
                async def _exec(args):
                    if name.startswith("fs_") and "workspace" not in args:
                        args["workspace"] = workspace
                    return await _exec_tool(tool_registry, name, r, args)
                return _exec

            tool_exec_map[tname] = _make_platform_exec(tname, role)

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
            f"resolved_tools({len(tool_exec_map)})={list(tool_exec_map.keys())[:10]}{'…' if len(tool_exec_map)>10 else ''} "
            f"task='{task[:80]}'"
        )

        if not tool_exec_map:
            logger.warning(
                "[run_agentic] No tools resolved — agent will respond from knowledge only. "
                "Check: (1) MCP server is connected in MCP Manager, "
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

        # ── Inject XML-tag instructions (fallback for any model) ──────────
        if tool_exec_map:
            system_prompt += f"""

You have access to the following tools:
{chr(10).join(tool_desc_lines)}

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
                    yield {"type": "tool_call", "content": f"{tname}({targs})"}
                    executor = tool_exec_map.get(tname)
                    obs = await executor(targs) if executor else f"[Error: unknown tool '{tname}']"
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
                    yield {"type": "tool_call", "content": f"{tname}({targs})"}
                    executor = tool_exec_map.get(tname)
                    obs = await executor(targs) if executor else f"[Error: unknown tool '{tname}']"
                    yield {"type": "observation", "content": obs}
                    messages.append({
                        "role": "user",
                        "content": f"<tool_result>\n{obs}\n</tool_result>",
                    })
                continue

            # ── Final answer — no tool calls ──────────────────────────────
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
                    ),
                }]
                summary = await ollama_client.chat(
                    summary_msgs, model=model, system=system_prompt,
                    temperature=defn.temperature,
                )
                visible = _strip_think(summary) or summary or "Task completed."

            final_text = visible or content or "Done."
            yield {"type": "final", "content": final_text}
            await self._save_memory(defn, task, final_text, session_ctx)
            return

        visible_last = _strip_think(last_content)
        yield {"type": "final", "content": visible_last or last_content or "Max iterations reached."}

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
        parts: list[str] = []

        if mc.long_term and mc.long_term_keys:
            from memory.long_term import long_term_memory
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
        user_id = ctx.get("user_id", 0)

        if mc.semantic:
            from memory.semantic_memory import semantic_memory
            await semantic_memory.store(
                user_id,
                f"Task: {task[:200]}\nResponse: {response[:400]}",
                metadata={"agent": defn.name},
            )

        if mc.long_term and "remember" in task.lower():
            from memory.long_term import long_term_memory
            key = f"agent_{defn.name}_last_task"
            await long_term_memory.save_memory(user_id, key, task[:500])


# ── Module-level helpers ──────────────────────────────────────────────────────

import inspect as _inspect
import json as _json
import re as _re


def _strip_think(text: str) -> str:
    """Remove <think>...</think> blocks (qwen3, deepseek-r1 thinking mode)."""
    if not text or "<think>" not in text:
        return text
    cleaned = _re.sub(r"<think>.*?</think>", "", text, flags=_re.DOTALL)
    return cleaned.strip()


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

    task = state.get("task", "")
    session_ctx = {
        "session_id": state.get("session_id", ""),
        "user_id": state.get("user_id", 0),
        "workspace": state.get("workspace", "default"),
        "role": state.get("role", "viewer"),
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

    existing = list(state.get("tool_results") or [])
    return {
        "final_response": response,
        "tool_results": existing + tool_results_log,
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
