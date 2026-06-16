"""
ANSA Agent — LangGraph node for dynamic ANSA API tool calling.

The agent exposes exactly two tools to the LLM:
  1. ansa_discover(query)           — RAG semantic search → API name + signature
  2. ansa_dynamic_call(method, args) — convert dotted name → MCP tool, execute

This keeps the context window small (no 100+ raw MCP tools) while giving the
LLM the ability to discover and call ANY indexed ANSA method dynamically.

ReAct loop (up to MAX_ITERATIONS):
  Discover → Plan → Call → Interpret → (repeat if multi-step) → Final answer
"""
from __future__ import annotations

import json
import re

from loguru import logger

from agents.state import AgentState

_MAX_ITERATIONS = 10

_SYSTEM_PROMPT = """\
You are a CAE automation engineer. Execute ANSA Python API tasks step by step.

STEP 1 — DISCOVER the right API:
<tool_use>
<name>ansa_discover</name>
<arguments>{"query": "KEYWORDS describing what you need"}</arguments>
</tool_use>

STEP 2 — CALL the API using the full_name from the discover result:
<tool_use>
<name>ansa_dynamic_call</name>
<arguments>{"method": "ansa.module.FunctionName", "arguments": {"param1": "value1"}}</arguments>
</tool_use>

STEP 3 — Report the result in plain text.

STRICT RULES — follow exactly:
- ansa_discover: only ONE key allowed — "query" (string, required, never empty)
- ansa_dynamic_call: only TWO keys allowed — "method" (string) and "arguments" (dict)
- Do NOT add any other keys (no mcp_server_name, no collection_name, no folder_path, etc.)
- "method" must be the EXACT full_name from discover (e.g. "ansa.base.CollectEntities")
- "arguments" must use the EXACT parameter names from the signature returned by ansa_discover
- Always discover BEFORE calling. Never guess a method name or parameter name.
- ANSA results look like: {"status": "ok", "result": [...], "result_type": "list"}
- Entities have the form: {"__ansa_entity__": true, "id": <int>, "type": "<str>"}

SUCCESS/FAILURE RULES — critical:
- If ansa_dynamic_call returns a message starting with "SUCCESS:", the call WORKED.
  "(void — operation completed successfully)" means the function has no return value — this is NORMAL for import/load operations. The task IS done.
- Do NOT call the same method again after a SUCCESS response.
- Only retry if the result contains "[ANSA dynamic call error:" or "[Error".

Write your FINAL ANSWER as plain text with no XML tags.
"""


async def ansa_agent_node(state: AgentState) -> dict:
    """LangGraph node: ANSA dynamic tool calling agent."""
    from models.ollama_client import ollama_client
    from tools.registry import tool_registry

    from models.model_router import model_router

    task    = state.get("task", "")
    role    = state.get("role", "viewer")
    model   = state.get("preferred_model") or model_router.route(task, hint="ansa")
    mem_ctx = state.get("memory_context") or {}

    logger.info(f"[ansa_agent] task='{task[:80]}' model='{model}'")

    # ── Build tool set: exactly ansa_discover + ansa_dynamic_call ────────────
    tool_schemas: list[dict] = []
    tool_exec_map: dict      = {}

    for tname in ("ansa_discover", "ansa_dynamic_call"):
        tdef = tool_registry.get(tname)
        if not tdef:
            logger.warning(f"[ansa_agent] tool not registered: {tname}")
            continue
        if not tool_registry.can_use(role, tname):
            logger.warning(f"[ansa_agent] role '{role}' cannot use {tname}")
            continue
        tool_schemas.append(tdef.to_ollama_schema())

        def _make_exec(name: str, r: str):
            async def _exec(args: dict) -> str:
                result = await tool_registry.execute(name, r, args)
                out = result.get("result", result.get("error", ""))
                return str(out)[:3000]
            return _exec

        tool_exec_map[tname] = _make_exec(tname, role)

    # ── System prompt: base + memory context + tool descriptions ────────────
    from memory.user_profile import user_profile_memory
    from memory.domain_knowledge import domain_knowledge_store

    system_parts = [_SYSTEM_PROMPT]

    # L6: personalise for this user
    profile_text = user_profile_memory.format_for_prompt(mem_ctx.get("user_profile") or {})
    if profile_text:
        system_parts.append(profile_text)

    # L8: inject accumulated ANSA domain knowledge
    dk_items = mem_ctx.get("domain_knowledge") or []
    dk_text  = domain_knowledge_store.format_for_prompt(dk_items)
    if dk_text:
        system_parts.append(dk_text)

    system_prompt = "\n\n".join(system_parts)
<<<<<<< HEAD
    from agents.agent_definition import apply_training_overlay
    _agent_id = state.get("preferred_agent", "") or "ansa_agent"
    system_prompt = await apply_training_overlay(_agent_id, system_prompt)
=======
>>>>>>> origin/main

    if tool_exec_map:
        desc_lines: list[str] = []
        for tname in tool_exec_map:
            tdef = tool_registry.get(tname)
            if tdef:
                desc_lines.append(f"  • {tname}: {tdef.description}")
        system_prompt += "\n\nAvailable tools:\n" + "\n".join(desc_lines)
        system_prompt += """

REMINDER — valid tool call formats (no other keys allowed):

ansa_discover   → {"query": "<search keywords>"}
ansa_dynamic_call → {"method": "<full dotted name>", "arguments": {<ANSA params>}}

After each <tool_use> you receive <tool_result>. Continue until task is complete,
then write a plain-text final answer with NO XML tags.
"""
    else:
        logger.warning("[ansa_agent] no tools resolved — answering from knowledge only")

    # ── Build conversation history ────────────────────────────────────────────
    history = [
        {"role": m["role"], "content": m.get("content", "")}
        for m in state.get("messages", [])
        if isinstance(m, dict) and m.get("role") in ("user", "assistant")
        # exclude the current user turn (added below)
        if not (m.get("role") == "user" and m.get("content", "") == task)
    ]

    messages = list(history)
    messages.append({"role": "user", "content": task})

    response  = ""
    tool_log: list[dict] = []
    last_content = ""

    # ── ReAct loop ────────────────────────────────────────────────────────────
    for iteration in range(_MAX_ITERATIONS):
        if tool_schemas:
            api_result   = await ollama_client.chat_with_tools(
                messages, tools=tool_schemas, model=model,
                system=system_prompt, temperature=0.1,
            )
            content      = api_result["content"]
            native_calls = api_result["tool_calls"]
        else:
            content      = await ollama_client.chat(
                messages, model=model, system=system_prompt, temperature=0.1
            )
            native_calls = []

        last_content = content
        logger.debug(
            f"[ansa_agent] iter={iteration} native={len(native_calls)} "
            f"content={len(content)}ch"
        )

        # ── Tier A: native Ollama tool_calls (llama3.1+, qwen3+) ───────────
        if native_calls:
            # Single assistant turn: strip <think> blocks (qwen3 thinking mode)
            # before storing in history to avoid confusing the next iteration.
            messages.append({
                "role": "assistant",
                "content": _strip_think(content),
                "tool_calls": native_calls,
            })
            for tc in native_calls:
                fn    = tc.get("function", {})
                tname = fn.get("name", "")
                targs = fn.get("arguments", {})
                logger.info(f"[ansa_agent] tool call: {tname}({targs})")
                tool_log.append({"call": f"{tname}({json.dumps(targs)})"})
                executor = tool_exec_map.get(tname)
                obs      = (
                    await executor(targs)
                    if executor
                    else f"[Error: tool '{tname}' not available]"
                )
                tool_log[-1]["result"] = obs
                messages.append({"role": "tool", "content": obs})
            continue

        # ── Tier B: XML <tool_use> fallback ──────────────────────────────────
        xml_calls = _extract_xml_tool_calls(content)
        if xml_calls:
            messages.append({"role": "assistant", "content": content})
            for tname, targs in xml_calls:
                logger.info(f"[ansa_agent] xml tool call: {tname}({targs})")
                tool_log.append({"call": f"{tname}({json.dumps(targs)})"})
                executor = tool_exec_map.get(tname)
                obs      = (
                    await executor(targs)
                    if executor
                    else f"[Error: tool '{tname}' not available]"
                )
                tool_log[-1]["result"] = obs
                messages.append({
                    "role": "user",
                    "content": f"<tool_result>\n{obs}\n</tool_result>",
                })
            continue

        # ── Final answer — no tool calls in this response ─────────────────────
        visible = _strip_think(content)
        if not visible and iteration > 0:
            # Model gave empty content after tool use — ask for a summary
            summary_msgs = list(messages) + [{
                "role": "user",
                "content": (
                    "Please provide a plain-text summary of the ANSA operations "
                    "performed and the results obtained."
                ),
            }]
            summary = await ollama_client.chat(
                summary_msgs, model=model, system=system_prompt, temperature=0.1
            )
            visible = _strip_think(summary) or summary or "ANSA task completed."

        response = visible or content or "Done."
        break
    else:
        # Ran out of iterations
        response = _strip_think(last_content) or last_content or "Max iterations reached."

    # ── L8: persist successful ANSA call patterns as domain knowledge ────────
    if tool_log and response and "Max iterations" not in response:
        try:
            user_id = state.get("user_id", 0)
            for entry in tool_log:
                call_str   = entry.get("call", "")
                result_str = str(entry.get("result", ""))
                if not call_str or "[Error" in result_str:
                    continue
                # Only store ansa_dynamic_call patterns (concrete API calls)
                if not call_str.startswith("ansa_dynamic_call"):
                    continue
                tool_name = call_str.split("(")[0].strip()
                await domain_knowledge_store.learn(
                    agent_id="ansa_agent",
                    domain="ansa",
                    category="api_pattern",
                    title=f"{tool_name} — {task[:80]}",
                    content=(
                        f"Task: {task[:300]}\n"
                        f"Call: {call_str[:400]}\n"
                        f"Result: {result_str[:300]}"
                    ),
                    confidence=1.0,
                )
        except Exception as exc:
            logger.warning(f"[ansa_agent] domain knowledge write failed: {exc}")

    existing = list(state.get("tool_results") or [])
    return {
        "final_response": response,
        "tool_results":   existing + tool_log,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _strip_think(text: str) -> str:
    """Remove <think>...</think> blocks (qwen3, deepseek-r1)."""
    if not text or "<think>" not in text:
        return text
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _extract_xml_tool_calls(text: str) -> list[tuple[str, dict]]:
    """Parse every <tool_use>...</tool_use> block from the LLM response."""
    results: list[tuple[str, dict]] = []
    for block in re.findall(r"<tool_use>(.*?)</tool_use>", text, re.DOTALL):
        name_m = re.search(r"<name>(.*?)</name>", block, re.DOTALL)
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
