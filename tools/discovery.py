"""
Unified Dynamic Tool Discovery Engine.

Before every agent request this engine:
  1. Resolves which tools are visible for (user, role, project, agent, task)
  2. Applies health filtering   — hides unhealthy tools
  3. Applies permission checks  — role + access policies + agent scope
  4. Applies category filtering — agent allowed/blocked categories
  5. Applies task-aware scoring — keyword relevance ranking
  6. Returns a ranked, filtered tool list — never more than max_tools

Results are cached by (user, role, project, agent, environment) with a
configurable TTL so repeated calls within a session are nearly free.

Tool types covered:  PLATFORM, MCP, WORKFLOW, AGENT_INTERNAL, PLUGIN, CUSTOM
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Optional

from loguru import logger

from tools.registry import ToolDefinition, HealthStatus, ToolCategory, ToolType
from tools.discovery_cache import discovery_cache

if TYPE_CHECKING:
    from agents.agent_definition import AgentDefinition


# ── User context loader ───────────────────────────────────────────────

async def _load_user_context(user_id: int) -> dict:
    """
    Fetch per-user attributes that affect tool visibility:
      department, designation, org_id, allowed_tool_categories (if set on user profile)

    Returns a dict with safe defaults so callers never need to guard None.
    """
    ctx = {"department": "", "designation": "", "org_id": 1, "groups": []}
    if not user_id:
        return ctx
    try:
        from database.init_db import get_connection
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT department, designation, org_id FROM users WHERE id=?",
                (user_id,),
            )
            row = await cur.fetchone()
        if row:
            ctx["department"]  = row["department"]  or ""
            ctx["designation"] = row["designation"] or ""
            ctx["org_id"]      = row["org_id"]      or 1
    except Exception:
        pass
    return ctx


# ── Task → Category keyword map ──────────────────────────────────────

_TASK_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    ToolCategory.CAE.value: [
        "mesh", "simulation", "crash", "ansa", "ls-dyna", "lsdyna", "meta",
        "abaqus", "fem", "finite element", "cae", "solver", "cfd", "nastran",
        "pamcrash", "structural", "impact", "frontal", "side", "load case",
    ],
    ToolCategory.FILES.value: [
        "file", "document", "read", "write", "upload", "download", "folder",
        "directory", "open", "save", "pdf", "excel", "csv", "report",
    ],
    ToolCategory.KNOWLEDGE.value: [
        "search", "find", "knowledge", "rag", "retrieve", "query", "lookup",
        "reference", "documentation", "wiki", "knowledge base", "semantic",
    ],
    ToolCategory.DATA.value: [
        "database", "sql", "query", "data", "record", "table", "insert",
        "update", "delete", "select", "analytics", "dataset",
    ],
    ToolCategory.WORKFLOW.value: [
        "workflow", "pipeline", "process", "automate", "schedule", "trigger",
        "orchestrate", "task", "job", "batch",
    ],
    ToolCategory.COMMUNICATION.value: [
        "email", "slack", "notify", "message", "report", "send", "notification",
        "alert", "teams", "chat",
    ],
    ToolCategory.ADMINISTRATION.value: [
        "user", "admin", "permission", "role", "manage", "create user",
        "delete user", "access", "rbac", "policy",
    ],
    ToolCategory.DEPLOYMENT.value: [
        "deploy", "release", "publish", "version", "ci", "cd", "devops",
        "build", "test", "container", "docker", "kubernetes",
    ],
}

_STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "must", "can", "i", "me", "my", "we", "our",
    "you", "your", "it", "its", "and", "or", "but", "if", "in", "on",
    "at", "to", "for", "of", "with", "by", "from", "about", "please",
}


def _task_words(task: str) -> set[str]:
    tokens = re.sub(r"[^a-z0-9_\-]", " ", task.lower()).split()
    return {t for t in tokens if t not in _STOP_WORDS and len(t) > 1}


def _infer_categories(task: str) -> list[str]:
    """Return category names likely relevant to the task, ordered by score."""
    tw = _task_words(task)
    scores: dict[str, int] = {}
    for cat, keywords in _TASK_CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in task.lower())
        # word-level bonus
        score += sum(1 for kw in keywords for w in kw.split() if w in tw)
        if score > 0:
            scores[cat] = score
    return sorted(scores, key=lambda c: -scores[c])


def _score_tool(task_words: set[str], tool: ToolDefinition) -> int:
    """Keyword overlap score between task and a tool (name + description)."""
    combined = re.sub(r"[^a-z0-9_\-]", " ", (tool.name + " " + tool.description).lower())
    tool_words = set(combined.split()) - _STOP_WORDS
    return len(task_words & tool_words)


# ── ToolDiscoveryEngine ───────────────────────────────────────────────

class ToolDiscoveryEngine:
    """
    Multi-dimensional tool discovery.

    discover() is the single public method — call it before every agent turn.
    """

    async def discover(
        self,
        user_id: int,
        role: str,
        project_id: str = "",
        agent_id: str = "",
        agent_def: Optional["AgentDefinition"] = None,
        task: str = "",
        environment: str = "all",
        max_tools: int = 20,
        use_cache: bool = True,
        skip_unhealthy: bool = True,
    ) -> list[ToolDefinition]:
        """
        Return the ordered list of tools visible and relevant for this request.

        Parameters
        ----------
        user_id     : caller's user id
        role        : caller's RBAC role
        project_id  : active project scope (empty = no project filter)
        agent_id    : the running agent's id (for per-agent policies)
        agent_def   : loaded AgentDefinition (for category/tool allow/block lists)
        task        : user's natural-language request (for task-aware ranking)
        environment : deployment environment (all | development | production | training)
        max_tools   : hard cap on returned tools
        use_cache   : whether to use the TTL cache
        skip_unhealthy: hide tools with UNHEALTHY status
        """
        from tools.registry import tool_registry
        from tools.permission_engine import tool_permission_engine

        # ── 0. Resolve full user context (department, designation, etc.) ──
        user_ctx = await _load_user_context(user_id)
        department  = user_ctx["department"]
        designation = user_ctx["designation"]

        # ── Cache lookup — key includes department so two users with the same
        #    role but different departments get separate cache entries ─────
        cache_key = discovery_cache.make_key(
            user_id, role, project_id, agent_id, environment, department
        )
        if use_cache and not task:
            # Only use cache when there's no task (task changes ranking)
            cached = discovery_cache.get(cache_key)
            if cached is not None:
                tools = [tool_registry.get(n) for n in cached if tool_registry.get(n)]
                logger.debug(f"[discovery] cache hit: {len(tools)} tools")
                return tools

        # ── 1. Derive agent-level category/tool filters ──────────────
        allowed_cats: list[str] = []
        blocked_cats: list[str] = []
        allowed_tools: list[str] = []
        blocked_tools: list[str] = []
        explicit_platform_tools: list[str] = []
        explicit_mcp_servers: list[str] = []
        max_from_def = max_tools

        if agent_def:
            tc = agent_def.tools_config
            allowed_cats = getattr(tc, "allowed_tool_categories", []) or []
            blocked_cats  = getattr(tc, "blocked_tool_categories", []) or []
            allowed_tools = getattr(tc, "allowed_tools", []) or []
            blocked_tools = getattr(tc, "blocked_tools", []) or []
            explicit_platform_tools = tc.platform_tools or []
            explicit_mcp_servers    = tc.mcp_servers or []
            max_from_def = getattr(tc, "max_tools_per_req", max_tools) or max_tools
            max_tools = min(max_tools, max_from_def)

        # ── 2. Infer relevant categories from task ───────────────────
        task_categories = _infer_categories(task) if task else []
        task_words = _task_words(task) if task else set()

        # ── 3. Collect candidate tools ───────────────────────────────
        all_tools = list(tool_registry._tools.values())
        candidates: list[ToolDefinition] = []

        for t in all_tools:
            # Skip disabled
            if not t.is_enabled:
                continue

            # Skip unhealthy
            if skip_unhealthy and t.health_status == HealthStatus.UNHEALTHY:
                continue

            # Environment filter
            if t.environment not in ("all", environment):
                continue

            # Explicit tool list takes precedence — if agent has a specific list,
            # only those tools (plus MCP) are eligible (unless allowed_tools is empty).
            if explicit_platform_tools and t.tool_type == ToolType.PLATFORM:
                if t.name not in explicit_platform_tools:
                    continue

            # Explicit blocked tools
            if t.name in blocked_tools or t.tool_id in blocked_tools:
                continue

            # Explicit allowed tools (if non-empty, restricts to this set)
            if allowed_tools and t.name not in allowed_tools and t.tool_id not in allowed_tools:
                if not explicit_platform_tools:  # don't double-filter
                    continue

            # Category filters (agent-level)
            cat_val = t.category.value if isinstance(t.category, ToolCategory) else t.category
            if blocked_cats and cat_val in blocked_cats:
                continue
            if allowed_cats and cat_val not in allowed_cats:
                continue

            # Tool-level department restriction — if the tool declares
            # allowed_departments, the user's department must be in that list.
            if t.allowed_departments and department not in t.allowed_departments \
                    and "*" not in t.allowed_departments:
                continue

            # Tool-level project restriction — if the tool declares
            # allowed_projects, the active project must be in that list.
            if t.allowed_projects and project_id not in t.allowed_projects \
                    and "*" not in t.allowed_projects:
                continue

            candidates.append(t)

        # ── 4. Permission filter (role + user + policies) ────────────
        permitted: list[ToolDefinition] = []
        for t in candidates:
            allowed, _ = await tool_permission_engine.check(
                tool_name=t.name,
                user_id=user_id,
                role=role,
                agent_id=agent_id,
                project_id=project_id,
                department=department,
                audit=False,  # bulk check — no audit spam
            )
            if allowed:
                permitted.append(t)

        # ── 5. Task-aware scoring & ranking ──────────────────────────
        if task and permitted:
            def _rank(t: ToolDefinition) -> int:
                score = _score_tool(task_words, t)
                cat_val = t.category.value if isinstance(t.category, ToolCategory) else t.category
                # Bonus for tools in task-inferred categories
                if cat_val in task_categories[:3]:
                    score += 5
                # Explicit platform tools always scored highly
                if explicit_platform_tools and t.name in explicit_platform_tools:
                    score += 10
                # Healthy tools ranked higher than degraded
                if t.health_status == HealthStatus.HEALTHY:
                    score += 2
                return score

            permitted.sort(key=_rank, reverse=True)

        # ── 6. Apply max cap ─────────────────────────────────────────
        result = permitted[:max_tools]

        # ── 7. Cache result (only when no task to avoid stale ranks) ─
        if use_cache and not task:
            discovery_cache.set(cache_key, [t.name for t in result])

        logger.info(
            f"[discovery] user={user_id} role={role} dept='{department}' "
            f"agent={agent_id[:8] if agent_id else '-'} "
            f"task='{task[:60]}' → {len(result)}/{len(all_tools)} tools "
            f"(candidates={len(candidates)}, permitted={len(permitted)})"
        )
        return result

    async def discover_for_task(
        self,
        task: str,
        user_id: int,
        role: str,
        agent_def: Optional["AgentDefinition"] = None,
        max_tools: int = 20,
    ) -> list[ToolDefinition]:
        """Convenience wrapper focused on task-aware discovery."""
        return await self.discover(
            user_id=user_id,
            role=role,
            agent_def=agent_def,
            task=task,
            max_tools=max_tools,
            use_cache=False,
        )

    async def get_mcp_tools_for_agent(
        self,
        agent_def: "AgentDefinition",
        task: str = "",
        max_tools: int = 20,
    ) -> list[dict]:
        """
        Return MCP tool dicts for an agent's configured MCP servers,
        filtered by health and task relevance.

        Per-user tool visibility: when the caller's MCP credentials are
        available (via context vars or NiceGUI session), the tool list is
        fetched fresh from the server with those credentials so the server's
        per-user visibility middleware applies.  Falls back to the global
        DB cache when no user identity is available.
        """
        from mcp.registry import mcp_registry

        mcp_server_ids = agent_def.tools_config.mcp_servers or []
        if not mcp_server_ids:
            return []

        # Resolve the calling user's credentials for per-user visibility.
        # Priority: mcp.credentials context vars → NiceGUI session storage.
        from mcp.credentials import get_mcp_credentials
        ctx_uid, ctx_key, ctx_agent_id = get_mcp_credentials()
        if not ctx_uid or not ctx_key:
            try:
                from nicegui import app as _ng_app
                _s = _ng_app.storage.user
                ctx_uid      = ctx_uid or (_s.get("mcp_user_id", "") or _s.get("username", ""))
                ctx_key      = ctx_key or _s.get("mcp_api_key", "")
                ctx_agent_id = ctx_agent_id or _s.get("mcp_agent_id", "")
            except Exception:
                pass

        # agent_def.mcp_agent_id is the authoritative X-Agent-ID for MCP requests.
        # Context vars and NiceGUI storage are empty at tool-list time (they're set
        # only during actual tool calls), so fall back to the definition itself.
        if not ctx_agent_id and agent_def is not None:
            ctx_agent_id = agent_def.mcp_agent_id or agent_def.agent_id

        _use_per_user = bool(ctx_uid and ctx_key)

        task_words = _task_words(task) if task else set()
        scored: list[tuple[int, dict]] = []

        for server_id in mcp_server_ids:
            if _use_per_user:
                # Per-user fetch: server applies visibility middleware for this user.
                tool_list = await mcp_registry.list_tools_for_user(
                    server_id, ctx_uid, ctx_key, ctx_agent_id
                )
                if not tool_list:
                    # Server not reachable — fall through to global cache.
                    tool_list = await mcp_registry.get_cached_tools(server_id)
            else:
                # No user context: use global cache (no visibility filtering).
                tool_list = await mcp_registry.get_cached_tools(server_id)
                if not tool_list:
                    ok, _ = await mcp_registry.connect(server_id)
                    if ok:
                        tool_list = await mcp_registry.get_cached_tools(server_id)

            cached = tool_list
            if not cached:
                continue

            server_info = await mcp_registry.get_server(server_id)
            server_name = (server_info or {}).get("name", server_id[:8])

            blocked_tools = getattr(agent_def.tools_config, "blocked_tools", []) or []

            for tool_dict in cached:
                tname = tool_dict["name"]
                if tname in blocked_tools:
                    continue

                # Check health via registry (MCP tools are registered with prefix)
                mcp_tool_key = f"mcp_{server_id[:8]}_{tname}"
                from tools.registry import tool_registry
                reg_tool = tool_registry.get(mcp_tool_key) or tool_registry.get(tname)
                if reg_tool and reg_tool.health_status == HealthStatus.UNHEALTHY:
                    continue

                score = 0
                if task_words:
                    desc = tool_dict.get("description", "")
                    combined = re.sub(r"[^a-z0-9_\-]", " ", (tname + " " + desc).lower())
                    tool_wds = set(combined.split()) - _STOP_WORDS
                    score = len(task_words & tool_wds)

                scored.append((score, {
                    **tool_dict,
                    "_server_id": server_id,
                    "_server_name": server_name,
                }))

        scored.sort(key=lambda x: -x[0])
        return [t for _, t in scored[:max_tools]]

    def get_category_summary(self) -> dict[str, int]:
        """Return count of enabled tools per category."""
        from tools.registry import tool_registry
        counts: dict[str, int] = {}
        for t in tool_registry._tools.values():
            if not t.is_enabled:
                continue
            cat = t.category.value if isinstance(t.category, ToolCategory) else t.category
            counts[cat] = counts.get(cat, 0) + 1
        return counts


tool_discovery_engine = ToolDiscoveryEngine()
