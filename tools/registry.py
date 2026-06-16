<<<<<<< HEAD
"""
Unified Tool Registry — central catalog for ALL tool types.

Every executable capability (platform, MCP, workflow, plugin, custom)
is registered here. The registry drives discovery, permission checks,
health tracking, and lazy-loading decisions.

Backward-compatible: existing register() callers need zero changes.
"""
=======
"""Central tool registry with permission-aware dispatch."""
>>>>>>> origin/main

from __future__ import annotations

import inspect
<<<<<<< HEAD
import json
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional
=======
from typing import Any, Callable, Optional
from dataclasses import dataclass, field
>>>>>>> origin/main

from loguru import logger
from auth.permissions import permission_manager


<<<<<<< HEAD
# ── Type map for Ollama/OpenAI JSON Schema generation ────────────────

=======
# Map Python annotation → JSON Schema type string
>>>>>>> origin/main
_TYPE_MAP = {
    str: "string", int: "integer", float: "number",
    bool: "boolean", list: "array", dict: "object",
}


<<<<<<< HEAD
# ── Enums ─────────────────────────────────────────────────────────────

class ToolType(str, Enum):
    PLATFORM       = "PLATFORM"
    MCP            = "MCP"
    WORKFLOW       = "WORKFLOW"
    AGENT_INTERNAL = "AGENT_INTERNAL"
    PLUGIN         = "PLUGIN"
    CUSTOM         = "CUSTOM"


class ToolCategory(str, Enum):
    CAE            = "CAE"
    DATA           = "DATA"
    KNOWLEDGE      = "KNOWLEDGE"
    WORKFLOW       = "WORKFLOW"
    FILES          = "FILES"
    COMMUNICATION  = "COMMUNICATION"
    ADMINISTRATION = "ADMINISTRATION"
    DEPLOYMENT     = "DEPLOYMENT"
    GENERAL        = "GENERAL"


class HealthStatus(str, Enum):
    HEALTHY   = "healthy"
    DEGRADED  = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN   = "unknown"


# ── ToolDefinition dataclass ──────────────────────────────────────────

=======
>>>>>>> origin/main
@dataclass
class ToolDefinition:
    name: str
    description: str
    permission: str
<<<<<<< HEAD
    handler: Optional[Callable] = None
    requires_approval: bool = False
    metadata: dict = field(default_factory=dict)

    # Extended fields (new — all optional with safe defaults)
    tool_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    tool_type: ToolType = ToolType.PLATFORM
    category: ToolCategory = ToolCategory.GENERAL
    source: str = ""
    owner: str = "system"
    version: str = "1.0.0"
    environment: str = "all"
    tags: list = field(default_factory=list)
    is_enabled: bool = True
    allowed_roles: list = field(default_factory=list)
    allowed_agents: list = field(default_factory=list)
    allowed_projects: list = field(default_factory=list)
    allowed_departments: list = field(default_factory=list)

    # Runtime health (managed by ToolHealthEngine)
    health_status: HealthStatus = HealthStatus.UNKNOWN
    avg_latency_ms: float = 0.0
    success_rate: float = 1.0
    last_used: Optional[str] = None

    def to_ollama_schema(self) -> dict:
        """Return an OpenAI-compatible function schema for Ollama tool calling."""
        if self.handler is None:
            # MCP / virtual tools store schema in metadata["input_schema"]
            input_schema = self.metadata.get("input_schema", {})
            return {
                "type": "function",
                "function": {
                    "name": self.name,
                    "description": self.description,
                    "parameters": input_schema or {
                        "type": "object", "properties": {}, "required": [],
                    },
                },
            }

=======
    handler: Callable
    requires_approval: bool = False
    metadata: dict = field(default_factory=dict)

    def to_ollama_schema(self) -> dict:
        """Return an OpenAI-compatible function schema for Ollama tool calling."""
>>>>>>> origin/main
        sig = inspect.signature(self.handler)
        properties: dict = {}
        required: list[str] = []

        for pname, param in sig.parameters.items():
<<<<<<< HEAD
            # Skip *args and **kwargs — they are catch-all collectors, not tool parameters
            if param.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue
            ann = param.annotation
            json_type = _TYPE_MAP.get(ann, "string")
            if hasattr(ann, "__args__") and type(None) in ann.__args__:
                inner = [a for a in ann.__args__ if a is not type(None)]
                json_type = _TYPE_MAP.get(inner[0], "string") if inner else "string"
=======
            ann = param.annotation
            json_type = _TYPE_MAP.get(ann, "string")
            # Optional[X] → unwrap to X
            if hasattr(ann, "__args__") and type(None) in ann.__args__:
                inner = [a for a in ann.__args__ if a is not type(None)]
                json_type = _TYPE_MAP.get(inner[0], "string") if inner else "string"

>>>>>>> origin/main
            properties[pname] = {
                "type": json_type,
                "description": self.metadata.get(f"param_{pname}", pname),
            }
            if param.default is inspect.Parameter.empty:
                required.append(pname)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }

<<<<<<< HEAD
    def to_catalog_dict(self) -> dict:
        """Return dict suitable for inserting into unified_tool_catalog."""
        return {
            "tool_id": self.tool_id,
            "name": self.name,
            "description": self.description,
            "tool_type": self.tool_type.value if isinstance(self.tool_type, ToolType) else self.tool_type,
            "category": self.category.value if isinstance(self.category, ToolCategory) else self.category,
            "source": self.source,
            "owner": self.owner,
            "version": self.version,
            "required_permission": self.permission,
            "input_schema": json.dumps(self.metadata.get("input_schema", {})),
            "allowed_roles": json.dumps(self.allowed_roles),
            "allowed_agents": json.dumps(self.allowed_agents),
            "allowed_projects": json.dumps(self.allowed_projects),
            "allowed_departments": json.dumps(self.allowed_departments),
            "is_enabled": 1 if self.is_enabled else 0,
            "requires_approval": 1 if self.requires_approval else 0,
            "environment": self.environment,
            "tags": json.dumps(self.tags),
            "metadata": json.dumps({k: v for k, v in self.metadata.items() if k != "input_schema"}),
        }


# ── ToolRegistry ──────────────────────────────────────────────────────

class ToolRegistry:
    """
    Central in-memory registry with optional DB persistence.

    All existing callers use register(name, description, permission, handler, ...)
    which continues to work unchanged. New callers can additionally supply
    tool_type, category, source, owner, tags, environment, etc.
    """

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    # ── Registration ─────────────────────────────────────────────────

=======

class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}

>>>>>>> origin/main
    def register(
        self,
        name: str,
        description: str,
        permission: str,
<<<<<<< HEAD
        handler: Optional[Callable] = None,
        requires_approval: bool = False,
        metadata: Optional[dict] = None,
        *,
        # Extended params (all optional)
        tool_type: ToolType = ToolType.PLATFORM,
        category: ToolCategory = ToolCategory.GENERAL,
        source: str = "",
        owner: str = "system",
        version: str = "1.0.0",
        environment: str = "all",
        tags: Optional[list] = None,
        tool_id: Optional[str] = None,
        allowed_roles: Optional[list] = None,
        allowed_agents: Optional[list] = None,
        allowed_projects: Optional[list] = None,
        allowed_departments: Optional[list] = None,
    ) -> ToolDefinition:
        tdef = ToolDefinition(
=======
        handler: Callable,
        requires_approval: bool = False,
        metadata: Optional[dict] = None,
    ) -> None:
        self._tools[name] = ToolDefinition(
>>>>>>> origin/main
            name=name,
            description=description,
            permission=permission,
            handler=handler,
            requires_approval=requires_approval,
            metadata=metadata or {},
<<<<<<< HEAD
            tool_id=tool_id or str(uuid.uuid4()),
            tool_type=tool_type,
            category=category,
            source=source,
            owner=owner,
            version=version,
            environment=environment,
            tags=tags or [],
            allowed_roles=allowed_roles or [],
            allowed_agents=allowed_agents or [],
            allowed_projects=allowed_projects or [],
            allowed_departments=allowed_departments or [],
        )
        self._tools[name] = tdef
        logger.debug(f"Tool registered: {name} [{category.value if isinstance(category, ToolCategory) else category}]")
        return tdef

    def register_virtual(
        self,
        name: str,
        description: str,
        input_schema: dict,
        permission: str = "tools:use",
        *,
        tool_type: ToolType = ToolType.MCP,
        category: ToolCategory = ToolCategory.GENERAL,
        source: str = "",
        owner: str = "system",
        tool_id: Optional[str] = None,
        tags: Optional[list] = None,
        allowed_agents: Optional[list] = None,
    ) -> ToolDefinition:
        """Register a tool with no Python handler (e.g. MCP tools)."""
        return self.register(
            name=name,
            description=description,
            permission=permission,
            handler=None,
            metadata={"input_schema": input_schema},
            tool_type=tool_type,
            category=category,
            source=source,
            owner=owner,
            tool_id=tool_id,
            tags=tags or [],
            allowed_agents=allowed_agents or [],
        )

    # ── Lookup ───────────────────────────────────────────────────────
=======
        )
        logger.debug(f"Tool registered: {name}")
>>>>>>> origin/main

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

<<<<<<< HEAD
    def get_by_id(self, tool_id: str) -> Optional[ToolDefinition]:
        for t in self._tools.values():
            if t.tool_id == tool_id:
                return t
        return None

    # ── Listing / filtering ──────────────────────────────────────────

    def list_tools(
        self,
        role: Optional[str] = None,
        category: Optional[str] = None,
        tool_type: Optional[str] = None,
        enabled_only: bool = True,
        healthy_only: bool = False,
    ) -> list[dict]:
        result = []
        for t in self._tools.values():
            if enabled_only and not t.is_enabled:
                continue
            if healthy_only and t.health_status == HealthStatus.UNHEALTHY:
                continue
            if category and t.category.value != category:
                continue
            if tool_type and t.tool_type.value != tool_type:
                continue
=======
    def list_tools(self, role: Optional[str] = None) -> list[dict]:
        result = []
        for t in self._tools.values():
>>>>>>> origin/main
            if role and not permission_manager.has_permission(role, t.permission):
                continue
            result.append({
                "name": t.name,
                "description": t.description,
                "permission": t.permission,
                "requires_approval": t.requires_approval,
<<<<<<< HEAD
                "category": t.category.value if isinstance(t.category, ToolCategory) else t.category,
                "tool_type": t.tool_type.value if isinstance(t.tool_type, ToolType) else t.tool_type,
                "health_status": t.health_status.value if isinstance(t.health_status, HealthStatus) else t.health_status,
                "avg_latency_ms": t.avg_latency_ms,
                "success_rate": t.success_rate,
                "is_enabled": t.is_enabled,
                "tags": t.tags,
            })
        return result

    def list_by_category(self, category: str) -> list[ToolDefinition]:
        return [
            t for t in self._tools.values()
            if t.is_enabled and (
                t.category.value == category if isinstance(t.category, ToolCategory) else t.category == category
            )
        ]

    def all_names(self) -> list[str]:
        return list(self._tools.keys())

    # ── Permission checks ────────────────────────────────────────────

    def can_use(self, role: str, tool_name: str) -> bool:
        tool = self.get(tool_name)
        if not tool or not tool.is_enabled:
            return False
        if tool.health_status == HealthStatus.UNHEALTHY:
=======
            })
        return result

    def can_use(self, role: str, tool_name: str) -> bool:
        tool = self.get(tool_name)
        if not tool:
>>>>>>> origin/main
            return False
        return permission_manager.has_permission(role, tool.permission)

    def needs_approval(self, tool_name: str) -> bool:
        tool = self.get(tool_name)
        if not tool:
            return False
        return tool.requires_approval or permission_manager.requires_approval(tool.permission)

<<<<<<< HEAD
    # ── Execution ────────────────────────────────────────────────────

=======
>>>>>>> origin/main
    async def execute(
        self,
        name: str,
        role: str,
        arguments: dict,
<<<<<<< HEAD
        record_health: bool = True,
=======
>>>>>>> origin/main
    ) -> dict:
        tool = self.get(name)
        if not tool:
            return {"error": f"Tool '{name}' not found.", "success": False}
<<<<<<< HEAD
        if not tool.is_enabled:
            return {"error": f"Tool '{name}' is disabled.", "success": False}
        if not self.can_use(role, name):
            return {"error": f"Permission denied for tool '{name}'.", "success": False}
        if tool.handler is None:
            return {"error": f"Tool '{name}' has no handler (virtual tool).", "success": False}

        start = time.monotonic()
        try:
            result = await tool.handler(**arguments)
            latency_ms = (time.monotonic() - start) * 1000
            if record_health:
                from tools.health_engine import tool_health_engine
                await tool_health_engine.record_execution(tool.tool_id, success=True, latency_ms=latency_ms)
            return {"result": result, "success": True}
        except Exception as e:
            latency_ms = (time.monotonic() - start) * 1000
            logger.error(f"Tool '{name}' execution error: {e}")
            if record_health:
                from tools.health_engine import tool_health_engine
                await tool_health_engine.record_execution(tool.tool_id, success=False, latency_ms=latency_ms)
            return {"error": str(e), "success": False}

    # ── Health updates (called by ToolHealthEngine) ──────────────────

    def update_health(
        self,
        tool_id: str,
        health_status: HealthStatus,
        avg_latency_ms: float,
        success_rate: float,
    ) -> None:
        tdef = self.get_by_id(tool_id)
        if tdef:
            tdef.health_status = health_status
            tdef.avg_latency_ms = avg_latency_ms
            tdef.success_rate = success_rate

    def set_enabled(self, name: str, enabled: bool) -> bool:
        tool = self.get(name)
        if not tool:
            return False
        tool.is_enabled = enabled
        return True

    # ── DB sync ──────────────────────────────────────────────────────

    async def sync_to_db(self) -> None:
        """Upsert all registered tools into unified_tool_catalog."""
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                for t in self._tools.values():
                    d = t.to_catalog_dict()
                    await db.execute(
                        """INSERT INTO unified_tool_catalog
                           (tool_id, name, description, tool_type, category, source, owner,
                            version, required_permission, input_schema, allowed_roles,
                            allowed_agents, allowed_projects, allowed_departments,
                            is_enabled, requires_approval, environment, tags, metadata)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                           ON CONFLICT(tool_id) DO UPDATE SET
                             name=excluded.name,
                             description=excluded.description,
                             tool_type=excluded.tool_type,
                             category=excluded.category,
                             is_enabled=excluded.is_enabled,
                             updated_at=datetime('now')""",
                        (
                            d["tool_id"], d["name"], d["description"],
                            d["tool_type"], d["category"], d["source"], d["owner"],
                            d["version"], d["required_permission"], d["input_schema"],
                            d["allowed_roles"], d["allowed_agents"], d["allowed_projects"],
                            d["allowed_departments"], d["is_enabled"], d["requires_approval"],
                            d["environment"], d["tags"], d["metadata"],
                        ),
                    )
                await db.commit()
            logger.info(f"Tool catalog synced: {len(self._tools)} tools")
        except Exception as e:
            logger.warning(f"Tool catalog DB sync failed: {e}")

    async def load_overrides_from_db(self) -> None:
        """Apply is_enabled overrides from DB (admin may have disabled a tool)."""
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT tool_id, is_enabled FROM unified_tool_catalog"
                )
                rows = await cur.fetchall()
            for row in rows:
                tdef = self.get_by_id(row["tool_id"])
                if tdef:
                    tdef.is_enabled = bool(row["is_enabled"])
        except Exception as e:
            logger.warning(f"Tool catalog override load failed: {e}")

=======

        if not self.can_use(role, name):
            return {"error": f"Permission denied for tool '{name}'.", "success": False}

        try:
            result = await tool.handler(**arguments)
            return {"result": result, "success": True}
        except Exception as e:
            logger.error(f"Tool '{name}' execution error: {e}")
            return {"error": str(e), "success": False}

>>>>>>> origin/main

tool_registry = ToolRegistry()
