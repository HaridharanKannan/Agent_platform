"""
MCP Server Registry: manages connections to multiple MCP servers.
Persists server configs in SQLite, caches tool lists, adapts tools
into the platform's tool registry.
"""

from __future__ import annotations

import json
<<<<<<< HEAD
import time
=======
>>>>>>> origin/main
import uuid
from typing import Optional

from loguru import logger

from database.init_db import get_connection
from mcp.client import MCPClient, MCPTool


class MCPRegistry:
<<<<<<< HEAD
    # Seconds before a per-user list_tools result is re-fetched from the server.
    _USER_TOOLS_TTL = 60

    def __init__(self):
        # Active client sessions keyed by server_id
        self._clients: dict[str, MCPClient] = {}
        # Cache: (server_id, user_id, agent_id) → (timestamp, [tool_dicts])
        self._user_tools_cache: dict[tuple, tuple] = {}
=======
    def __init__(self):
        # Active client sessions keyed by server_id
        self._clients: dict[str, MCPClient] = {}
>>>>>>> origin/main

    # ------------------------------------------------------------------ #
    # CRUD                                                                  #
    # ------------------------------------------------------------------ #

    async def add_server(
        self,
        name: str,
        transport: str,
        url: str = "",
        command: str = "",
        args: list | None = None,
        env: dict | None = None,
        headers: dict | None = None,
        user_id: str = "",
        api_key: str = "",
        created_by: int = 0,
    ) -> str:
        server_id = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO mcp_servers
                   (server_id, name, transport, url, command, args, env, headers, user_id, api_key, created_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    server_id, name, transport, url, command,
                    json.dumps(args or []),
                    json.dumps(env or {}),
                    json.dumps(headers or {}),
                    user_id,
                    api_key,
                    created_by,
                ),
            )
            await db.commit()
        logger.info(f"MCP server registered: {name} ({transport})")
        return server_id

    async def list_servers(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM mcp_servers ORDER BY name"
            )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["args"] = json.loads(d.get("args", "[]"))
            d["env"] = json.loads(d.get("env", "{}"))
            d["headers"] = json.loads(d.get("headers", "{}"))
            d["tools_cache"] = json.loads(d.get("tools_cache", "[]"))
            d["is_connected"] = d["server_id"] in self._clients and \
                                 self._clients[d["server_id"]].is_connected
            result.append(d)
        return result

    async def get_server(self, server_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM mcp_servers WHERE server_id = ?", (server_id,)
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        d["args"] = json.loads(d.get("args", "[]"))
        d["env"] = json.loads(d.get("env", "{}"))
        d["headers"] = json.loads(d.get("headers", "{}"))
        d["tools_cache"] = json.loads(d.get("tools_cache", "[]"))
        return d

    async def delete_server(self, server_id: str) -> None:
        await self.disconnect(server_id)
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM mcp_servers WHERE server_id = ?", (server_id,)
            )
            await db.commit()

    async def update_server(self, server_id: str, **fields) -> None:
        if not fields:
            return
        for key in ("args", "env", "headers"):
            if key in fields and isinstance(fields[key], (list, dict)):
                fields[key] = json.dumps(fields[key])
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [server_id]
        async with get_connection() as db:
            await db.execute(
                f"UPDATE mcp_servers SET {set_clause}, updated_at = datetime('now') WHERE server_id = ?",
                values,
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # Connection management                                                 #
    # ------------------------------------------------------------------ #

    async def connect(self, server_id: str) -> tuple[bool, str]:
        """Returns (success, error_message). error_message is '' on success."""
        server = await self.get_server(server_id)
        if not server:
            return False, f"Server '{server_id}' not found in registry."

        client = MCPClient(server)
        try:
            ok = await client.connect()
        except Exception as exc:
            return False, str(exc)

        if ok:
            self._clients[server_id] = client
            tools = await client.list_tools()
            await self._cache_tools(server_id, tools)
            self._register_tools_in_platform(server_id, server["name"], tools)
            return True, ""
        return False, "Handshake failed — check that the server is running and the URL/command is correct."

    async def disconnect(self, server_id: str) -> None:
        client = self._clients.pop(server_id, None)
        if client:
            await client.disconnect()
<<<<<<< HEAD
        # Invalidate per-user cache so next connect gets a fresh tool list
        stale = [k for k in self._user_tools_cache if k[0] == server_id]
        for k in stale:
            del self._user_tools_cache[k]
=======
>>>>>>> origin/main

    async def reconnect(self, server_id: str) -> tuple[bool, str]:
        await self.disconnect(server_id)
        return await self.connect(server_id)

    def get_client(self, server_id: str) -> Optional[MCPClient]:
        return self._clients.get(server_id)

    # ------------------------------------------------------------------ #
    # Tool discovery and registration                                       #
    # ------------------------------------------------------------------ #

    async def refresh_tools(self, server_id: str) -> list[MCPTool]:
        client = self._clients.get(server_id)
        if not client:
            logger.warning(f"MCP server not connected: {server_id}")
            return []
        tools = await client.list_tools()
        await self._cache_tools(server_id, tools)
        server = await self.get_server(server_id)
        self._register_tools_in_platform(server_id, server["name"], tools)
        return tools

    async def get_cached_tools(self, server_id: str) -> list[dict]:
        server = await self.get_server(server_id)
        return server.get("tools_cache", []) if server else []

<<<<<<< HEAD
    async def list_tools_for_user(
        self, server_id: str, user_id: str, api_key: str, agent_id: str = ""
    ) -> list[dict]:
        """Return the tool list as seen by a specific user.

        Sends ``tools/list`` to the MCP server with user credentials so the
        server's per-user visibility middleware filters the response.
        Falls back to the global DB cache on connection error.

        This call is lightweight (one HTTP round-trip) and does NOT update
        the shared client session state or the global tool cache.
        """
        # Return the in-memory cache if it's still fresh (avoids a live round-trip
        # on every agent run when tool visibility doesn't change between calls).
        _cache_key = (server_id, user_id, agent_id)
        _cached = self._user_tools_cache.get(_cache_key)
        if _cached:
            _ts, _tools = _cached
            if time.monotonic() - _ts < self._USER_TOOLS_TTL:
                logger.debug(
                    f"list_tools_for_user [{server_id[:8]}] uid={user_id!r} → "
                    f"{len(_tools)} tools (cache hit, {self._USER_TOOLS_TTL}s TTL)"
                )
                return _tools

        client = self._clients.get(server_id)
        if not client:
            ok, _ = await self.connect(server_id)
            if not ok:
                return await self.get_cached_tools(server_id)
            client = self._clients.get(server_id)
        if not client:
            return await self.get_cached_tools(server_id)

        creds: dict = {"user_id": user_id, "api_key": api_key}
        if agent_id:
            creds["agent_id"] = agent_id

        try:
            tools = await client.list_tools(creds=creds)
            tool_dicts = [t.to_dict() for t in tools]
            self._user_tools_cache[_cache_key] = (time.monotonic(), tool_dicts)
            logger.debug(
                f"list_tools_for_user [{server_id[:8]}] uid={user_id!r} "
                f"agent_id={agent_id!r} → {len(tool_dicts)} tools (live)"
            )
            return tool_dicts
        except Exception as exc:
            logger.warning(
                f"list_tools_for_user [{server_id[:8]}] failed ({exc}); "
                "falling back to global cache"
            )
            return await self.get_cached_tools(server_id)

=======
>>>>>>> origin/main
    async def _cache_tools(self, server_id: str, tools: list[MCPTool]) -> None:
        cache = [t.to_dict() for t in tools]
        async with get_connection() as db:
            await db.execute(
                "UPDATE mcp_servers SET tools_cache = ?, updated_at = datetime('now') WHERE server_id = ?",
                (json.dumps(cache), server_id),
            )
            await db.commit()

    def _register_tools_in_platform(
        self, server_id: str, server_name: str, tools: list[MCPTool]
    ) -> None:
        from tools.registry import tool_registry

        for tool in tools:
            tool_name = f"mcp_{server_id[:8]}_{tool.name}"

            # Detect whether this tool expects auth credentials as arguments.
            # If so, the handler injects the real user credentials and overwrites
            # whatever the LLM passed (the LLM doesn't know the actual keys).
            _schema_props = tool.input_schema.get("properties", {})
            _injects_uid = "user_id" in _schema_props
            _injects_key = "api_key" in _schema_props

            def make_handler(sid=server_id, tname=tool.name,
                             inject_uid=_injects_uid, inject_key=_injects_key):
                async def handler(**kwargs):
                    client = self._clients.get(sid)
                    if not client:
                        return f"[Error: MCP server {sid} not connected]"

                    # ── Resolve the calling user's MCP credentials ──────────
                    # Priority: mcp.credentials context var → NiceGUI session
                    # storage → DB lookup by session user_id
                    from mcp.credentials import get_mcp_credentials as _get_ctx
<<<<<<< HEAD
                    ctx_uid, ctx_key, _ = _get_ctx()
=======
                    ctx_uid, ctx_key = _get_ctx()
>>>>>>> origin/main

                    resolved_uid = ctx_uid or ""
                    resolved_key = ctx_key or ""

                    if not resolved_uid or not resolved_key:
                        try:
                            from nicegui import app as _ng_app
                            _stor = _ng_app.storage.user
                            resolved_uid = resolved_uid or (
                                _stor.get("mcp_user_id", "") or _stor.get("username", "")
                            )
                            resolved_key = resolved_key or _stor.get("mcp_api_key", "")
                            # If key still missing, do a DB lookup once
                            if not resolved_key:
                                db_uid = _stor.get("user_id", 0)
                                if db_uid:
                                    from auth.auth import auth_manager
                                    _c = await auth_manager.get_mcp_credentials(db_uid)
                                    resolved_uid = resolved_uid or _c.get("user_id", "")
                                    resolved_key = resolved_key or _c.get("mcp_api_key", "")
                        except Exception:
                            pass

                    # Build creds dict for HTTP headers (always set when user known)
                    creds: dict | None = None
                    if resolved_uid:
                        creds = {"user_id": resolved_uid, "api_key": resolved_key}

                    # ── Overwrite any auth kwargs the LLM supplied ──────────
                    # The LLM doesn't know the user's real credentials and would
                    # pass stale/placeholder values from tool descriptions.
                    logger.info(
                        f"MCP handler [{tname}]: inject_uid={inject_uid} inject_key={inject_key} "
                        f"resolved_uid={resolved_uid!r} resolved_key={resolved_key[:8]!r} "
                        f"kwarg_uid={kwargs.get('user_id','<none>')!r}"
                    )
                    if inject_uid and resolved_uid:
                        kwargs["user_id"] = resolved_uid
                    if inject_key and resolved_key:
                        kwargs["api_key"] = resolved_key

                    return await client.call_tool(tname, kwargs, creds=creds)
                return handler

            handler_coro = make_handler()

            tool_registry.register(
                name=tool_name,
                description=f"[MCP:{server_name}] {tool.description}",
                permission="tools:mcp:execute",
                handler=handler_coro,
                metadata={"mcp_server_id": server_id, "mcp_tool_name": tool.name},
            )

    # ------------------------------------------------------------------ #
    # Tool invocation                                                       #
    # ------------------------------------------------------------------ #

    async def call_tool(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict,
        caller_user_id: int = 0,
    ) -> str:
        # Resolve caller identity through three fallback tiers so every code
        # path gets per-user credentials regardless of how it was invoked.
        if not caller_user_id:
            from auth.context import current_user_id as _cv
            caller_user_id = _cv.get()
        if not caller_user_id:
            try:
                from nicegui import app as _nicegui_app
                caller_user_id = _nicegui_app.storage.user.get("user_id", 0)
            except Exception:
                pass

        client = self._clients.get(server_id)
        if not client:
            # connect() returns (success: bool, error: str) — unpack properly
            ok, err = await self.connect(server_id)
            if not ok:
                return f"[Error: MCP server '{server_id}' not available: {err}]"
            client = self._clients.get(server_id)
            if not client:
                return f"[Error: MCP server '{server_id}' failed to connect]"

        # Use the calling user's own MCP credentials so the MCP server sees the
        # correct identity rather than shared server-config placeholders.
        # Always set creds when we have a known user — even if api_key is empty —
        # so _build_headers treats it as authoritative and never falls through to
        # stale placeholder values stored in the server config (e.g. "API_KEY").
        creds: dict | None = None
        if caller_user_id:
            from auth.auth import auth_manager
            user_creds = await auth_manager.get_mcp_credentials(caller_user_id)
            if user_creds.get("user_id"):
                creds = {
                    "user_id": user_creds["user_id"],
                    "api_key": user_creds.get("mcp_api_key", ""),
                }

        return await client.call_tool(tool_name, arguments, creds=creds)

    async def call_tool_by_platform_name(
        self, platform_tool_name: str, arguments: dict, caller_user_id: int = 0
    ) -> str:
        """
        Resolve a platform tool name like 'mcp_<id8>_<tool>' back to an MCP call.
        """
        from tools.registry import tool_registry
        tool_def = tool_registry.get(platform_tool_name)
        if not tool_def:
            return f"[Error: tool {platform_tool_name} not found]"
        meta = tool_def.metadata
        server_id_prefix = meta.get("mcp_server_id", "")
        tool_name = meta.get("mcp_tool_name", "")
        # Fall back to ContextVar if no explicit user_id given
        if not caller_user_id:
            from auth.context import current_user_id
            caller_user_id = current_user_id.get()
        for sid in self._clients:
            if sid.startswith(server_id_prefix):
                return await self.call_tool(sid, tool_name, arguments, caller_user_id=caller_user_id)
        return f"[Error: MCP server not connected]"

    # ------------------------------------------------------------------ #
    # Startup: reconnect previously saved servers                           #
    # ------------------------------------------------------------------ #

    async def auto_connect_all(self) -> None:
        servers = await self.list_servers()
        for s in servers:
            if s["is_active"]:
                logger.info(f"Auto-connecting MCP: {s['name']}")
                ok, err = await self.connect(s["server_id"])
                if not ok:
                    logger.warning(f"MCP auto-connect failed for '{s['name']}': {err}")


mcp_registry = MCPRegistry()
