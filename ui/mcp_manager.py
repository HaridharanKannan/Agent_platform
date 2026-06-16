"""MCP Server Manager: add, connect, test, and browse MCP servers."""

from __future__ import annotations

import asyncio
import json

from nicegui import ui, app


def _require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


<<<<<<< HEAD
# ── Contextual help helper ────────────────────────────────────────────────────

def _help(title: str, steps: list[str], tips: list[str] | None = None) -> None:
    """Collapsible guide card — starts collapsed so it doesn't crowd the UI."""
    _open = [False]
    with ui.element("div").style(
        "background:#0d1117;border:1px solid #21262d;border-radius:8px;"
        "margin-bottom:10px;overflow:hidden;cursor:pointer;"
    ) as _card:
        with ui.row().classes("items-center gap-2").style("padding:7px 12px;") as _hdr:
            ui.icon("help_outline", size="0.85rem").style("color:#3b82f6;flex-shrink:0;")
            ui.label(f"Guide: {title}").style(
                "font-size:.72rem;font-weight:600;color:#60a5fa;flex:1;"
            )
            _chev = ui.label("▶").style("font-size:.6rem;color:#3b82f6;")
        with ui.element("div").style(
            "padding:6px 14px 12px 36px;"
        ) as _body:
            for i, step in enumerate(steps, 1):
                with ui.row().classes("items-start gap-2").style("margin-bottom:4px;"):
                    ui.label(f"{i}.").style(
                        "font-size:.7rem;color:#3b82f6;font-weight:700;"
                        "flex-shrink:0;min-width:14px;margin-top:1px;"
                    )
                    ui.label(step).style(
                        "font-size:.7rem;color:#8b949e;line-height:1.55;"
                    )
            if tips:
                ui.element("div").style(
                    "height:1px;background:#21262d;margin:6px 0;"
                )
                for tip in tips:
                    with ui.row().classes("items-start gap-2").style("margin-bottom:3px;"):
                        ui.label("💡").style("font-size:.65rem;flex-shrink:0;margin-top:1px;")
                        ui.label(tip).style(
                            "font-size:.68rem;color:#6e7681;line-height:1.5;"
                        )
        _body.set_visibility(False)

        def _toggle(b=_body, c=_chev, s=_open):
            s[0] = not s[0]
            b.set_visibility(s[0])
            c.text = "▼" if s[0] else "▶"

        _hdr.on("click", _toggle)


@ui.page("/mcp")
async def mcp_manager_page():
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("mcp"):
        return

=======
@ui.page("/mcp")
async def mcp_manager_page():
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
>>>>>>> origin/main
    nav_bar("mcp")

    user_id = app.storage.user.get("user_id", 1)
    role = app.storage.user.get("role", "viewer")

    with ui.column().classes("w-full p-6 gap-4"):
        ui.label("MCP Server Manager").classes("text-2xl font-bold text-gray-800")
        ui.label("Connect your MCP servers to make their tools available to agents").classes(
            "text-sm text-gray-500 -mt-2"
        )

<<<<<<< HEAD
        _help("MCP Server Manager", [
            "MCP (Model Context Protocol) servers extend the agent with external tools and APIs.",
            "Step 1: Click 'Add Server' — choose HTTP transport for remote servers, stdio for local processes.",
            "Step 2: Enter the server URL (for HTTP) or command (for stdio, e.g. 'python my_server.py').",
            "Step 3: Click 'Connect' — the platform will handshake and discover all available tools.",
            "Step 4: Go to Agent Builder → Tools tab and enable the MCP tools for your agent.",
            "The ANSA MCP server is built-in at http://127.0.0.1:8000/mcp — connect it to access simulation tools.",
        ], tips=[
            "HTTP transport: the server must already be running and accessible at the given URL.",
            "stdio transport: the platform launches the process and manages its lifetime.",
            "Tools from connected servers appear automatically in the Agent Builder Tools tab.",
            "Use 'Test Tool' to verify a tool works before enabling it on an agent.",
        ])

=======
>>>>>>> origin/main
        # ── Add server card ─────────────────────────────────────────────
        with ui.card().classes("w-full"):
            with ui.expansion("Add MCP Server", icon="add_circle").classes("w-full"):
                with ui.column().classes("w-full gap-3 pt-2"):
                    name_inp = ui.input("Server Name *", placeholder="My MCP Server").classes("w-full").props("outlined dense")
                    transport_sel = ui.select(
                        label="Transport",
                        options=["http", "stdio"],
                        value="http",
                    ).classes("w-full").props("outlined dense")

                    # ── HTTP fields ───────────────────────────────────
                    http_fields = ui.column().classes("w-full gap-2")
                    with http_fields:
                        url_inp = ui.input(
                            "Server URL *",
                            placeholder="http://127.0.0.1:8001/mcp",
                        ).classes("w-full").props("outlined dense")

                        # Dedicated auth fields (most MCP servers need these)
                        with ui.card().classes("w-full bg-yellow-50 border-yellow-200 border"):
                            with ui.row().classes("items-center gap-2 mb-2"):
                                ui.icon("lock", color="orange", size="1rem")
                                ui.label("Authentication").classes("font-semibold text-sm")
                            uid_inp = ui.input(
                                "User ID (x-user-id header)",
                                value=app.storage.user.get("mcp_user_id", ""),
                                placeholder="alice",
                            ).classes("w-full").props("outlined dense")
                            akey_inp = ui.input(
                                "API Key (x-api-key header)",
                                value=app.storage.user.get("mcp_api_key", ""),
                                placeholder="sk-alice-0001",
                                password=True,
                                password_toggle_button=True,
                            ).classes("w-full mt-1").props("outlined dense")
                            ui.label(
                                "Leave blank if server requires no auth. "
                                "Also accepts Bearer token format."
                            ).classes("text-xs text-gray-400 mt-1")

                        headers_inp = ui.input(
                            "Extra Headers (JSON, optional)",
                            placeholder='{"Authorization": "Bearer token"}',
                        ).classes("w-full").props("outlined dense")

                    # ── stdio fields ─────────────────────────────────
                    stdio_fields = ui.column().classes("w-full gap-2")
                    stdio_fields.set_visibility(False)
                    with stdio_fields:
                        cmd_inp = ui.input("Command *", placeholder="node, python, npx…").classes("w-full").props("outlined dense")
                        args_inp = ui.input("Arguments (space-separated)", placeholder="server.js --port 3000").classes("w-full").props("outlined dense")
                        env_inp = ui.input("Env vars (JSON)", placeholder='{"API_KEY": "xxx"}').classes("w-full").props("outlined dense")

                    def on_transport_change(_e):
                        is_http = transport_sel.value == "http"
                        http_fields.set_visibility(is_http)
                        stdio_fields.set_visibility(not is_http)

                    transport_sel.on("update:model-value", on_transport_change)

                    async def add_server():
                        from mcp.registry import mcp_registry

                        name = name_inp.value.strip()
                        transport = transport_sel.value
                        if not name:
                            ui.notify("Name is required", type="negative"); return

                        if transport == "http":
                            url = url_inp.value.strip()
                            if not url:
                                ui.notify("URL is required", type="negative"); return
                            try:
                                headers = json.loads(headers_inp.value or "{}")
                            except Exception:
                                ui.notify("Invalid headers JSON", type="negative"); return
                            server_id = await mcp_registry.add_server(
                                name=name, transport="http", url=url,
                                headers=headers,
                                user_id=uid_inp.value.strip(),
                                api_key=akey_inp.value.strip(),
                                created_by=user_id,
                            )
                        else:
                            cmd = cmd_inp.value.strip()
                            if not cmd:
                                ui.notify("Command is required", type="negative"); return
                            args = [a.strip() for a in args_inp.value.split() if a.strip()]
                            try:
                                env = json.loads(env_inp.value or "{}")
                            except Exception:
                                ui.notify("Invalid env JSON", type="negative"); return
                            server_id = await mcp_registry.add_server(
                                name=name, transport="stdio", command=cmd,
                                args=args, env=env, created_by=user_id,
                            )

                        ui.notify(f"Server '{name}' added!", type="positive")
                        ui.notify("Connecting…")
                        ok, err = await mcp_registry.connect(server_id)
                        if ok:
                            ui.notify("Connected! Tools discovered.", type="positive")
                        else:
                            ui.notify(
                                f"Could not connect: {err}",
                                type="negative",
                                timeout=8000,
                            )
                        await refresh_servers()

                    ui.button("Add & Connect", icon="add", on_click=add_server).classes(
                        "bg-blue-600 text-white"
                    ).props("dense")

        # ── Server list ─────────────────────────────────────────────────
        with ui.card().classes("w-full"):
            with ui.row().classes("items-center gap-2 mb-3"):
                ui.label("Connected Servers").classes("text-lg font-semibold")
                ui.button(
                    icon="refresh",
                    on_click=lambda: asyncio.ensure_future(refresh_servers()),
                ).props("flat round dense")

            servers_container = ui.column().classes("w-full gap-3")

            async def refresh_servers():
                from mcp.registry import mcp_registry
                servers = await mcp_registry.list_servers()
                servers_container.clear()

                if not servers:
                    with servers_container:
                        ui.label("No MCP servers configured yet.").classes("text-gray-400 text-sm")
                    return

                with servers_container:
                    for s in servers:
                        with ui.card().classes("w-full"):
                            with ui.row().classes("items-center gap-3"):
                                # Status indicator
                                is_connected = s.get("is_connected", False)
                                color = "green" if is_connected else "red"
                                icon_name = "circle" if is_connected else "remove_circle"
                                ui.icon(icon_name, color=color, size="1rem")

                                with ui.column().classes("gap-0 flex-1"):
                                    ui.label(s["name"]).classes("font-semibold")
                                    transport_label = s["transport"]
                                    detail = s.get("url","") or s.get("command","")
                                    ui.label(f"{transport_label}: {detail[:60]}").classes("text-xs text-gray-500")

                                # Connect/Disconnect button
                                if is_connected:
                                    async def disconnect(sid=s["server_id"]):
                                        from mcp.registry import mcp_registry
                                        await mcp_registry.disconnect(sid)
                                        await refresh_servers()

                                    ui.button("Disconnect", on_click=disconnect).props("flat dense").classes("text-red-500")
                                else:
                                    async def connect(sid=s["server_id"]):
                                        from mcp.registry import mcp_registry
                                        ui.notify("Connecting…")
                                        ok, err = await mcp_registry.connect(sid)
                                        if ok:
                                            ui.notify("Connected!", type="positive")
                                        else:
                                            ui.notify(f"Failed: {err}", type="negative", timeout=8000)
                                        await refresh_servers()

                                    ui.button("Connect", on_click=connect).props("flat dense").classes("text-green-600")

                                async def edit_server(srv=s):
                                    from mcp.registry import mcp_registry
                                    with ui.dialog() as dlg, ui.card().classes("w-full max-w-md"):
                                        ui.label(f"Edit: {srv['name']}").classes("text-lg font-semibold mb-2")
                                        e_name = ui.input("Name", value=srv["name"]).props("outlined dense").classes("w-full")
                                        if srv["transport"] == "http":
                                            e_url = ui.input(
                                                "Server URL",
                                                value=srv.get("url", ""),
                                                placeholder="http://127.0.0.1:8001/mcp",
                                            ).props("outlined dense").classes("w-full mt-2")
                                            ui.label("Must end with /mcp for Streamable-HTTP servers.").classes("text-xs text-gray-400")
                                        else:
                                            e_url = None
                                        e_uid = ui.input(
                                            "User ID (x-user-id)",
                                            value=srv.get("user_id", ""),
                                        ).props("outlined dense").classes("w-full mt-2")
                                        e_key = ui.input(
                                            "API Key (x-api-key)",
                                            value=srv.get("api_key", ""),
                                            password=True,
                                            password_toggle_button=True,
                                        ).props("outlined dense").classes("w-full mt-2")

                                        async def save_edit(d=dlg, server_id=srv["server_id"]):
                                            updates = {
                                                "name": e_name.value.strip(),
                                                "user_id": e_uid.value.strip(),
                                                "api_key": e_key.value.strip(),
                                            }
                                            if e_url is not None:
                                                updates["url"] = e_url.value.strip()
                                            await mcp_registry.update_server(server_id, **updates)
                                            ui.notify("Server updated.", type="positive")
                                            d.close()
                                            await refresh_servers()

                                        with ui.row().classes("gap-2 mt-4 justify-end"):
                                            ui.button("Cancel", on_click=dlg.close).props("flat dense")
                                            ui.button("Save", icon="save", on_click=save_edit).classes("bg-blue-600 text-white").props("dense")
                                    dlg.open()

                                async def delete_server(sid=s["server_id"]):
                                    from mcp.registry import mcp_registry
                                    await mcp_registry.delete_server(sid)
                                    await refresh_servers()

                                ui.button(icon="edit", on_click=edit_server).props("flat round dense").classes("text-blue-400").tooltip("Edit server config")
                                ui.button(icon="delete", on_click=delete_server).props("flat round dense").classes("text-red-400")

                            # Tools section
                            tools = s.get("tools_cache", [])
                            if tools:
                                ui.separator().classes("my-2")
                                ui.label(f"Available Tools ({len(tools)})").classes("text-sm font-medium text-gray-600")
                                with ui.row().classes("flex-wrap gap-2 mt-1"):
                                    for t in tools[:12]:
                                        with ui.chip(t["name"], icon="build", color="cyan").props("outline dense"):
                                            with ui.tooltip():
                                                ui.label(t.get("description","")[:100])
                                if len(tools) > 12:
                                    ui.label(f"…and {len(tools)-12} more").classes("text-xs text-gray-400")

                                # Test tool
                                async def test_tool(sid=s["server_id"], tools=tools):
                                    if not tools:
                                        return
                                    tool_names = [t["name"] for t in tools]
                                    # Simple dialog
                                    with ui.dialog() as dlg, ui.card().classes("w-96"):
                                        ui.label("Test MCP Tool").classes("text-lg font-semibold mb-2")
                                        tool_sel = ui.select(label="Tool", options=tool_names).props("outlined dense")
                                        args_inp2 = ui.textarea(
                                            label="Arguments (JSON)",
                                            value="{}",
                                        ).classes("w-full mt-2").props("outlined rows=3")
                                        result_lbl = ui.label("").classes("text-sm font-mono whitespace-pre-wrap mt-2 p-2 bg-gray-100 rounded")

                                        async def run_test():
                                            from mcp.registry import mcp_registry
                                            try:
                                                args = json.loads(args_inp2.value or "{}")
                                            except Exception:
                                                ui.notify("Invalid JSON", type="negative"); return
                                            from nicegui import app as _app
                                            result = await mcp_registry.call_tool(
                                                sid, tool_sel.value, args,
                                                caller_user_id=_app.storage.user.get("user_id", 0),
                                            )
                                            result_lbl.text = str(result)[:500]

                                        with ui.row().classes("gap-2 mt-2"):
                                            ui.button("Run", on_click=run_test).classes("bg-blue-600 text-white").props("dense")
                                            ui.button("Close", on_click=dlg.close).props("flat dense")
                                    dlg.open()

                                ui.button("Test a Tool", icon="play_arrow",
                                          on_click=test_tool).props("flat dense").classes("text-blue-500 mt-2")
                            elif is_connected:
                                with ui.row().classes("items-center gap-2 mt-2"):
                                    ui.icon("info", size="1rem").classes("text-yellow-500")
                                    ui.label("No tools cached — try refreshing.").classes("text-sm text-gray-500")
                                    async def refresh_tools(sid=s["server_id"]):
                                        from mcp.registry import mcp_registry
                                        tools = await mcp_registry.refresh_tools(sid)
                                        ui.notify(f"Found {len(tools)} tools", type="positive")
                                        await refresh_servers()
                                    ui.button("Refresh Tools", on_click=refresh_tools).props("flat dense").classes("text-blue-500")

            await refresh_servers()

        # ── Quick guide ─────────────────────────────────────────────────
        with ui.card().classes("w-full bg-blue-50"):
            with ui.expansion("Quick Setup Guide", icon="help_outline").classes("w-full"):
                with ui.column().classes("gap-2 pt-2"):
                    ui.label("HTTP/SSE Transport:").classes("font-semibold text-sm")
                    ui.label("Your MCP server must expose a JSON-RPC 2.0 endpoint.\n"
                             "Enter the full URL, e.g. http://localhost:3000/mcp").classes("text-sm text-gray-600")

                    ui.label("stdio Transport:").classes("font-semibold text-sm mt-2")
                    ui.label("The platform will launch your server as a subprocess.\n"
                             "Command example: 'node'  Args: 'dist/server.js'\n"
                             "The server must speak JSON-RPC over stdin/stdout per the MCP spec.").classes("text-sm text-gray-600")

                    ui.label("After connecting, discovered tools are automatically\n"
                             "available in the Workflow Builder and Agent Builder.").classes("text-sm text-blue-600 mt-2")
