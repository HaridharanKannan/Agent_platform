"""
AI Agent Platform — Entry Point
================================
Start with:  python app.py
"""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

# Ensure the project root is on the Python path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Bootstrap storage directories before any other imports
from config import settings, BASE_DIR

for key in ("documents", "workspaces", "vectors", "chats", "audit"):
    (BASE_DIR / getattr(settings.storage, key)).mkdir(parents=True, exist_ok=True)

from loguru import logger
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from pydantic import BaseModel

# Import nicegui module object BEFORE the local 'ui' package is imported below
# to prevent the local ui/ package from shadowing nicegui.ui in this namespace.
import nicegui
from nicegui import app as nicegui_app


# ── Startup / shutdown lifecycle ──────────────────────────────────────

async def _platform_startup() -> None:
    logger.info("=" * 60)
    logger.info(f"  {settings.server.title}")
    logger.info(f"  URL: http://{settings.server.host}:{settings.server.port}")
    logger.info("=" * 60)

    from database.init_db import init_database
    await init_database()

    from auth.auth import auth_manager
    await auth_manager.seed_users()

    # Seed the built-in Auto pipeline — must run after seed_users so owner_id=1 exists
    from rag.pipeline_manager import pipeline_manager
    await pipeline_manager.seed_auto_pipeline()

    # Seed dynamic RBAC roles and panel visibility defaults
    from auth.rbac import rbac_engine
    await rbac_engine.seed_system_roles()

    from tools.registry import tool_registry
    from tools.filesystem_tool import register_filesystem_tools
    from tools.database_tool import register_database_tools
    from tools.shell_tool import register_shell_tools
    from tools.rag_tool import register_rag_tools
    from tools.ansa_tool import register_ansa_tools
    register_filesystem_tools(tool_registry)
    register_database_tools(tool_registry)
    register_shell_tools(tool_registry)
    register_rag_tools(tool_registry)
    register_ansa_tools(tool_registry)

    from agents.graph import agent_graph
    await agent_graph.initialize()

    # Auto-connect any previously saved MCP servers
    try:
        from mcp.registry import mcp_registry
        await mcp_registry.auto_connect_all()
    except Exception as e:
        logger.warning(f"MCP auto-connect warning: {e}")

    # Seed built-in agent definitions (researcher, coder, document_agent, ansa_agent)
    try:
        from agents.agent_definition import seed_builtin_agents
        await seed_builtin_agents()
    except Exception as e:
        logger.warning(f"Agent definition seed warning: {e}")

    # Load agent plugins from agents/plugins/
    try:
        from agents.plugin_loader import load_all_plugins
        await load_all_plugins(user_id=1)
    except Exception as e:
        logger.warning(f"Agent plugin load warning: {e}")

    # Seed built-in workflow templates
    try:
        from workflows.templates import template_manager
        await template_manager.seed_builtin_templates()
    except Exception as e:
        logger.warning(f"Template seed warning: {e}")

    # Start workflow scheduler
    try:
        from workflows.scheduler import workflow_scheduler
        await workflow_scheduler.start()
    except Exception as e:
        logger.warning(f"Scheduler start warning: {e}")

    # Start infrastructure monitoring collector + seed default alert rules
    try:
        from monitoring.collector import metrics_collector
        from monitoring.alerting import alert_manager
        await metrics_collector.start()
        await alert_manager.seed_default_rules()
    except Exception as e:
        logger.warning(f"Monitoring start warning: {e}")

    logger.info("Platform ready ✓")


nicegui_app.on_startup(_platform_startup)


# ── FastAPI application ───────────────────────────────────────────────

fastapi_app = FastAPI(
    title=settings.server.title,
    version="1.0.0",
    description="AI Agent Platform REST API",
)


# ── REST API helpers ──────────────────────────────────────────────────

async def _get_session(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    token = authorization.split(" ", 1)[1]
    from sessions.session_manager import session_manager
    session = await session_manager.get_session_from_token(token)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    # Publish caller identity to request-scoped context so deep call stacks
    # (tool handlers, MCP registry) can resolve per-user credentials without
    # needing user_id threaded through every function signature.
    from auth.context import current_user_id
    current_user_id.set(session.get("user_id", 0))
    return session


# ── REST API routes ───────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str


class ChatRequest(BaseModel):
    message: str
    thread_id: str | None = None


class ApprovalRequest(BaseModel):
    decision: str  # "approve" | "reject"


@fastapi_app.post("/api/auth/login")
async def api_login(req: LoginRequest, request: Request):
    from auth.auth import auth_manager
    from sessions.session_manager import session_manager
    from audit.audit_logger import audit_logger
    from auth.rate_limiter import record_attempt, is_account_locked, check_ip_rate_limit

    ip = request.client.host if request.client else "unknown"

    # IP-based rate limit
    if not check_ip_rate_limit(ip):
        raise HTTPException(status_code=429, detail="Too many requests from this IP")

    # Account lock check
    locked, reason = await is_account_locked(req.username)
    if locked:
        raise HTTPException(status_code=403, detail=reason)

    user = await auth_manager.authenticate(req.username, req.password)
    if not user:
        await record_attempt(req.username, ip, success=False)
        await audit_logger.log_login(req.username, 0, False, ip=ip)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    await record_attempt(req.username, ip, success=True)
    # Update last_login + last_ip
    from database.init_db import get_connection
    async with get_connection() as db:
        await db.execute(
            "UPDATE users SET last_login=datetime('now'), last_ip=? WHERE id=?",
            (ip, user["id"]),
        )
        await db.commit()

    user_agent = request.headers.get("user-agent", "")
    session = await session_manager.create_session(user, ip=ip, user_agent=user_agent)
    await audit_logger.log_login(req.username, user["id"], True, ip=ip)
    return session


@fastapi_app.post("/api/auth/logout")
async def api_logout(session=Depends(_get_session)):
    from sessions.session_manager import session_manager
    await session_manager.terminate_session(session["session_id"])
    return {"status": "logged out"}


@fastapi_app.get("/api/sessions")
async def api_sessions(session=Depends(_get_session)):
    if session["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    from sessions.session_manager import session_manager
    return await session_manager.list_active_sessions()


@fastapi_app.post("/api/chat")
async def api_chat(req: ChatRequest, session=Depends(_get_session)):
    import uuid
    from agents.graph import agent_graph
    from agents.state import initial_state

    thread_id = req.thread_id or str(uuid.uuid4())
    state = initial_state(
        task=req.message,
        session_id=session["session_id"],
        user_id=session["user_id"],
        username=session["username"],
        role=session["role"],
        workspace=session["workspace"],
        thread_id=thread_id,
    )
    state["messages"] = [{"role": "user", "content": req.message}]
    result = await agent_graph.run(state, thread_id)
    return {
        "thread_id": thread_id,
        "response": result.get("final_response", ""),
        "task_type": result.get("task_type", "general"),
    }


@fastapi_app.post("/api/approve/{thread_id}")
async def api_approve(
    thread_id: str, req: ApprovalRequest, session=Depends(_get_session)
):
    from agents.graph import agent_graph
    from audit.audit_logger import audit_logger

    if req.decision not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="decision must be 'approve' or 'reject'")

    result = await agent_graph.resume(thread_id, req.decision)
    await audit_logger.log_approval("api", req.decision, session["session_id"], session["user_id"])
    return {"status": req.decision, "response": result.get("final_response", "")}


@fastapi_app.get("/api/models")
async def api_models():
    from models.ollama_client import ollama_client
    available = await ollama_client.is_available()
    models = await ollama_client.list_models() if available else []
    return {"available": available, "models": models}


@fastapi_app.get("/api/tools")
async def api_tools(session=Depends(_get_session)):
    from tools.registry import tool_registry
    return tool_registry.list_tools(role=session["role"])


@fastapi_app.get("/api/audit")
async def api_audit(
    limit: int = 100,
    action: str | None = None,
    user: str | None = None,
    session=Depends(_get_session),
):
    if session["role"] not in ("admin", "developer"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    from audit.audit_logger import audit_logger
    return await audit_logger.get_logs(limit=limit, action_filter=action, user_filter=user)


@fastapi_app.get("/api/health")
async def health():
    from models.ollama_client import ollama_client
    ollama_ok = await ollama_client.is_available()
    return {
        "status": "ok",
        "platform": settings.server.title,
        "ollama": "online" if ollama_ok else "offline",
    }


# MCP API routes — auth-only guards use dependencies=[...] to avoid unused-param hints

@fastapi_app.get("/api/mcp/servers-all", dependencies=[Depends(_get_session)])
async def mcp_list():
    from mcp.registry import mcp_registry
    return await mcp_registry.list_servers()


class MCPAddRequest(BaseModel):
    name: str
    transport: str
    url: str = ""
    command: str = ""
    args: list = []
    env: dict = {}
    headers: dict = {}
    user_id: str = ""
    api_key: str = ""


@fastapi_app.post("/api/mcp/servers")
async def mcp_add(req: MCPAddRequest, session=Depends(_get_session)):
    from mcp.registry import mcp_registry
    sid = await mcp_registry.add_server(
        name=req.name, transport=req.transport,
        url=req.url, command=req.command,
        args=req.args, env=req.env,
        headers=req.headers,
        user_id=req.user_id, api_key=req.api_key,
        created_by=session["user_id"],
    )
    ok, err = await mcp_registry.connect(sid)
    return {"server_id": sid, "connected": ok, "error": err}


@fastapi_app.post("/api/mcp/servers/{server_id}/connect", dependencies=[Depends(_get_session)])
async def mcp_connect(server_id: str):
    from mcp.registry import mcp_registry
    ok, err = await mcp_registry.connect(server_id)
    return {"connected": ok, "error": err}


class MCPCallRequest(BaseModel):
    tool_name: str
    arguments: dict = {}


@fastapi_app.post("/api/mcp/servers/{server_id}/call")
async def mcp_call_tool(
    server_id: str, req: MCPCallRequest, session=Depends(_get_session)
):
    from mcp.registry import mcp_registry
    result = await mcp_registry.call_tool(
        server_id, req.tool_name, req.arguments,
        caller_user_id=session.get("user_id", 0),
    )
    return {"result": result}


# ── Metadata endpoints (no auth — used by standalone workflow editor) ─────────

@fastapi_app.get("/api/tools-list")
async def tools_list_noauth():
    from tools.registry import tool_registry
    return tool_registry.list_tools()


@fastapi_app.get("/api/agents-list")
async def agents_list_noauth():
    from agents.agent_definition import list_agent_definitions
    return await list_agent_definitions()


@fastapi_app.get("/api/models-list")
async def models_list_noauth():
    from models.ollama_client import ollama_client
    return await ollama_client.list_models()


@fastapi_app.get("/api/mcp/servers-list")
async def mcp_servers_list_noauth():
    from mcp.registry import mcp_registry
    servers = await mcp_registry.list_servers()
    return [
        {
            "server_id": s["server_id"],
            "name": s["name"],
            "is_connected": s.get("is_connected", False),
        }
        for s in servers
    ]


@fastapi_app.get("/api/mcp/servers/{server_id}/tools")
async def mcp_server_tools(server_id: str):
    from mcp.registry import mcp_registry
    return await mcp_registry.get_cached_tools(server_id)


@fastapi_app.get("/api/mcp/servers/{server_id}/refresh-tools")
async def mcp_refresh_tools_noauth(server_id: str):
    """Live-refresh tool list from the connected MCP server and update the cache."""
    from mcp.registry import mcp_registry
    tools = await mcp_registry.refresh_tools(server_id)
    return [t.to_dict() for t in tools]


# ── Memory Center REST API ────────────────────────────────────────────

class FactRequest(BaseModel):
    fact: str
    memory_type: str = "fact"
    confidence: float = 1.0
    source: str = ""
    tags: list = []


class PolicyRequest(BaseModel):
    name: str
    memory_type: str
    retention_days: int = 90
    max_items: int | None = None
    auto_archive: bool = False
    auto_delete: bool = False
    classification: str = "internal"


@fastapi_app.get("/api/memory/stats")
async def api_memory_stats(session=Depends(_get_session)):
    from memory.memory_service import memory_service
    return await memory_service.get_stats(user_id=session["user_id"])


@fastapi_app.get("/api/memory/facts")
async def api_list_facts(
    memory_type: str | None = None,
    limit: int = 100,
    session=Depends(_get_session),
):
    from memory.memory_service import memory_service
    return await memory_service.list_facts(session["user_id"], limit=limit, memory_type=memory_type)


@fastapi_app.post("/api/memory/facts")
async def api_store_fact(req: FactRequest, session=Depends(_get_session)):
    from memory.memory_service import memory_service
    mid = await memory_service.store_fact(
        user_id=session["user_id"],
        fact=req.fact,
        memory_type=req.memory_type,
        confidence=req.confidence,
        source=req.source,
        tags=req.tags,
    )
    return {"memory_id": mid}


@fastapi_app.delete("/api/memory/facts/{memory_id}")
async def api_delete_fact(memory_id: str, session=Depends(_get_session)):
    from memory.memory_service import memory_service
    await memory_service.delete_fact(memory_id)
    return {"status": "archived"}


@fastapi_app.get("/api/memory/episodes")
async def api_list_episodes(
    limit: int = 50,
    outcome_quality: str | None = None,
    session=Depends(_get_session),
):
    from memory.episodic_memory import episodic_memory
    return await episodic_memory.list_episodes(
        session["user_id"], limit=limit, outcome_quality=outcome_quality
    )


@fastapi_app.get("/api/memory/conversations")
async def api_conversations(
    limit: int = 100,
    search: str = "",
    session=Depends(_get_session),
):
    from memory.memory_service import memory_service
    return await memory_service.get_conversations(session["user_id"], limit=limit, search=search)


@fastapi_app.get("/api/memory/audit")
async def api_memory_audit(
    limit: int = 100,
    memory_type: str | None = None,
    session=Depends(_get_session),
):
    from memory.memory_service import memory_service
    return await memory_service.get_audit_log(limit=limit, memory_type=memory_type)


@fastapi_app.get("/api/memory/policies")
async def api_list_policies(session=Depends(_get_session)):
    from memory.memory_service import memory_service
    return await memory_service.list_policies()


@fastapi_app.post("/api/memory/policies")
async def api_upsert_policy(req: PolicyRequest, session=Depends(_get_session)):
    from memory.memory_service import memory_service
    pid = await memory_service.upsert_policy(**req.dict())
    return {"policy_id": pid}


@fastapi_app.post("/api/memory/backup")
async def api_create_backup(session=Depends(_get_session)):
    from memory.memory_service import memory_service
    path = await memory_service.create_backup()
    return {"path": path}


@fastapi_app.get("/api/memory/backups")
async def api_list_backups(session=Depends(_get_session)):
    from memory.memory_service import memory_service
    return await memory_service.list_backups()


# ── RAG Studio REST API ───────────────────────────────────────────────

class RagPipelineRequest(BaseModel):
    name: str
    description: str = ""
    chunking_strategy: str = "fixed"
    chunking_config: dict = {}
    tokenizer: str = "whitespace"
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_provider: str = "local"
    index_strategy: str = "dense"
    retrieval_method: str = "similarity"
    retrieval_config: dict = {}
    reranker: str = "none"
    reranker_config: dict = {}


class RagCollectionRequest(BaseModel):
    name: str
    pipeline_id: str
    description: str = ""
    access_level: str = "private"


class RagSearchRequest(BaseModel):
    query: str
    top_k: int = 5
    method: str = "similarity"
    reranker: str = "none"


@fastapi_app.get("/api/rag/stats")
async def rag_stats(session=Depends(_get_session)):
    from rag.monitor import rag_monitor
    return await rag_monitor.get_platform_summary()


@fastapi_app.get("/api/rag/pipelines")
async def rag_list_pipelines(session=Depends(_get_session)):
    from rag.pipeline_manager import pipeline_manager
    return await pipeline_manager.list(owner_id=session["user_id"])


@fastapi_app.post("/api/rag/pipelines")
async def rag_create_pipeline(req: RagPipelineRequest, session=Depends(_get_session)):
    from rag.pipeline_manager import pipeline_manager
    return await pipeline_manager.create(owner_id=session["user_id"], **req.dict())


@fastapi_app.delete("/api/rag/pipelines/{pipeline_id}")
async def rag_delete_pipeline(pipeline_id: str, session=Depends(_get_session)):
    from rag.pipeline_manager import pipeline_manager
    await pipeline_manager.delete(pipeline_id)
    return {"status": "deleted"}


@fastapi_app.get("/api/rag/collections")
async def rag_list_collections(session=Depends(_get_session)):
    from rag.collection_manager import collection_manager
    return await collection_manager.list(owner_id=session["user_id"])


@fastapi_app.post("/api/rag/collections")
async def rag_create_collection(req: RagCollectionRequest, session=Depends(_get_session)):
    from rag.collection_manager import collection_manager
    return await collection_manager.create(
        req.name, req.pipeline_id, req.description, session["user_id"], req.access_level
    )


@fastapi_app.delete("/api/rag/collections/{collection_id}")
async def rag_delete_collection(collection_id: str, session=Depends(_get_session)):
    from rag.collection_manager import collection_manager
    await collection_manager.delete(collection_id)
    return {"status": "deleted"}


@fastapi_app.get("/api/rag/collections/{collection_id}/documents")
async def rag_list_docs(collection_id: str, session=Depends(_get_session)):
    from rag.collection_manager import collection_manager
    return await collection_manager.list_documents(collection_id)


@fastapi_app.post("/api/rag/collections/{collection_id}/search")
async def rag_search(collection_id: str, req: RagSearchRequest, session=Depends(_get_session)):
    from rag.collection_manager import collection_manager
    from rag.reranker_engine import reranker_engine
    hits = await collection_manager.search(collection_id, req.query, req.top_k, req.method)
    if req.reranker != "none":
        hits = await reranker_engine.rerank(req.query, hits, req.reranker)
    return hits


@fastapi_app.get("/api/rag/embeddings")
async def rag_list_embeddings(session=Depends(_get_session)):
    from rag.embedding_registry import embedding_registry
    return await embedding_registry.list_models()


@fastapi_app.get("/api/rag/monitor/stats")
async def rag_monitor_stats(hours: int = 24, session=Depends(_get_session)):
    from rag.monitor import rag_monitor
    return await rag_monitor.get_query_stats(hours=hours)


@fastapi_app.get("/api/rag/cost/summary")
async def rag_cost_summary(days: int = 30, session=Depends(_get_session)):
    from rag.cost_tracker import cost_tracker
    return await cost_tracker.get_summary(days=days)


# ── Monitoring REST API ───────────────────────────────────────────────

@fastapi_app.get("/api/monitoring/summary")
async def monitoring_summary(session=Depends(_get_session)):
    from monitoring.service import monitoring_service
    return await monitoring_service.get_platform_summary()


@fastapi_app.get("/api/monitoring/hardware/current")
async def monitoring_hardware_current(session=Depends(_get_session)):
    from monitoring.collector import metrics_collector
    return metrics_collector.get_current()


@fastapi_app.get("/api/monitoring/hardware/history")
async def monitoring_hardware_history(
    metric_type: str,
    metric_name: str,
    hours: int = 1,
    session=Depends(_get_session),
):
    from monitoring.service import monitoring_service
    return await monitoring_service.get_hardware_history(metric_type, metric_name, hours)


@fastapi_app.get("/api/monitoring/agents")
async def monitoring_agents(hours: int = 24, session=Depends(_get_session)):
    from monitoring.tracker import agent_tracker
    return await agent_tracker.get_stats(hours=hours)


@fastapi_app.get("/api/monitoring/agents/trend")
async def monitoring_agents_trend(hours: int = 24, session=Depends(_get_session)):
    from monitoring.tracker import agent_tracker
    return await agent_tracker.get_hourly_trend(hours=hours)


@fastapi_app.get("/api/monitoring/mcp")
async def monitoring_mcp(hours: int = 24, session=Depends(_get_session)):
    from monitoring.tracker import mcp_tracker
    return await mcp_tracker.get_stats(hours=hours)


@fastapi_app.get("/api/monitoring/mcp/slowest")
async def monitoring_mcp_slowest(limit: int = 10, hours: int = 24, session=Depends(_get_session)):
    from monitoring.tracker import mcp_tracker
    return await mcp_tracker.get_slowest_tools(limit=limit, hours=hours)


@fastapi_app.get("/api/monitoring/llm")
async def monitoring_llm(hours: int = 24, session=Depends(_get_session)):
    from monitoring.tracker import llm_tracker
    return await llm_tracker.get_stats(hours=hours)


@fastapi_app.get("/api/monitoring/alerts/rules")
async def monitoring_alert_rules(session=Depends(_get_session)):
    from monitoring.alerting import alert_manager
    return await alert_manager.get_rules()


@fastapi_app.post("/api/monitoring/alerts/rules")
async def monitoring_create_rule(rule: dict, session=Depends(_get_session)):
    if session.get("role") not in ("admin", "super_admin", "developer"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    from monitoring.alerting import alert_manager
    rid = await alert_manager.upsert_rule(rule)
    return {"rule_id": rid}


@fastapi_app.delete("/api/monitoring/alerts/rules/{rule_id}")
async def monitoring_delete_rule(rule_id: str, session=Depends(_get_session)):
    if session.get("role") not in ("admin", "super_admin", "developer"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    from monitoring.alerting import alert_manager
    await alert_manager.delete_rule(rule_id)
    return {"status": "deleted"}


@fastapi_app.get("/api/monitoring/alerts/history")
async def monitoring_alert_history(
    hours: int = 24, limit: int = 100, session=Depends(_get_session)
):
    from monitoring.alerting import alert_manager
    return await alert_manager.get_history(limit=limit, hours=hours)


@fastapi_app.post("/api/monitoring/alerts/{alert_id}/acknowledge")
async def monitoring_ack_alert(alert_id: str, session=Depends(_get_session)):
    from monitoring.alerting import alert_manager
    await alert_manager.acknowledge(alert_id)
    return {"status": "acknowledged"}


@fastapi_app.get("/api/monitoring/export/{dataset}")
async def monitoring_export(
    dataset: str,
    hours: int = 24,
    fmt: str = "json",
    session=Depends(_get_session),
):
    from monitoring.exporter import monitoring_exporter
    from fastapi.responses import Response

    if dataset == "hardware":
        data = await monitoring_exporter.export_hardware(hours, fmt)
    elif dataset == "agents":
        data = await monitoring_exporter.export_agents(hours, fmt)
    elif dataset == "mcp":
        data = await monitoring_exporter.export_mcp(hours, fmt)
    elif dataset == "llm":
        data = await monitoring_exporter.export_llm(hours, fmt)
    elif dataset == "alerts":
        data = await monitoring_exporter.export_alerts(hours, fmt)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown dataset: {dataset}")

    mime = {
        "json": "application/json",
        "csv": "text/csv",
        "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }.get(fmt, "application/json")
    ext = {"json": "json", "csv": "csv", "excel": "xlsx"}.get(fmt, "json")
    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{dataset}_{hours}h.{ext}"'},
    )


# Agent definition API routes
@fastapi_app.get("/api/agent-definitions", dependencies=[Depends(_get_session)])
async def agent_definitions_list():
    import json as _j
    from database.init_db import get_connection
    async with get_connection() as db:
        cur = await db.execute(
            "SELECT agent_id,name,description,model,tools,created_at FROM agent_definitions WHERE is_active=1"
        )
        rows = await cur.fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["tools"] = _j.loads(d.get("tools", "[]"))
        result.append(d)
    return result


# ── Context & Memory Management REST API ─────────────────────────────

class CompactionRequest(BaseModel):
    session_id: str
    thread_id:  str = ""
    strategy:   str = "abstractive"
    model:      str = ""


class VersionRestoreRequest(BaseModel):
    session_id: str


class MemorySearchRequest(BaseModel):
    query: str
    types: list = ["conversation", "semantic", "episodic", "version"]
    limit: int  = 50


class MemoryExportRequest(BaseModel):
    types: list = ["raw", "versions"]
    fmt:   str  = "json"


class SnapshotRequest(BaseModel):
    session_id: str
    thread_id:  str = ""
    model_name: str = ""


# ── Context window endpoints ──────────────────────────────────────────

@fastapi_app.get("/api/context/window")
async def api_context_window(
    session_id: str = "",
    thread_id:  str = "",
    model_name: str = "",
    session=Depends(_get_session),
):
    from memory.context_manager import context_manager
    sid = session_id or session["session_id"]
    return await context_manager.get_context_breakdown(
        sid, session["user_id"], model_name, thread_id
    )


@fastapi_app.get("/api/context/breakdown")
async def api_context_breakdown(
    session_id: str = "",
    model_name: str = "",
    session=Depends(_get_session),
):
    from memory.context_manager import context_manager
    sid = session_id or session["session_id"]
    bd  = await context_manager.get_context_breakdown(sid, session["user_id"], model_name)
    return bd["breakdown"]


@fastapi_app.get("/api/context/forecast")
async def api_context_forecast(
    session_id: str = "",
    model_name: str = "",
    session=Depends(_get_session),
):
    from memory.context_manager import context_manager
    sid = session_id or session["session_id"]
    return await context_manager.get_token_forecast(sid, session["user_id"], model_name)


@fastapi_app.get("/api/context/optimize")
async def api_context_optimize(
    session_id: str = "",
    model_name: str = "",
    session=Depends(_get_session),
):
    from memory.context_manager import context_manager
    sid = session_id or session["session_id"]
    return await context_manager.get_optimisation_plan(sid, session["user_id"], model_name)


@fastapi_app.post("/api/context/snapshot")
async def api_context_snapshot(req: SnapshotRequest, session=Depends(_get_session)):
    from memory.context_manager import context_manager
    sid = await context_manager.save_snapshot(
        req.session_id or session["session_id"],
        session["user_id"],
        req.model_name,
        req.thread_id,
    )
    return {"snapshot_id": sid}


@fastapi_app.get("/api/context/snapshots")
async def api_context_snapshots(
    session_id: str = "",
    hours: int = 48,
    session=Depends(_get_session),
):
    from memory.context_manager import context_manager
    return await context_manager.get_snapshot_history(session["user_id"], hours=hours)


@fastapi_app.get("/api/context/overview")
async def api_context_overview(session=Depends(_get_session)):
    from memory.context_manager import context_manager
    return await context_manager.get_platform_context_overview()


@fastapi_app.get("/api/context/analytics")
async def api_context_analytics(
    days: int = 30,
    session=Depends(_get_session),
):
    from memory.context_manager import context_manager
    return await context_manager.get_memory_analytics(session["user_id"], days=days)


# ── Memory version endpoints ──────────────────────────────────────────

@fastapi_app.get("/api/memory/versions")
async def api_list_versions(
    session_id: str = "",
    thread_id:  str = "",
    session=Depends(_get_session),
):
    from memory.compaction_engine import compaction_engine
    sid = session_id or session["session_id"]
    return await compaction_engine.list_versions(sid, session["user_id"], thread_id)


@fastapi_app.get("/api/memory/versions/all")
async def api_list_all_versions(
    limit: int = 100,
    session=Depends(_get_session),
):
    from memory.compaction_engine import compaction_engine
    return await compaction_engine.list_all_versions(session["user_id"], limit=limit)


@fastapi_app.post("/api/memory/versions")
async def api_create_version(req: CompactionRequest, session=Depends(_get_session)):
    from memory.compaction_engine import compaction_engine
    from memory.memory_service import memory_service

    sid  = req.session_id or session["session_id"]
    msgs = await memory_service.get_conversations(session["user_id"], limit=200)
    messages = [{"role": m["role"], "content": m["content"]} for m in msgs]

    fn_map = {
        "abstractive":     compaction_engine.compact_abstractive,
        "hierarchical":    compaction_engine.compact_hierarchical,
        "fact_extraction": compaction_engine.compact_fact_extraction,
        "task_based":      compaction_engine.compact_task_based,
        "raw":             compaction_engine.create_raw_version,
    }
    fn  = fn_map.get(req.strategy, compaction_engine.compact_abstractive)
    kwarg = {"model": req.model} if req.strategy != "raw" else {}
    ver = await fn(messages, sid, session["user_id"], req.thread_id, **kwarg)
    return ver


@fastapi_app.get("/api/memory/versions/{version_id}")
async def api_get_version(version_id: str, session=Depends(_get_session)):
    from memory.compaction_engine import compaction_engine
    ver = await compaction_engine.get_version(version_id)
    if not ver:
        raise HTTPException(status_code=404, detail="Version not found")
    return ver


@fastapi_app.delete("/api/memory/versions/{version_id}")
async def api_delete_version(version_id: str, session=Depends(_get_session)):
    from memory.compaction_engine import compaction_engine
    ok = await compaction_engine.delete_version(version_id, session["user_id"])
    return {"status": "deleted" if ok else "not_found"}


@fastapi_app.post("/api/memory/versions/{version_id}/restore")
async def api_restore_version(
    version_id: str, req: VersionRestoreRequest, session=Depends(_get_session)
):
    from memory.compaction_engine import compaction_engine
    return await compaction_engine.restore_version(
        version_id, req.session_id or session["session_id"], session["user_id"]
    )


@fastapi_app.get("/api/memory/versions/diff/{version_id_a}/{version_id_b}")
async def api_diff_versions(
    version_id_a: str, version_id_b: str, session=Depends(_get_session)
):
    from memory.compaction_engine import compaction_engine
    return await compaction_engine.diff_versions(version_id_a, version_id_b)


# ── Memory importance endpoints ───────────────────────────────────────

@fastapi_app.get("/api/memory/importance")
async def api_importance_scores(
    session_id: str = "",
    limit: int = 200,
    session=Depends(_get_session),
):
    from memory.compaction_engine import compaction_engine
    sid = session_id or session["session_id"]
    return await compaction_engine.get_importance_scores(sid, session["user_id"], limit=limit)


@fastapi_app.post("/api/memory/importance/score")
async def api_score_messages(
    session_id: str = "",
    session=Depends(_get_session),
):
    from memory.compaction_engine import compaction_engine
    from memory.memory_service import memory_service
    sid  = session_id or session["session_id"]
    msgs = await memory_service.get_conversations(session["user_id"], limit=100)
    messages = [{"role": m["role"], "content": m["content"]} for m in msgs]
    return await compaction_engine.score_messages(messages, sid, session["user_id"])


# ── Cross-memory search ───────────────────────────────────────────────

@fastapi_app.post("/api/memory/search")
async def api_memory_search(req: MemorySearchRequest, session=Depends(_get_session)):
    from memory.compaction_engine import compaction_engine
    return await compaction_engine.search_all_memory(
        req.query, session["user_id"], types=req.types, limit=req.limit
    )


# ── Memory analytics ──────────────────────────────────────────────────

@fastapi_app.get("/api/memory/analytics/growth")
async def api_memory_growth(days: int = 30, session=Depends(_get_session)):
    from memory.context_manager import context_manager
    return await context_manager.get_memory_analytics(session["user_id"], days=days)


# ── Compaction audit ──────────────────────────────────────────────────

@fastapi_app.get("/api/memory/compaction/audit")
async def api_compaction_audit(
    limit: int = 100,
    session=Depends(_get_session),
):
    from memory.compaction_engine import compaction_engine
    return await compaction_engine.get_compaction_audit(session["user_id"], limit=limit)


# ── Memory export ─────────────────────────────────────────────────────

@fastapi_app.post("/api/memory/export")
async def api_memory_export(req: MemoryExportRequest, session=Depends(_get_session)):
    from memory.compaction_engine import compaction_engine
    from fastapi.responses import Response

    types = req.types if isinstance(req.types, list) else [req.types]
    content, filename = await compaction_engine.export_memory(
        session["user_id"], types, req.fmt
    )
    mime = {
        "json":     "application/json",
        "csv":      "text/csv",
        "markdown": "text/plain",
    }.get(req.fmt, "application/json")
    return Response(
        content=content,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── NiceGUI page registrations ────────────────────────────────────────
# These imports register @ui.page decorators with the nicegui runtime.
# They must come AFTER fastapi_app is defined so pages can reference it.
# Import UI page modules for their @ui.page side-effects (registers routes).
# importlib.import_module avoids Pylance "not accessed" hints on bare imports.
import importlib as _il
for _page_module in (
    "ui.login", "ui.dashboard", "ui.chat", "ui.documents",
    "ui.audit", "ui.settings", "ui.workflow_builder",
    "ui.agent_builder", "ui.mcp_manager",
    "ui.memory_center",
    "ui.rag_studio", "ui.workflow_studio",
    "ui.admin_panel",           # Enterprise RBAC admin panel
    "ui.profile",               # User profile & MCP credential settings
    "ui.monitoring_dashboard",  # Infrastructure Monitoring Dashboard
    "ui.context_memory_dashboard",  # Context & Memory Management Dashboard
):
    _il.import_module(_page_module)

# Register admin REST API router with session-aware dependency injection
from api.routes.admin import router as _admin_router
from middleware.permission_middleware import get_session_or_apikey

def _admin_dep(session=Depends(_get_session)):
    if session.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return session

# Override the placeholder Depends(lambda: None) in admin routes with real session guard
_admin_router.dependencies.insert(0, Depends(_admin_dep))
fastapi_app.include_router(_admin_router)

# Register Enterprise Workflow Studio routes (must be before legacy builder so
# its enhanced endpoints — breakpoints, metrics, versioning — take precedence).
from ui.workflow_studio import register_studio_routes
register_studio_routes(fastapi_app)

# Register legacy workflow builder routes for /workflow-editor HTML page.
# Basic CRUD routes in the builder are now superseded by the studio routes above.
from ui.workflow_builder import register_workflow_routes
register_workflow_routes(fastapi_app)

# Mount NiceGUI onto the FastAPI application
nicegui.ui.run_with(
    fastapi_app,
    storage_secret=settings.auth.jwt_secret,
    title=settings.server.title,
    favicon="🤖",
)


# ── Server start ──────────────────────────────────────────────────────

if __name__ in ("__main__", "__mp_main__"):
    import uvicorn

    logger.info(f"Starting {settings.server.title} on "
                f"http://{settings.server.host}:{settings.server.port}")

    uvicorn.run(
        fastapi_app,
        host=settings.server.host,
        port=settings.server.port,
        reload=settings.server.reload,
    )
