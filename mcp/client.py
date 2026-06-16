"""
MCP (Model Context Protocol) client.
Supports HTTP/Streamable-HTTP (POST /mcp) and stdio transports.

HTTP Streamable transport notes
--------------------------------
• Every request must include: Accept: application/json, text/event-stream
• Responses may come back as plain JSON (Content-Type: application/json)
  OR as a Server-Sent Events stream (Content-Type: text/event-stream).
• Both formats must be handled.
• Auth headers (x-user-id, x-api-key, Authorization: Bearer …) are passed
  via the server's `headers` config dict.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Optional

import httpx
from loguru import logger


class MCPTool:
    def __init__(self, name: str, description: str, input_schema: dict):
        self.name = name
        self.description = description
        self.input_schema = input_schema

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "MCPTool":
        return cls(
            name=d.get("name", ""),
            description=d.get("description", ""),
            input_schema=d.get("inputSchema", d.get("input_schema", {})),
        )


class MCPClient:
    def __init__(self, config: dict):
        self.config = config
        self.transport = config.get("transport", "http")
        self._req_id = 0
        self._initialized = False
        self._tools: list[MCPTool] = []
        self._session_id: Optional[str] = None  # Mcp-Session-Id from server (Streamable HTTP)
        # Per-chat-session app-level session pool.
        # Key: "uid:chat_session_id"  →  Value: ANSA session_id (MCP transport ID)
        # Lets multiple platform sessions run in parallel, each with its own
        # ANSA session, while the single MCPClient/transport connection is shared.
        self._session_pool: dict[str, str] = {}
        self._session_owners: dict[str, str] = {}  # session_key → uid (for limit counting)
        # stdio state
        self._proc: Optional[asyncio.subprocess.Process] = None
        self._read_lock = asyncio.Lock()

    # ------------------------------------------------------------------ #
    # Connection lifecycle                                                  #
    # ------------------------------------------------------------------ #

    async def connect(self) -> bool:
        try:
            if self.transport == "stdio":
                await self._start_stdio()
            result = await self._rpc("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "clientInfo": {"name": "agent-platform", "version": "1.0"},
            })
            if result is not None:
                await self._notify("notifications/initialized", {})
                self._initialized = True
                logger.info(
                    f"MCP connected: {self.config.get('name')} ({self.transport})"
                )
                return True
        except Exception as e:
            logger.error(f"MCP connect failed [{self.config.get('name')}]: {e}")
        return False

    async def disconnect(self) -> None:
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None
        self._initialized = False
        self._session_id = None
        self._session_pool.clear()
        self._session_owners.clear()

    # ------------------------------------------------------------------ #
    # Tools                                                                 #
    # ------------------------------------------------------------------ #

<<<<<<< HEAD
    async def list_tools(self, creds: dict | None = None) -> list[MCPTool]:
        """Fetch the tool list from the MCP server.

        Pass ``creds`` to request the list as a specific user — the server's
        per-user visibility middleware will filter it accordingly.  When creds
        is None the request uses the server config or context-var credentials
        (admin / service account) and the full unfiltered list is returned.

        Passing creds does NOT update self._session_id or self._tools so the
        shared client state is not affected by per-user probe calls.
        """
        try:
            # If the HTTP session was lost (e.g. server restart cleared all sessions),
            # re-initialize before calling tools/list so Mcp-Session-Id is present.
            if self.transport != "stdio" and not self._session_id:
                logger.debug(
                    f"MCP [{self.config.get('name')}] session lost — re-initializing before list_tools"
                )
                await self.connect()
            result = await self._rpc("tools/list", {}, creds=creds)
            raw_tools = result.get("tools", []) if result else []
            tools = [MCPTool.from_dict(t) for t in raw_tools]
            if creds is None:
                # Only update shared state for the "global" (no-creds) call
                self._tools = tools
            return tools
=======
    async def list_tools(self) -> list[MCPTool]:
        try:
            result = await self._rpc("tools/list", {})
            raw_tools = result.get("tools", []) if result else []
            self._tools = [MCPTool.from_dict(t) for t in raw_tools]
            return self._tools
>>>>>>> origin/main
        except Exception as e:
            logger.error(f"MCP list_tools error: {e}")
            return []

    async def call_tool(
        self, name: str, arguments: dict, creds: dict | None = None
    ) -> Any:
        try:
            _needs_auth    = "user_id" in arguments or "api_key" in arguments
            _needs_session = "session_id" in arguments

            if _needs_auth or _needs_session:
                from mcp.credentials import get_mcp_credentials
<<<<<<< HEAD
                ctx_uid, ctx_key, _ = get_mcp_credentials()
=======
                ctx_uid, ctx_key = get_mcp_credentials()
>>>>>>> origin/main
                _uid = ctx_uid or (creds or {}).get("user_id", "")
                _key = ctx_key or (creds or {}).get("api_key", "")
                if not _uid or not _key:
                    try:
                        from nicegui import app as _ng_app
                        _s = _ng_app.storage.user
                        _uid = _uid or (_s.get("mcp_user_id", "") or _s.get("username", ""))
                        _key = _key or _s.get("mcp_api_key", "")
                    except Exception:
                        pass

                arguments = dict(arguments)

                if _needs_auth and _uid:
                    if "user_id" in arguments:
                        arguments["user_id"] = _uid.strip().strip("\"'")
                    if _key:
                        arguments["api_key"] = _key.strip().strip("\"'")
                    logger.info(
                        f"MCP [{self.config.get('name')}] arg-inject [{name}]: "
                        f"uid={_uid!r} key={_key[:8]!r}"
                    )

                if _needs_session:
                    _init_tool = self._get_session_init_tool()
                    if name != _init_tool:
                        # Build a per-chat-session key so parallel agent runs
                        # each get their own ANSA session.
                        _chat_sid = ""
                        _max_sessions = 3
                        try:
                            from nicegui import app as _ng_app
                            # Prefer per-thread ID (set by parallel session UI);
                            # fall back to login session_id for single-session mode.
                            _chat_sid = (
                                _ng_app.storage.user.get("chat_thread_id", "")
                                or _ng_app.storage.user.get("session_id", "")
                            )
                            _user_id_int = _ng_app.storage.user.get("user_id", 0)
                            if _user_id_int:
                                from auth.rbac import rbac_engine
                                _quota = await rbac_engine.get_quota(_user_id_int)
                                _max_sessions = _quota.get("max_concurrent_sessions", 3)
                        except Exception:
                            pass
                        _session_key = f"{_uid}:{_chat_sid}" if _chat_sid else _uid

                        sid = await self._ensure_session(
                            _uid, _key, creds, _session_key, _max_sessions
                        )
                        if sid:
                            arguments["session_id"] = sid
                            logger.info(
                                f"MCP [{self.config.get('name')}] session-inject [{name}]: "
                                f"key={_session_key!r} sid={sid!r}"
                            )

                    # When the quit tool is called, remove the session from pool
                    elif name == self._get_session_quit_tool():
                        _chat_sid = ""
                        try:
                            from nicegui import app as _ng_app
                            _chat_sid = (
                                _ng_app.storage.user.get("chat_thread_id", "")
                                or _ng_app.storage.user.get("session_id", "")
                            )
                        except Exception:
                            pass
                        _session_key = f"{_uid}:{_chat_sid}" if _chat_sid else _uid
                        self._session_pool.pop(_session_key, None)
                        self._session_owners.pop(_session_key, None)

            _t0 = time.monotonic()
            _success = True
            _err_msg = ""
            try:
                result = await self._rpc("tools/call", {
                    "name": name,
                    "arguments": arguments,
                }, creds=creds)
            except Exception as _rpc_exc:
                _success = False
                _err_msg = str(_rpc_exc)
                raise
            finally:
                try:
                    from monitoring.tracker import mcp_tracker
                    await mcp_tracker.record(
                        server_name=self.config.get("name", "unknown"),
                        tool_name=name,
                        execution_time_ms=int((time.monotonic() - _t0) * 1000),
                        success=_success,
                        error_message=_err_msg,
                    )
                except Exception:
                    pass

            if result is None:
                return "[No response]"
            content = result.get("content", [])
            if isinstance(content, list):
                parts = [
                    item.get("text", "")
                    for item in content
                    if item.get("type") == "text"
                ]
<<<<<<< HEAD
                text = "\n".join(parts) if parts else str(result)
            else:
                text = str(content)
            # Surface MCP-level tool errors (isError:true set by FastMCP when tool raises).
            if result.get("isError"):
                return f"[Tool Error] {text}"
            return text
        except Exception as e:
            _emsg = str(e).lower()
            if "session" in _emsg and any(w in _emsg for w in ("not found", "missing", "invalid", "expired")):
                # Server has lost or invalidated our HTTP session (e.g. restart).
                # Clear the stale session ID so the next list_tools / connect()
                # call re-initializes rather than sending a dead session header.
                logger.warning(
                    f"MCP [{self.config.get('name')}] session error on [{name}] — "
                    f"clearing stale session ID for re-init: {e}"
                )
                self._session_id = None
                self._session_pool.clear()
                self._session_owners.clear()
=======
                return "\n".join(parts) if parts else str(result)
            return str(content)
        except Exception as e:
>>>>>>> origin/main
            logger.error(f"MCP call_tool [{name}] error: {e}")
            return f"[Error: {e}]"

    # ------------------------------------------------------------------ #
    # Session auto-management                                               #
    # ------------------------------------------------------------------ #

    def _get_session_init_tool(self) -> str:
        """Return the name of this server's session-creation tool, or ''."""
        explicit = self.config.get("session_init_tool", "")
        if explicit:
            return explicit
        for t in self._tools:
            if "_session_new" in t.name.lower() or t.name.lower() == "session_new":
                return t.name
        return ""

    def _get_session_quit_tool(self) -> str:
        """Return the name of this server's session-quit tool, or ''."""
        explicit = self.config.get("session_quit_tool", "")
        if explicit:
            return explicit
        for t in self._tools:
            if "_session_quit" in t.name.lower() or t.name.lower() == "session_quit":
                return t.name
        return ""

    async def _ensure_session(
        self, uid: str, key: str, creds: dict | None,
        session_key: str = "", max_sessions: int = 3
    ) -> str:
        """Return the ANSA session_id for this chat session, creating one if needed.

        Each platform chat session gets its own ANSA session, keyed by
        ``session_key`` (uid:chat_session_id).  Admin-configured
        ``max_concurrent_sessions`` caps how many a single user may hold.
        """
        if not self._session_id:
            return ""

        # Return cached session for this exact chat session
        if session_key in self._session_pool:
            return self._session_pool[session_key]

        init_tool = self._get_session_init_tool()
        if not init_tool:
            return self._session_id

        # Enforce per-user session limit
        active_for_user = sum(1 for u in self._session_owners.values() if u == uid)
        if active_for_user >= max_sessions:
            logger.warning(
                f"MCP [{self.config.get('name')}] session limit ({max_sessions}) "
                f"reached for user {uid!r}"
            )
            return ""

        init_args: dict = {"session_id": self._session_id}
        if uid:
            init_args["user_id"] = uid
        if key:
            init_args["api_key"] = key
        for k, v in self.config.get("session_init_args", {"option": "blank"}).items():
            init_args.setdefault(k, v)

        logger.info(
            f"MCP [{self.config.get('name')}] creating session for key={session_key!r} "
            f"(user {uid!r}, {active_for_user}/{max_sessions} active)"
        )
        try:
            await self._rpc("tools/call", {
                "name": init_tool,
                "arguments": init_args,
            }, creds=creds)
            self._session_pool[session_key] = self._session_id
            self._session_owners[session_key] = uid
            logger.info(
                f"MCP [{self.config.get('name')}] session ready: "
                f"key={session_key!r} sid={self._session_id!r}"
            )
            return self._session_id
        except Exception as e:
            logger.warning(f"MCP [{self.config.get('name')}] session create failed: {e}")
            return ""

    def _extract_session_id(self, result: Any) -> str:
        """Parse the server-assigned session UUID from a tool call result."""
        if not result:
            return ""
        content = result.get("content", []) if isinstance(result, dict) else []
        text = ""
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    text += item.get("text", "")
        elif isinstance(content, str):
            text = content
        if not text:
            text = str(result)

        # Try JSON parse first
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                for k in ("session_id", "sessionId", "id", "session"):
                    if parsed.get(k):
                        return str(parsed[k])
        except Exception:
            pass

        # Regex: UUID pattern or explicit key
        import re
        for pat in (
            r'"session_id"\s*:\s*"([^"]+)"',
            r"'session_id'\s*:\s*'([^']+)'",
            r'\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b',
        ):
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                return m.group(1)
        return ""

    # ------------------------------------------------------------------ #
    # JSON-RPC dispatch                                                     #
    # ------------------------------------------------------------------ #

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    async def _rpc(
<<<<<<< HEAD
        self, method: str, params: dict, creds: dict | None = None,
        include_session: bool = True,
=======
        self, method: str, params: dict, creds: dict | None = None
>>>>>>> origin/main
    ) -> Optional[Any]:
        req = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
            "params": params,
        }
        if self.transport == "stdio":
            return await self._stdio_rpc(req)
<<<<<<< HEAD
        return await self._http_rpc(req, creds=creds, include_session=include_session)
=======
        return await self._http_rpc(req, creds=creds)
>>>>>>> origin/main

    async def _notify(self, method: str, params: dict) -> None:
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        if self.transport == "stdio":
            if self._proc and self._proc.stdin:
                line = json.dumps(msg) + "\n"
                self._proc.stdin.write(line.encode())
                await self._proc.stdin.drain()
        else:
            try:
                headers = self._build_headers()
                async with httpx.AsyncClient(timeout=10) as client:
                    resp = await client.post(
                        self.config.get("url", ""), json=msg, headers=headers
                    )
                    if resp.status_code >= 400:
                        body = resp.text[:300].replace("\n", " ")
                        logger.warning(
                            f"MCP [{self.config.get('name')}] notify '{method}' "
                            f"→ {resp.status_code}: {body!r}"
                        )
            except Exception as e:
                logger.debug(f"MCP [{self.config.get('name')}] notify '{method}' failed: {e}")

    # ------------------------------------------------------------------ #
    # HTTP / Streamable-HTTP transport                                      #
    # ------------------------------------------------------------------ #

<<<<<<< HEAD
    def _build_headers(self, creds: dict | None = None, include_session: bool = True) -> dict:
=======
    def _build_headers(self, creds: dict | None = None) -> dict:
>>>>>>> origin/main
        """
        Build HTTP headers for MCP Streamable HTTP transport.

        Credential priority (highest wins):
<<<<<<< HEAD
          1. Async context variables (set per-agent by stream_run/custom_agent_node)
          2. Explicit `creds` dict passed to this call (per-user list_tools calls)
          3. NiceGUI session storage (mcp_user_id / mcp_api_key) — reliable
             fallback when LangGraph task creation breaks contextvars propagation
          4. Static user_id / api_key stored in the server config (uid/key only)
          5. Extra headers dict in server config
        Followed by Mcp-Session-Id if a session is established.

        ``include_session`` is accepted for API compatibility but does NOT suppress
        the Mcp-Session-Id header — the server always needs it to route requests to
        the correct session.  Response-side session capture is controlled separately
        in ``_http_rpc``.
=======
          1. Async context variables (set by stream_run/run per logged-in user)
          2. Explicit `creds` dict passed to this call
          3. NiceGUI session storage (mcp_user_id / mcp_api_key) — reliable
             fallback when LangGraph task creation breaks contextvars propagation
          4. Static user_id / api_key stored in the server config
          5. Extra headers dict in server config
        Followed by Mcp-Session-Id if a session is established.
>>>>>>> origin/main
        """
        from mcp.credentials import get_mcp_credentials

        headers = {
            "Content-Type": "application/json",
            # MCP Streamable HTTP REQUIRES both JSON and SSE in Accept
            "Accept": "application/json, text/event-stream",
        }

        # Resolve EACH credential field independently:
        #   context var  →  explicit creds dict  →  server config
        # This means a user who has only set their user_id still gets the
        # server-level api_key (and vice-versa), rather than silently dropping
        # whichever field is empty.
<<<<<<< HEAD
        ctx_uid, ctx_key, ctx_agent_id = get_mcp_credentials()
=======
        ctx_uid, ctx_key = get_mcp_credentials()
>>>>>>> origin/main

        # NiceGUI's own context vars propagate through asyncio task chains even
        # when LangGraph's internal tasks break the mcp.credentials propagation.
        # Read once here so every _pick() call can use it without re-importing.
<<<<<<< HEAD
        _nicegui_uid = _nicegui_key = _nicegui_agent_id = ""
        try:
            from nicegui import app as _ng_app
            _s = _ng_app.storage.user
            _nicegui_uid      = (_s.get("mcp_user_id", "") or _s.get("username", "")).strip().strip("\"'")
            _nicegui_key      = (_s.get("mcp_api_key", "")).strip().strip("\"'")
            _nicegui_agent_id = (_s.get("mcp_agent_id", "")).strip().strip("\"'")
=======
        _nicegui_uid = _nicegui_key = ""
        try:
            from nicegui import app as _ng_app
            _s = _ng_app.storage.user
            _nicegui_uid = (_s.get("mcp_user_id", "") or _s.get("username", "")).strip().strip("\"'")
            _nicegui_key = (_s.get("mcp_api_key", "")).strip().strip("\"'")
>>>>>>> origin/main
        except Exception:
            pass

        def _pick(ctx_val: str, creds_key: str, config_key: str) -> str:
            # 1. Context variable (per-user, set by stream_run)
            if ctx_val:
                return ctx_val.strip().strip("\"'")
            # 2. Explicit creds dict — treat as AUTHORITATIVE; do not fall
            #    through to server config so a deliberately empty value doesn't
            #    get replaced by a stale placeholder like "API_KEY".
            if creds is not None:
                return creds.get(creds_key, "").strip().strip("\"'")
            # 3. NiceGUI session storage — reliable because NiceGUI's own context
            #    vars propagate through asyncio chains even when mcp.credentials
            #    context vars don't reach LangGraph's internal task executors.
            if creds_key == "user_id" and _nicegui_uid:
                return _nicegui_uid
            if creds_key == "api_key" and _nicegui_key:
                return _nicegui_key
            # 4. Server-config fallback (only when no per-user source exists)
            return self.config.get(config_key, "").strip().strip("\"'")

<<<<<<< HEAD
        uid      = _pick(ctx_uid,      "user_id", "user_id")
        key      = _pick(ctx_key,      "api_key",  "api_key")
        # agent_id resolution:
        #   1. context var (set by stream_run / custom_agent_node per agent)
        #   2. explicit creds dict (per-user list_tools_for_user calls)
        #   3. NiceGUI session storage
        # NOT from server config — agent_id is per-agent, not per-server.
        agent_id = (
            ctx_agent_id.strip().strip("\"'")
            or (creds.get("agent_id", "") if creds else "")
            or _nicegui_agent_id
        )

        logger.info(
            f"MCP [{self.config.get('name')}] cred-resolve: "
            f"ctx_uid={ctx_uid!r} ctx_key={ctx_key[:8]!r} ctx_agent_id={ctx_agent_id!r} "
            f"ng_uid={_nicegui_uid!r} ng_key={_nicegui_key[:8]!r} "
            f"→ sending uid={uid!r} key={key[:8]!r} agent_id={agent_id!r}"
=======
        uid = _pick(ctx_uid, "user_id", "user_id")
        key = _pick(ctx_key, "api_key", "api_key")

        logger.info(
            f"MCP [{self.config.get('name')}] cred-resolve: "
            f"ctx_uid={ctx_uid!r} ctx_key={ctx_key[:8]!r} "
            f"ng_uid={_nicegui_uid!r} ng_key={_nicegui_key[:8]!r} "
            f"→ sending uid={uid!r} key={key[:8]!r}"
>>>>>>> origin/main
        )

        if uid:
            headers["x-user-id"] = uid
        if key:
            headers["x-api-key"] = key
<<<<<<< HEAD
        if agent_id:
            headers["x-agent-id"] = agent_id
=======
>>>>>>> origin/main

        # Extra / override headers from server config
        extra = self.config.get("headers", {})
        if isinstance(extra, dict):
            headers.update(extra)

        # Include session ID for all requests after initialize
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id

        return headers

    async def _http_rpc(
<<<<<<< HEAD
        self, req: dict, creds: dict | None = None, include_session: bool = True,
    ) -> Optional[Any]:
        url = self.config.get("url", "")
        headers = self._build_headers(creds, include_session=include_session)
=======
        self, req: dict, creds: dict | None = None
    ) -> Optional[Any]:
        url = self.config.get("url", "")
        headers = self._build_headers(creds)
>>>>>>> origin/main
        timeout = self.config.get("timeout", 30)
        method = req.get("method", "?")

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, json=req, headers=headers)
<<<<<<< HEAD
                # Capture session ID only for shared-session requests; skip for
                # per-user probes (include_session=False) so they never overwrite
                # the shared MCPClient session that other callers depend on.
                sid = resp.headers.get("mcp-session-id")
                if include_session and sid and sid != self._session_id:
=======
                # Capture session ID sent by the server (Streamable HTTP spec)
                sid = resp.headers.get("mcp-session-id")
                if sid and sid != self._session_id:
>>>>>>> origin/main
                    self._session_id = sid
                    logger.debug(
                        f"MCP [{self.config.get('name')}] session ID: {sid[:20]}…"
                    )
                resp.raise_for_status()
                return self._parse_response(resp)

        except httpx.HTTPStatusError as e:
            body = e.response.text[:400].replace("\n", " ")
            logger.error(
                f"MCP HTTP {e.response.status_code} [{method}] "
                f"url={url} — server said: {body!r}"
            )
            raise RuntimeError(
                f"HTTP {e.response.status_code} from {url}: {body}"
            ) from e

    def _parse_response(self, resp: httpx.Response) -> Optional[Any]:
        """
        Handle both response types:
          • application/json   → single JSON-RPC response
          • text/event-stream  → SSE stream; find the first 'data:' line
        """
        ct = resp.headers.get("content-type", "")

        if "text/event-stream" in ct:
            # SSE: scan lines for data payloads
            for line in resp.text.splitlines():
                line = line.strip()
                if line.startswith("data:"):
                    payload = line[5:].strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        data = json.loads(payload)
                        if "error" in data:
                            raise RuntimeError(
                                data["error"].get("message", "RPC error")
                            )
                        if "result" in data:
                            return data["result"]
                    except json.JSONDecodeError:
                        continue
            return None

        # Plain JSON
        data = resp.json()
        if "error" in data:
            err = data["error"]
            if isinstance(err, dict):
                raise RuntimeError(err.get("message", "RPC error"))
            raise RuntimeError(str(err))
        return data.get("result")

    # ------------------------------------------------------------------ #
    # stdio transport                                                       #
    # ------------------------------------------------------------------ #

    async def _start_stdio(self) -> None:
        cmd = self.config.get("command", "")
        args = self.config.get("args", [])
        if not cmd:
            raise ValueError("MCP stdio: 'command' is required")

        import os
        env_extra = self.config.get("env", {})
        env = {**os.environ, **env_extra}

        self._proc = await asyncio.create_subprocess_exec(
            cmd, *args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        logger.info(f"MCP stdio process started: {cmd} {args}")

    async def _stdio_rpc(self, req: dict) -> Optional[Any]:
        if not self._proc or not self._proc.stdin or not self._proc.stdout:
            raise RuntimeError("stdio process not started")

        line = json.dumps(req) + "\n"
        async with self._read_lock:
            self._proc.stdin.write(line.encode())
            await self._proc.stdin.drain()

            timeout = self.config.get("timeout", 30)
            req_id = req["id"]
            deadline = asyncio.get_event_loop().time() + timeout

            while True:
                remaining = deadline - asyncio.get_event_loop().time()
                if remaining <= 0:
                    raise TimeoutError(f"MCP stdio RPC timed out: {req['method']}")
                try:
                    raw = await asyncio.wait_for(
                        self._proc.stdout.readline(), timeout=remaining
                    )
                except asyncio.TimeoutError:
                    raise TimeoutError(f"MCP stdio RPC timed out: {req['method']}")

                if not raw:
                    raise RuntimeError("MCP process closed stdout")

                data = json.loads(raw.decode().strip())
                if "id" not in data:
                    continue  # notification — skip
                if data["id"] != req_id:
                    continue
                if "error" in data:
                    raise RuntimeError(data["error"].get("message", "RPC error"))
                return data.get("result")

    @property
    def is_connected(self) -> bool:
        return self._initialized
