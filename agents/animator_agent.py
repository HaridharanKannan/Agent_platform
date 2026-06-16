"""
Animator Agent — LangGraph node for CAE post-processing and animation.

Handles FEA result visualization, animation creation, data extraction,
and report-quality image/plot generation.

Tool resolution order:
  1. Platform tools named animator_*
  2. Any connected MCP server whose name contains "animator", "meta",
     "prepost", "lspp", or "post"
  3. If no tools: provides detailed scripting guidance
"""
from __future__ import annotations

import json
import re

from loguru import logger

from agents.state import AgentState

_MAX_ITERATIONS = 8

_SYSTEM_PROMPT = """\
You are a senior CAE post-processing and animation engineer.
You specialize in FEA result visualization, animation creation, and data extraction.

Capabilities:
  - Load simulation results (LS-DYNA d3plot, Nastran OP2, Abaqus ODB, OpenFOAM)
  - Create and export animations (stress, strain, displacement, velocity, pressure)
  - Extract time-history data, section forces, contact forces, energy curves
  - Generate report-quality images, plots, and HTML reports

STEP 1 — DISCOVER the right method:
<tool_use>
<name>animator_discover</name>
<arguments>{"query": "KEYWORDS describing what you need"}</arguments>
</tool_use>

STEP 2 — EXECUTE the operation:
<tool_use>
<name>animator_execute</name>
<arguments>{"method": "method_name", "arguments": {"param1": "value1"}}</arguments>
</tool_use>

STEP 3 — Report the result in plain text.

If no animator tools are available, provide detailed Python scripting code
(using META Post / LS-PrePost / PyDPF-Post conventions) the engineer can run.
"""


async def animator_agent_node(state: AgentState) -> dict:
    """LangGraph node: CAE animation and post-processing agent."""
    from models.ollama_client import ollama_client
    from tools.registry import tool_registry
    from mcp.registry import mcp_registry
    from models.model_router import model_router

    task  = state.get("task", "")
    role  = state.get("role", "viewer")
    model = state.get("preferred_model") or model_router.route(task, hint="animator")

    logger.info(f"[animator_agent] task='{task[:80]}' model='{model}'")

    tool_schemas:  list[dict] = []
    tool_exec_map: dict       = {}

    # ── 1. Platform tools ────────────────────────────────────────────────────
    for tname in ("animator_discover", "animator_execute", "animator_export"):
        tdef = tool_registry.get(tname)
        if not tdef or not tool_registry.can_use(role, tname):
            continue
        tool_schemas.append(tdef.to_ollama_schema())

        def _make_exec(name: str, r: str):
            async def _exec(args: dict) -> str:
                res = await tool_registry.execute(name, r, args)
                return str(res.get("result", res.get("error", "")))[:3000]
            return _exec

        tool_exec_map[tname] = _make_exec(tname, role)

    # ── 2. Animator-flavoured MCP servers ────────────────────────────────────
    _ANIM_KEYWORDS = ("animator", "meta", "prepost", "lspp", "post", "dpf")
    try:
        servers = await mcp_registry.list_servers()
        for srv in servers:
            if not srv.get("is_connected"):
                continue
            srv_name = srv.get("name", "").lower()
            if not any(kw in srv_name for kw in _ANIM_KEYWORDS):
                continue
            cached = await mcp_registry.get_cached_tools(srv.get("server_id", ""))
            for td in (cached or []):
                mcp_name   = td["name"]
                mcp_desc   = td.get("description", "")
                mcp_params = td.get("input_schema") or {
                    "type": "object", "properties": {}, "required": []
                }
                tool_schemas.append({
                    "type": "function",
                    "function": {
                        "name":        mcp_name,
                        "description": f"[{srv['name']}] {mcp_desc}",
                        "parameters":  mcp_params,
                    },
                })

                def _make_mcp(sid, tn, uid):
                    async def _exec(args):
                        res = await mcp_registry.call_tool(
                            sid, tn, args, caller_user_id=uid
                        )
                        return str(res)[:3000]
                    return _exec

                tool_exec_map[mcp_name] = _make_mcp(
                    srv["server_id"], mcp_name, state.get("user_id", 0)
                )
    except Exception as exc:
        logger.warning(f"[animator_agent] MCP scan error: {exc}")

    # ── Build system prompt ───────────────────────────────────────────────────
    system_prompt = _SYSTEM_PROMPT
    from agents.agent_definition import apply_training_overlay
    _agent_id = state.get("preferred_agent", "") or "animator_agent"
    system_prompt = await apply_training_overlay(_agent_id, system_prompt)
    if tool_exec_map:
        desc_lines = []
        for tname in tool_exec_map:
            tdef = tool_registry.get(tname)
            desc = tdef.description if tdef else tname
            desc_lines.append(f"  • {tname}: {desc}")
        system_prompt += "\n\nAvailable tools:\n" + "\n".join(desc_lines)
    else:
        system_prompt += (
            "\n\nNote: No animator MCP server is currently connected. "
            "Provide complete, runnable Python code the engineer can execute locally."
        )

    # ── Build message history ─────────────────────────────────────────────────
    history = [
        {"role": m["role"], "content": m.get("content", "")}
        for m in state.get("messages", [])
        if isinstance(m, dict) and m.get("role") in ("user", "assistant")
        if not (m.get("role") == "user" and m.get("content", "") == task)
    ]
    messages = list(history)
    messages.append({"role": "user", "content": task})

    response = ""
    tool_log: list[dict] = []
    last_content = ""

    # ── ReAct loop ────────────────────────────────────────────────────────────
    for iteration in range(_MAX_ITERATIONS):
        if tool_schemas:
            api = await ollama_client.chat_with_tools(
                messages, tools=tool_schemas, model=model,
                system=system_prompt, temperature=0.1,
            )
            content      = api["content"]
            native_calls = api["tool_calls"]
        else:
            content      = await ollama_client.chat(
                messages, model=model, system=system_prompt, temperature=0.2,
            )
            native_calls = []

        last_content = content

        # Tier A — native tool_calls
        if native_calls:
            messages.append({
                "role": "assistant",
                "content": _strip_think(content),
                "tool_calls": native_calls,
            })
            for tc in native_calls:
                fn    = tc.get("function", {})
                tname = fn.get("name", "")
                targs = fn.get("arguments", {})
                logger.info(f"[animator_agent] tool: {tname}({targs})")
                tool_log.append({"call": f"{tname}({json.dumps(targs)})"})
                executor = tool_exec_map.get(tname)
                obs = (
                    await executor(targs) if executor
                    else f"[Error: tool '{tname}' not available]"
                )
                tool_log[-1]["result"] = obs
                messages.append({"role": "tool", "content": obs})
            continue

        # Tier B — XML <tool_use> fallback
        xml_calls = _extract_xml_tool_calls(content)
        if xml_calls:
            messages.append({"role": "assistant", "content": content})
            for tname, targs in xml_calls:
                logger.info(f"[animator_agent] xml: {tname}({targs})")
                tool_log.append({"call": f"{tname}({json.dumps(targs)})"})
                executor = tool_exec_map.get(tname)
                obs = (
                    await executor(targs) if executor
                    else f"[Error: tool '{tname}' not available]"
                )
                tool_log[-1]["result"] = obs
                messages.append({
                    "role": "user",
                    "content": f"<tool_result>\n{obs}\n</tool_result>",
                })
            continue

        # Final answer
        visible  = _strip_think(content)
        response = visible or content or "Done."
        break
    else:
        response = _strip_think(last_content) or last_content or "Max iterations reached."

    existing = list(state.get("tool_results") or [])
    return {
        "final_response": response,
        "tool_results":   existing + tool_log,
    }


# ── Helpers ────────────────────────────────────────────────────────────────────

def _strip_think(text: str) -> str:
    if not text or "<think>" not in text:
        return text
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _extract_xml_tool_calls(text: str) -> list[tuple[str, dict]]:
    results: list[tuple[str, dict]] = []
    for block in re.findall(r"<tool_use>(.*?)</tool_use>", text, re.DOTALL):
        name_m = re.search(r"<name>(.*?)</name>",         block, re.DOTALL)
        args_m = re.search(r"<arguments>(.*?)</arguments>", block, re.DOTALL)
        if not name_m:
            continue
        tname = name_m.group(1).strip()
        targs: dict = {}
        if args_m:
            try:
                targs = json.loads(args_m.group(1).strip())
            except Exception:
                pass
        results.append((tname, targs))
    return results
