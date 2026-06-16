"""
Enterprise Workflow Executor.
Converts a visual workflow graph into async execution with full event streaming,
debug support, per-node timing, and metrics collection.
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import Any, AsyncGenerator

from loguru import logger

from workflows.models import Workflow, WorkflowNode, WorkflowEdge


# ─── Execution state factory ──────────────────────────────────────────────────

def _make_state(task: str, session_ctx: dict, variables: dict | None = None) -> dict:
    return {
        "task": task,
        "current_output": "",
        "messages": [{"role": "user", "content": task}],
        "session_id": session_ctx.get("session_id", ""),
        "user_id": session_ctx.get("user_id", 0),
        "workspace": session_ctx.get("workspace", "default"),
        "role": session_ctx.get("role", "viewer"),
        "tool_results": [],
        "errors": [],
        "approved": True,
        "loop_count": 0,
        "variables": variables or {},
        "condition_result": False,
        "iteration_index": 0,
        "parallel_results": [],
    }


# ─── Template substitution helper ────────────────────────────────────────────

def _sub(value: Any, state: dict) -> Any:
    if not isinstance(value, str):
        return value
    result = value
    result = result.replace("{{task}}", str(state.get("task", "")))
    result = result.replace("{{current_output}}", str(state.get("current_output", "")))
    result = result.replace("{{session_id}}", str(state.get("session_id", "")))
    for k, v in state.get("variables", {}).items():
        result = result.replace(f"{{{{var.{k}}}}}", str(v))
    return result


def _sub_dict(d: dict, state: dict) -> dict:
    return {k: _sub(v, state) for k, v in d.items()}


# ─── Node executors ───────────────────────────────────────────────────────────

async def _exec_llm(node: WorkflowNode, state: dict) -> dict:
    from models.ollama_client import ollama_client
    cfg = node.config
    model = cfg.get("model") or None
    system = _sub(cfg.get("system_prompt", ""), state)
    temp = float(cfg.get("temperature", 0.7))
    msgs = list(state.get("messages", []))
    response = await ollama_client.chat(msgs, model=model, system=system, temperature=temp)
    state["current_output"] = response
    state["messages"] = msgs + [{"role": "assistant", "content": response}]
    return state


async def _exec_agent(node: WorkflowNode, state: dict) -> dict:
    from models.ollama_client import ollama_client
    from database.init_db import get_connection
    cfg = node.config
    agent_id = cfg.get("agent_id", "")
    system_prompt = _sub(cfg.get("system_prompt", ""), state)
    model = cfg.get("model", "") or None

    if agent_id:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT system_prompt, model FROM agent_definitions WHERE agent_id=?",
                (agent_id,),
            )
            row = await cur.fetchone()
        if row:
            system_prompt = row["system_prompt"] or system_prompt
            model = model or row["model"] or None

    role_hint = {
        "planner_agent":   "You are an expert task planner. Break down goals into clear steps.",
        "research_agent":  "You are a research specialist. Find and synthesize information thoroughly.",
        "developer_agent": "You are a senior software engineer. Write clean, working code.",
        "reviewer_agent":  "You are a critical reviewer. Evaluate quality and provide approval or rejection with reasoning.",
        "architect_agent": "You are a solution architect. Design scalable, maintainable system architectures.",
    }.get(node.type, "")

    if role_hint and not system_prompt:
        system_prompt = role_hint

    msgs = list(state.get("messages", []))
    response = await ollama_client.chat(msgs, model=model, system=system_prompt)

    # Reviewer agent sets approval state
    if node.type == "reviewer_agent":
        lower = response.lower()
        state["approved"] = "approved" in lower or "accept" in lower or "approve" in lower

    state["current_output"] = response
    state["messages"] = msgs + [{"role": "assistant", "content": response}]
    return state


async def _exec_mcp_tool(node: WorkflowNode, state: dict) -> dict:
    from mcp.registry import mcp_registry
    cfg = node.config
    server_id = cfg.get("server_id", "")
    tool_name = cfg.get("tool_name", "")
    args = _sub_dict(cfg.get("args_template", {}), state)
    # Pass caller identity so the MCP server receives per-user credentials
    from auth.context import current_user_id
    caller_uid = state.get("user_id") or current_user_id.get()
    result = await mcp_registry.call_tool(
        server_id, tool_name, args, caller_user_id=caller_uid
    )
    state["current_output"] = str(result)
    state["tool_results"].append({"mcp_tool": tool_name, "result": str(result)})
    return state


async def _exec_api_tool(node: WorkflowNode, state: dict) -> dict:
    import aiohttp
    cfg = node.config
    url = _sub(cfg.get("url", ""), state)
    method = cfg.get("method", "GET").upper()
    headers = _sub_dict(cfg.get("headers", {}), state)
    body = _sub(cfg.get("body", ""), state)
    timeout_s = int(cfg.get("timeout", 30))

    try:
        async with aiohttp.ClientSession() as sess:
            req_kwargs: dict = {"headers": headers, "timeout": aiohttp.ClientTimeout(total=timeout_s)}
            if method in ("POST", "PUT", "PATCH") and body:
                req_kwargs["data"] = body
            async with getattr(sess, method.lower())(url, **req_kwargs) as resp:
                text = await resp.text()
                state["current_output"] = text
                state["tool_results"].append({"api_url": url, "status": resp.status, "result": text[:500]})
    except Exception as e:
        state["errors"].append(f"API tool error: {e}")
        state["current_output"] = f"Error: {e}"
    return state


async def _exec_python_tool(node: WorkflowNode, state: dict) -> dict:
    code = _sub(node.config.get("code", ""), state)
    if not code.strip():
        return state
    try:
        local_ns: dict[str, Any] = {"state": dict(state)}
        exec(compile(code, "<python_tool>", "exec"), {"__builtins__": {"print": print, "len": len, "str": str, "int": int, "float": float, "list": list, "dict": dict, "range": range, "enumerate": enumerate, "zip": zip, "sorted": sorted, "json": json}}, local_ns)
        result = local_ns.get("result", state.get("current_output", ""))
        state["current_output"] = str(result)
    except Exception as e:
        logger.error(f"Python tool error: {e}")
        state["errors"].append(f"Python tool error: {e}")
    return state


async def _exec_shell_tool(node: WorkflowNode, state: dict) -> dict:
    from tools.registry import tool_registry
    cmd = _sub(node.config.get("command", ""), state)
    role = state.get("role", "viewer")
    result = await tool_registry.execute("shell_run", role, {"command": cmd})
    output = result.get("result", result.get("error", ""))
    state["tool_results"].append({"shell_cmd": cmd, "result": str(output)[:200]})
    state["current_output"] = str(output)
    return state


async def _exec_database_tool(node: WorkflowNode, state: dict) -> dict:
    from tools.registry import tool_registry
    cfg = node.config
    query = _sub(cfg.get("query", ""), state)
    role = state.get("role", "viewer")
    result = await tool_registry.execute("db_query", role, {"query": query})
    output = result.get("result", result.get("error", ""))
    state["current_output"] = str(output)
    state["tool_results"].append({"db_query": query[:100], "result": str(output)[:200]})
    return state


async def _exec_file_tool(node: WorkflowNode, state: dict) -> dict:
    from tools.registry import tool_registry
    cfg = node.config
    operation = cfg.get("operation", "read")
    path = _sub(cfg.get("path", ""), state)
    content = _sub(cfg.get("content", ""), state)
    role = state.get("role", "viewer")
    tool_name = f"fs_{operation}"
    args = {"path": path}
    if content:
        args["content"] = content
    result = await tool_registry.execute(tool_name, role, args)
    output = result.get("result", result.get("error", ""))
    state["current_output"] = str(output)
    return state


async def _exec_search_tool(node: WorkflowNode, state: dict) -> dict:
    from rag.retrieval import retriever
    cfg = node.config
    query = _sub(cfg.get("query", ""), state) or state.get("current_output", "") or state.get("task", "")
    top_k = int(cfg.get("top_k", 5))
    workspace = cfg.get("workspace") or state.get("workspace", "default")
    docs = await retriever.search_unified(query=query, top_k=top_k, workspace=workspace)
    if docs:
        ctx = "\n\n---\n\n".join(f"[{d['source']}]\n{d['content']}" for d in docs)
        state["current_output"] = ctx
        state["messages"].append({"role": "tool", "content": f"Search results:\n{ctx}"})
    else:
        state["current_output"] = "No results found."
    return state


async def _exec_memory_retrieve(node: WorkflowNode, state: dict) -> dict:
    from memory.long_term import long_term_memory
    key = _sub(node.config.get("key", "workflow_memory"), state)
    user_id = state.get("user_id", 0)
    value = await long_term_memory.load_memory(user_id, key)
    state["current_output"] = str(value) if value else f"(no memory for '{key}')"
    return state


async def _exec_memory_store(node: WorkflowNode, state: dict) -> dict:
    from memory.long_term import long_term_memory
    key = _sub(node.config.get("key", "workflow_memory"), state)
    user_id = state.get("user_id", 0)
    value = _sub(node.config.get("value", "{{current_output}}"), state)
    await long_term_memory.save_memory(user_id, key, value)
    state["current_output"] = f"Stored to memory: {key}"
    return state


async def _exec_memory_semantic(node: WorkflowNode, state: dict) -> dict:
    from memory.semantic_memory import semantic_memory
    query = _sub(node.config.get("query", "{{current_output}}"), state)
    top_k = int(node.config.get("top_k", 5))
    user_id = state.get("user_id", 0)
    try:
        results = await semantic_memory.search(query=query, user_id=user_id, top_k=top_k)
        formatted = "\n".join(r.get("content", "") for r in results[:top_k])
        state["current_output"] = formatted or "No semantic memories found."
    except Exception as e:
        state["current_output"] = f"Semantic search error: {e}"
    return state


async def _exec_rag_retrieval(node: WorkflowNode, state: dict) -> dict:
    from rag.retrieval import retriever
    cfg = node.config
    top_k = int(cfg.get("top_k", 5))
    workspace = cfg.get("workspace") or state.get("workspace", "default")
    query = _sub(cfg.get("query", "{{current_output}}"), state) or state.get("task", "")
    docs = await retriever.search_unified(query=query, top_k=top_k, workspace=workspace)
    if docs:
        ctx = "\n\n---\n\n".join(f"[{d['source']}]\n{d['content']}" for d in docs)
        state["current_output"] = ctx
        state["messages"].append({"role": "tool", "content": f"Retrieved:\n{ctx}"})
    else:
        state["current_output"] = "No relevant documents found."
    return state


async def _exec_rag_context_builder(node: WorkflowNode, state: dict) -> dict:
    max_len = int(node.config.get("max_length", 2000))
    prefix = node.config.get("prefix", "Context:\n")
    suffix = node.config.get("suffix", "")
    content = state.get("current_output", "")
    trimmed = content[:max_len]
    state["current_output"] = prefix + trimmed + suffix
    return state


async def _exec_rag_citation(node: WorkflowNode, state: dict) -> dict:
    content = state.get("current_output", "")
    msgs = list(state.get("messages", []))
    from models.ollama_client import ollama_client
    prompt = f"Add proper citations to the following response using the context provided in the conversation:\n\n{content}"
    msgs_with_cite = msgs + [{"role": "user", "content": prompt}]
    cited = await ollama_client.chat(msgs_with_cite)
    state["current_output"] = cited
    return state


async def _exec_approval(node: WorkflowNode, state: dict) -> dict:
    msg = _sub(node.config.get("message", "Please approve this step."), state)
    state["approval_message"] = msg
    state["requires_approval"] = True
    # In streaming mode the orchestrator can intercept and pause; here auto-approve
    return state


async def _exec_review(node: WorkflowNode, state: dict) -> dict:
    instructions = _sub(node.config.get("instructions", "Please review the output."), state)
    state["review_instructions"] = instructions
    state["requires_review"] = True
    return state


async def _exec_feedback(node: WorkflowNode, state: dict) -> dict:
    prompt_text = _sub(node.config.get("prompt", "Please provide feedback:"), state)
    state["feedback_prompt"] = prompt_text
    state["requires_feedback"] = True
    return state


async def _exec_condition(node: WorkflowNode, state: dict) -> dict:
    expr = _sub(node.config.get("expression", "True"), state)
    try:
        result = bool(eval(expr, {"__builtins__": {}}, dict(state)))
    except Exception as e:
        logger.warning(f"Condition eval error: {e}")
        result = False
    state["condition_result"] = result
    state["current_output"] = "true" if result else "false"
    return state


async def _exec_switch(node: WorkflowNode, state: dict) -> dict:
    expr = _sub(node.config.get("expression", ""), state)
    try:
        result = eval(expr, {"__builtins__": {}}, dict(state))
    except Exception:
        result = ""
    state["switch_value"] = str(result)
    state["current_output"] = str(result)
    return state


async def _exec_router(node: WorkflowNode, state: dict) -> dict:
    """Dynamic routing — evaluates route expressions and sets route_key."""
    routes = node.config.get("routes", {})
    for route_name, condition in routes.items():
        try:
            if eval(_sub(condition, state), {"__builtins__": {}}, dict(state)):
                state["route_key"] = route_name
                state["current_output"] = route_name
                return state
        except Exception:
            pass
    state["route_key"] = "default"
    state["current_output"] = "default"
    return state


async def _exec_loop(node: WorkflowNode, state: dict) -> dict:
    max_iterations = int(node.config.get("max_iterations", 10))
    state["loop_count"] = state.get("loop_count", 0) + 1
    continue_expr = _sub(node.config.get("continue_condition", "state['loop_count'] < 3"), state)
    try:
        should_continue = bool(eval(continue_expr, {"__builtins__": {}}, {"state": state}))
    except Exception:
        should_continue = False
    if state["loop_count"] >= max_iterations:
        should_continue = False
    state["loop_continue"] = should_continue
    state["current_output"] = "continue" if should_continue else "done"
    return state


async def _exec_iterator(node: WorkflowNode, state: dict) -> dict:
    items_key = node.config.get("items_key", "items")
    items = state.get(items_key, [])
    idx = state.get("iteration_index", 0)
    if idx < len(items):
        state["current_item"] = items[idx]
        state["current_output"] = str(items[idx])
        state["iteration_index"] = idx + 1
        state["iteration_done"] = False
    else:
        state["iteration_done"] = True
        state["current_output"] = "done"
    return state


async def _exec_transform(node: WorkflowNode, state: dict) -> dict:
    code = _sub(node.config.get("transform", "result = state.get('current_output','')"), state)
    try:
        local_ns: dict[str, Any] = {"state": dict(state)}
        exec(compile(code, "<transform>", "exec"), {"__builtins__": {"str": str, "int": int, "float": float, "json": json}}, local_ns)
        result = local_ns.get("result", state.get("current_output", ""))
        state["current_output"] = str(result)
    except Exception as e:
        state["errors"].append(f"Transform error: {e}")
    return state


async def _exec_webhook_trigger(node: WorkflowNode, state: dict) -> dict:
    # Webhook trigger nodes capture the incoming payload from state
    payload = state.get("trigger_payload", {})
    state["current_output"] = json.dumps(payload) if payload else ""
    return state


async def _exec_schedule_trigger(node: WorkflowNode, state: dict) -> dict:
    import datetime
    state["triggered_at"] = datetime.datetime.utcnow().isoformat()
    state["current_output"] = state["triggered_at"]
    return state


async def _exec_noop(node: WorkflowNode, state: dict) -> dict:
    return state


# ─── Node executor dispatch table ────────────────────────────────────────────

NODE_EXECUTORS: dict = {
    # Flow
    "start":            _exec_noop,
    "end":              _exec_noop,
    "llm":              _exec_llm,
    "code":             _exec_python_tool,
    "python_tool":      _exec_python_tool,
    "transform":        _exec_transform,
    "note":             _exec_noop,
    # Agents
    "agent":            _exec_agent,
    "planner_agent":    _exec_agent,
    "research_agent":   _exec_agent,
    "developer_agent":  _exec_agent,
    "reviewer_agent":   _exec_agent,
    "architect_agent":  _exec_agent,
    "custom_agent":     _exec_agent,
    # MCP
    "mcp":              _exec_mcp_tool,
    "mcp_tool":         _exec_mcp_tool,
    "mcp_server":       _exec_noop,
    "mcp_workflow":     _exec_noop,
    # Tools
    "tool":             _exec_search_tool,
    "api_tool":         _exec_api_tool,
    "shell_tool":       _exec_shell_tool,
    "database_tool":    _exec_database_tool,
    "file_tool":        _exec_file_tool,
    "search_tool":      _exec_search_tool,
    "custom_tool":      _exec_python_tool,
    # Memory
    "memory":           _exec_memory_retrieve,
    "memory_retrieve":  _exec_memory_retrieve,
    "memory_store":     _exec_memory_store,
    "memory_update":    _exec_memory_store,
    "memory_semantic":  _exec_memory_semantic,
    "memory_episodic":  _exec_memory_semantic,
    # RAG
    "rag":              _exec_rag_retrieval,
    "rag_retrieval":    _exec_rag_retrieval,
    "rag_query_expand": _exec_noop,
    "rag_reranker":     _exec_noop,
    "rag_context_builder": _exec_rag_context_builder,
    "rag_citation":     _exec_rag_citation,
    # Logic
    "condition":        _exec_condition,
    "switch":           _exec_switch,
    "router":           _exec_router,
    "if_else":          _exec_condition,
    "parallel":         _exec_noop,
    "merge":            _exec_noop,
    "loop":             _exec_loop,
    "iterator":         _exec_iterator,
    # HITL
    "approval":         _exec_approval,
    "review":           _exec_review,
    "feedback":         _exec_feedback,
    "manual_task":      _exec_noop,
    # Events
    "file_arrival":     _exec_noop,
    "webhook":          _exec_webhook_trigger,
    "schedule_event":   _exec_schedule_trigger,
    "db_change":        _exec_noop,
    "custom_event":     _exec_noop,
}


# ─── Edge condition evaluation ────────────────────────────────────────────────

def _should_follow_edge(condition: str, state: dict) -> bool:
    if not condition:
        return True
    c = condition.lower()
    if c == "true":
        return bool(state.get("condition_result", False))
    if c == "false":
        return not bool(state.get("condition_result", True))
    if c == "approved":
        return bool(state.get("approved", False))
    if c == "rejected":
        return not bool(state.get("approved", True))
    if c == "continue":
        return bool(state.get("loop_continue", False))
    if c == "done":
        return not bool(state.get("loop_continue", True))
    if c == "then":
        return bool(state.get("condition_result", False))
    if c == "else":
        return not bool(state.get("condition_result", True))
    # Switch / router matching
    if c.startswith("case_") or c in ("route_a", "route_b", "route_c", "default"):
        return state.get("switch_value", state.get("route_key", "")) == c
    return True


# ─── Workflow Executor ────────────────────────────────────────────────────────

class WorkflowExecutor:

    async def execute(
        self,
        workflow: Workflow,
        task: str,
        session_ctx: dict,
        variables: dict | None = None,
    ) -> dict:
        state = _make_state(task, session_ctx, variables)
        nodes = {n.id: n for n in workflow.graph.nodes}
        adj: dict[str, list[tuple[str, str, str]]] = {}
        for e in workflow.graph.edges:
            adj.setdefault(e.source, []).append((e.target, e.source_handle, e.condition))

        start_nodes = [n for n in workflow.graph.nodes if n.type == "start"]
        if not start_nodes:
            return {"error": "No START node", "current_output": ""}

        visited: set[str] = set()
        queue = [start_nodes[0].id]

        while queue:
            node_id = queue.pop(0)
            if node_id in visited:
                continue
            visited.add(node_id)
            node = nodes.get(node_id)
            if not node:
                continue
            executor = NODE_EXECUTORS.get(node.type, _exec_noop)
            try:
                result = executor(node, state)
                if asyncio.iscoroutine(result):
                    state = await result
                else:
                    state = result or state
            except Exception as e:
                logger.error(f"[Workflow] Node {node.id} error: {e}")
                state["errors"].append(f"{node.label}: {e}")
            if node.type == "end":
                break
            for target_id, _, condition in adj.get(node_id, []):
                if _should_follow_edge(condition, state):
                    queue.append(target_id)
        return state

    async def stream_execute(
        self,
        workflow: Workflow,
        task: str,
        session_ctx: dict,
        variables: dict | None = None,
        run_id: str | None = None,
        breakpoints: set[str] | None = None,
    ) -> AsyncGenerator[dict, None]:
        """Stream execution events for real-time UI updates with debug support."""
        run_id = run_id or str(uuid.uuid4())
        breakpoints = breakpoints or set()
        state = _make_state(task, session_ctx, variables)
        nodes = {n.id: n for n in workflow.graph.nodes}
        adj: dict[str, list[tuple[str, str, str]]] = {}
        for e in workflow.graph.edges:
            adj.setdefault(e.source, []).append((e.target, e.source_handle, e.condition))

        start_nodes = [n for n in workflow.graph.nodes if n.type == "start"]
        if not start_nodes:
            yield {"type": "error", "message": "No START node"}
            return

        visited: set[str] = set()
        queue = [start_nodes[0].id]
        execution_order: list[str] = []

        yield {"type": "run_start", "run_id": run_id, "workflow_id": workflow.workflow_id, "task": task}

        while queue:
            node_id = queue.pop(0)
            if node_id in visited:
                continue
            visited.add(node_id)
            execution_order.append(node_id)

            node = nodes.get(node_id)
            if not node:
                continue

            # Breakpoint — pause and signal debugger
            if node_id in breakpoints:
                yield {
                    "type": "breakpoint",
                    "node_id": node_id,
                    "node_type": node.type,
                    "label": node.label,
                    "state_snapshot": {k: str(v)[:200] for k, v in state.items() if k != "messages"},
                }

            yield {
                "type": "node_start",
                "run_id": run_id,
                "node_id": node_id,
                "node_type": node.type,
                "label": node.label,
                "timestamp": time.time(),
            }

            t0 = time.monotonic()
            executor = NODE_EXECUTORS.get(node.type, _exec_noop)
            try:
                result = executor(node, state)
                if asyncio.iscoroutine(result):
                    state = await result
                else:
                    state = result or state

                latency_ms = int((time.monotonic() - t0) * 1000)
                yield {
                    "type": "node_done",
                    "run_id": run_id,
                    "node_id": node_id,
                    "output": str(state.get("current_output", ""))[:500],
                    "latency_ms": latency_ms,
                    "state_snapshot": {
                        "variables": state.get("variables", {}),
                        "approved": state.get("approved"),
                        "condition_result": state.get("condition_result"),
                        "loop_count": state.get("loop_count"),
                        "errors": state.get("errors", []),
                    },
                }

                # Emit log for monitoring
                await _log_node_execution(
                    run_id=run_id,
                    node=node,
                    status="success",
                    input_data={"task": task},
                    output_data=str(state.get("current_output", ""))[:1000],
                    latency_ms=latency_ms,
                )

            except Exception as e:
                latency_ms = int((time.monotonic() - t0) * 1000)
                yield {"type": "node_error", "run_id": run_id, "node_id": node_id, "error": str(e), "latency_ms": latency_ms}
                state["errors"].append(f"{node.label}: {e}")
                await _log_node_execution(
                    run_id=run_id, node=node, status="error",
                    input_data={}, output_data="", latency_ms=latency_ms, error=str(e),
                )

                # Error handling based on node config
                on_error = node.config.get("on_error", "continue")
                if on_error == "fail":
                    yield {"type": "complete", "run_id": run_id, "final_output": "", "errors": state.get("errors", []), "status": "failed"}
                    return
                elif on_error == "route_error":
                    for target_id, _, condition in adj.get(node_id, []):
                        if condition == "error":
                            queue.append(target_id)
                    continue

            if node.type == "end":
                break

            for target_id, _, condition in adj.get(node_id, []):
                if _should_follow_edge(condition, state):
                    queue.append(target_id)

        yield {
            "type": "complete",
            "run_id": run_id,
            "final_output": state.get("current_output", ""),
            "errors": state.get("errors", []),
            "execution_order": execution_order,
            "status": "failed" if state.get("errors") else "success",
        }


async def _log_node_execution(
    run_id: str,
    node: WorkflowNode,
    status: str,
    input_data: dict,
    output_data: str,
    latency_ms: int,
    error: str = "",
) -> None:
    try:
        from database.init_db import get_connection
        log_id = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO workflow_node_logs
                   (log_id, run_id, node_id, node_type, node_label, status,
                    input_snapshot, output_data, error_msg, latency_ms, completed_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,datetime('now'))""",
                (log_id, run_id, node.id, node.type, node.label, status,
                 json.dumps(input_data), output_data, error, latency_ms),
            )
            await db.commit()
    except Exception as e:
        logger.debug(f"Node log write failed (non-critical): {e}")


workflow_executor = WorkflowExecutor()
