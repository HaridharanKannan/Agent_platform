"""
Tool Registry Admin Panel — /tool-registry

Tabs:
  1. Catalog      — view/search/filter/enable-disable all registered tools
  2. Access Policies — per-tool role/agent/project allow/deny rules
  3. Health        — real-time health status, latency, success rate
  4. Usage         — call counts, top tools, category breakdown
"""

from __future__ import annotations

from nicegui import ui

from auth.permissions import permission_manager


def _require_admin(session: dict) -> bool:
    return session.get("role") in ("admin", "super_admin")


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


# ── Helpers ────────────────────────────────────────────────────────────

def _health_color(status: str) -> str:
    return {"healthy": "positive", "degraded": "warning",
            "unhealthy": "negative", "unknown": "grey"}.get(status, "grey")


def _health_icon(status: str) -> str:
    return {"healthy": "check_circle", "degraded": "warning",
            "unhealthy": "cancel", "unknown": "help_outline"}.get(status, "help_outline")


CATEGORY_COLORS = {
    "CAE": "purple", "DATA": "blue", "KNOWLEDGE": "teal",
    "WORKFLOW": "orange", "FILES": "green", "COMMUNICATION": "indigo",
    "ADMINISTRATION": "red", "DEPLOYMENT": "brown", "GENERAL": "grey",
}

TYPE_COLORS = {
    "PLATFORM": "primary", "MCP": "secondary", "WORKFLOW": "warning",
    "AGENT_INTERNAL": "info", "PLUGIN": "positive", "CUSTOM": "accent",
}


# ── Page ──────────────────────────────────────────────────────────────

@ui.page("/tool-registry")
async def tool_registry_page():
    from nicegui import app as nicegui_app
    session = await nicegui_app.storage.user.get("session", {})
    if not session or not _require_admin(session):
        ui.navigate.to("/")
        return

    ui.page_title("Tool Registry")

    # ── Header ─────────────────────────────────────────────────────
    with ui.row().classes("w-full items-center justify-between px-6 py-4 bg-grey-9"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("build_circle", size="2rem").classes("text-primary")
            ui.label("Tool Registry").classes("text-h5 text-white font-bold")
        with ui.row().classes("gap-2"):
            ui.button("Back to Dashboard", icon="arrow_back",
                      on_click=lambda: ui.navigate.to("/dashboard")).props("flat color=white")

    with ui.tabs().classes("w-full bg-grey-8") as tabs:
        tab_catalog  = ui.tab("Catalog",   icon="inventory_2")
        tab_policies = ui.tab("Policies",  icon="policy")
        tab_health   = ui.tab("Health",    icon="monitor_heart")
        tab_usage    = ui.tab("Usage",     icon="bar_chart")

    with ui.tab_panels(tabs, value=tab_catalog).classes("w-full"):
        with ui.tab_panel(tab_catalog):
            await _build_catalog_tab(session)
        with ui.tab_panel(tab_policies):
            await _build_policies_tab(session)
        with ui.tab_panel(tab_health):
            await _build_health_tab(session)
        with ui.tab_panel(tab_usage):
            await _build_usage_tab(session)


# ── Tab 1: Catalog ────────────────────────────────────────────────────

async def _build_catalog_tab(session: dict):
    from tools.registry import tool_registry, ToolCategory, ToolType

    with ui.column().classes("w-full p-4 gap-4"):

        _help("Tool Registry", [
            "The Tool Registry lists every tool available across the platform (built-in + MCP-discovered).",
            "Catalog tab: browse and search all tools — click a tool to see its schema and usage stats.",
            "Health tab: check which tools are responding correctly — unhealthy tools should be investigated.",
            "Policies tab: restrict which users or agents can call specific tools.",
            "Usage tab: see which tools are called most often and their success rates.",
        ], tips=[
            "A tool showing 'unhealthy' usually means the backing MCP server is down or misconfigured.",
            "Set policies to 'deny' for sensitive tools (e.g. file delete, SQL write) for untrusted agents.",
        ])

        # Stats row
        all_tools = list(tool_registry._tools.values())
        enabled   = [t for t in all_tools if t.is_enabled]
        healthy   = [t for t in all_tools if t.health_status.value == "healthy"]
        unhealthy = [t for t in all_tools if t.health_status.value == "unhealthy"]

        with ui.row().classes("gap-4 w-full"):
            for label, val, color, icon in [
                ("Total Tools",   len(all_tools), "primary",  "build"),
                ("Enabled",       len(enabled),   "positive", "check_circle"),
                ("Healthy",       len(healthy),   "teal",     "favorite"),
                ("Unhealthy",     len(unhealthy), "negative", "cancel"),
            ]:
                with ui.card().classes(f"flex-1 text-center border-l-4 border-{color}"):
                    ui.icon(icon, size="1.5rem").classes(f"text-{color}")
                    ui.label(str(val)).classes("text-h4 font-bold")
                    ui.label(label).classes("text-caption text-grey-6")

        # Filters
        with ui.row().classes("items-center gap-3"):
            search_input = ui.input(placeholder="Search tools…").props("outlined dense clearable").classes("flex-1")
            cat_select   = ui.select(
                options=["All"] + [c.value for c in ToolCategory],
                value="All", label="Category",
            ).props("outlined dense").classes("w-40")
            type_select  = ui.select(
                options=["All"] + [t.value for t in ToolType],
                value="All", label="Type",
            ).props("outlined dense").classes("w-36")
            health_select = ui.select(
                options=["All", "healthy", "degraded", "unhealthy", "unknown"],
                value="All", label="Health",
            ).props("outlined dense").classes("w-32")

        # Catalog grid
        catalog_container = ui.column().classes("w-full gap-2")

        def _refresh_catalog():
            catalog_container.clear()
            search = search_input.value.lower().strip() if search_input.value else ""
            cat_f  = cat_select.value
            type_f = type_select.value
            hlth_f = health_select.value

            shown = 0
            with catalog_container:
                for t in sorted(all_tools, key=lambda x: x.name):
                    cat_val  = t.category.value if hasattr(t.category, "value") else t.category
                    type_val = t.tool_type.value if hasattr(t.tool_type, "value") else t.tool_type
                    hlth_val = t.health_status.value if hasattr(t.health_status, "value") else t.health_status

                    if search and search not in t.name.lower() and search not in t.description.lower():
                        continue
                    if cat_f  != "All" and cat_val  != cat_f:  continue
                    if type_f != "All" and type_val != type_f:  continue
                    if hlth_f != "All" and hlth_val != hlth_f:  continue

                    shown += 1
                    _tool_row(t, cat_val, type_val, hlth_val)

            if shown == 0:
                with catalog_container:
                    ui.label("No tools match the current filters.").classes("text-grey-5 p-4")

        def _tool_row(t, cat_val, type_val, hlth_val):
            cat_color  = CATEGORY_COLORS.get(cat_val, "grey")
            type_color = TYPE_COLORS.get(type_val, "primary")

            with ui.card().classes("w-full"):
                with ui.row().classes("items-center gap-3 w-full"):
                    # Health indicator
                    ui.icon(_health_icon(hlth_val), size="1.2rem").classes(
                        f"text-{_health_color(hlth_val)}"
                    )

                    # Name + badges
                    with ui.column().classes("flex-1 gap-1"):
                        with ui.row().classes("items-center gap-2"):
                            ui.label(t.name).classes("font-mono font-bold")
                            ui.badge(cat_val).props(f"color={cat_color} rounded")
                            ui.badge(type_val).props(f"color={type_color} rounded outline")
                        ui.label(t.description[:120] + ("…" if len(t.description) > 120 else "")).classes(
                            "text-caption text-grey-6"
                        )

                    # Metrics
                    with ui.column().classes("text-right text-caption text-grey-5 items-end"):
                        ui.label(f"Latency: {t.avg_latency_ms:.0f}ms")
                        ui.label(f"Success: {t.success_rate:.0%}")
                        ui.label(f"Owner: {t.owner}")

                    # Enable toggle
                    async def _toggle(name=t.name, enabled=t.is_enabled):
                        from tools.registry import tool_registry as tr
                        from tools.discovery_cache import discovery_cache
                        new_val = not enabled
                        tr.set_enabled(name, new_val)
                        # Persist override to DB
                        try:
                            from database.init_db import get_connection
                            async with get_connection() as db:
                                await db.execute(
                                    "UPDATE unified_tool_catalog SET is_enabled=?, updated_at=datetime('now') WHERE name=?",
                                    (1 if new_val else 0, name),
                                )
                                await db.commit()
                        except Exception:
                            pass
                        discovery_cache.invalidate()
                        ui.notify(f"{'Enabled' if new_val else 'Disabled'}: {name}", type="positive" if new_val else "warning")
                        _refresh_catalog()

                    ui.switch(value=t.is_enabled, on_change=_toggle).props("color=primary")

        search_input.on("update:model-value", lambda _: _refresh_catalog())
        cat_select.on("update:model-value", lambda _: _refresh_catalog())
        type_select.on("update:model-value", lambda _: _refresh_catalog())
        health_select.on("update:model-value", lambda _: _refresh_catalog())

        _refresh_catalog()


# ── Tab 2: Access Policies ────────────────────────────────────────────

async def _build_policies_tab(session: dict):
    from tools.permission_engine import tool_permission_engine
    from tools.registry import tool_registry

    with ui.column().classes("w-full p-4 gap-4"):

        ui.label("Access Policies").classes("text-h6 font-bold")
        ui.label(
            "Fine-grained allow/deny rules. These override or supplement RBAC permissions."
        ).classes("text-caption text-grey-6")

        # Add policy form
        with ui.card().classes("w-full"):
            ui.label("Add Policy").classes("font-bold text-subtitle2")
            with ui.row().classes("gap-3 items-end flex-wrap"):
                tool_names = sorted(tool_registry._tools.keys())
                tool_sel = ui.select(options=tool_names, label="Tool").props("outlined dense").classes("w-48")
                entity_type_sel = ui.select(
                    options=["role", "user", "agent", "project", "department"],
                    label="Entity Type", value="role",
                ).props("outlined dense").classes("w-32")
                entity_val_inp = ui.input(label="Entity Value", placeholder="e.g. admin / 42 / researcher").props("outlined dense").classes("w-48")
                access_sel = ui.select(options=["allow", "deny"], label="Access", value="allow").props("outlined dense").classes("w-28")

                async def _add_policy():
                    if not tool_sel.value or not entity_val_inp.value:
                        ui.notify("Fill in all fields", type="warning"); return
                    tdef = tool_registry.get(tool_sel.value)
                    if not tdef:
                        ui.notify("Tool not found", type="negative"); return
                    await tool_permission_engine.add_policy(
                        tdef.tool_id, entity_type_sel.value, entity_val_inp.value,
                        access_sel.value, session.get("user_id", 1)
                    )
                    ui.notify("Policy added", type="positive")
                    await _refresh_policies()

                ui.button("Add", icon="add", on_click=_add_policy).props("color=primary")

        # Policies table
        policies_col = ui.column().classes("w-full")

        async def _refresh_policies():
            policies_col.clear()
            policies = await tool_permission_engine.list_policies()
            with policies_col:
                if not policies:
                    ui.label("No policies defined yet.").classes("text-grey-5 p-4")
                    return
                cols = [
                    {"name": "tool_id",       "label": "Tool",         "field": "tool_id",       "align": "left"},
                    {"name": "entity_type",   "label": "Entity Type",  "field": "entity_type",   "align": "left"},
                    {"name": "entity_value",  "label": "Entity Value", "field": "entity_value",  "align": "left"},
                    {"name": "access",        "label": "Access",       "field": "access",        "align": "center"},
                    {"name": "created_at",    "label": "Created",      "field": "created_at",    "align": "left"},
                ]
                # Resolve tool_id → name for display
                rows = []
                for p in policies:
                    tdef = tool_registry.get_by_id(p["tool_id"])
                    rows.append({**p, "tool_id": tdef.name if tdef else p["tool_id"][:12]})

                table = ui.table(columns=cols, rows=rows, row_key="policy_id").classes("w-full")
                table.add_slot("body-cell-access", """
                    <q-td :props="props">
                        <q-badge :color="props.value === 'allow' ? 'positive' : 'negative'" :label="props.value" />
                    </q-td>
                """)

        await _refresh_policies()


# ── Tab 3: Health Dashboard ───────────────────────────────────────────

async def _build_health_tab(session: dict):
    from tools.health_engine import tool_health_engine
    from tools.registry import tool_registry

    with ui.column().classes("w-full p-4 gap-4"):
        with ui.row().classes("items-center justify-between"):
            ui.label("Tool Health Status").classes("text-h6 font-bold")
            ui.button("Refresh", icon="refresh",
                      on_click=lambda: ui.navigate.reload()).props("flat color=primary")

        all_health = tool_health_engine.get_all_health()
        all_tools  = {t.tool_id: t for t in tool_registry._tools.values()}

        by_status: dict[str, int] = {}
        for h in all_health:
            s = h["health_status"]
            by_status[s] = by_status.get(s, 0) + 1

        # Summary chips
        with ui.row().classes("gap-3"):
            for status, count in sorted(by_status.items()):
                color = _health_color(status)
                with ui.chip(text=f"{count} {status.title()}").props(f"color={color} text-color=white"):
                    pass

        if not all_health:
            ui.label("No health data yet — tools will be tracked as they execute.").classes("text-grey-5 p-4")
            return

        cols = [
            {"name": "name",         "label": "Tool",          "field": "name",         "align": "left", "sortable": True},
            {"name": "status",       "label": "Status",        "field": "health_status","align": "center","sortable": True},
            {"name": "calls",        "label": "Total Calls",   "field": "total_calls",  "align": "right", "sortable": True},
            {"name": "success_rate", "label": "Success Rate",  "field": "success_rate", "align": "right", "sortable": True},
            {"name": "avg_latency",  "label": "Avg Latency",   "field": "avg_latency_ms","align": "right","sortable": True},
            {"name": "p95",          "label": "P95 Latency",   "field": "p95_latency_ms","align": "right","sortable": True},
            {"name": "last_error",   "label": "Last Error",    "field": "last_error",   "align": "left"},
        ]
        rows = []
        for h in sorted(all_health, key=lambda x: x["health_status"]):
            tdef = all_tools.get(h["tool_id"])
            rows.append({
                "name":           tdef.name if tdef else h["tool_id"][:16],
                "health_status":  h["health_status"],
                "total_calls":    h["total_calls"],
                "success_rate":   f"{h['success_rate']:.1%}",
                "avg_latency_ms": f"{h['avg_latency_ms']:.0f}ms",
                "p95_latency_ms": f"{h['p95_latency_ms']:.0f}ms",
                "last_error":     (h["last_error"] or "")[:80],
            })

        table = ui.table(columns=cols, rows=rows, row_key="name").classes("w-full")
        table.add_slot("body-cell-status", """
            <q-td :props="props">
                <q-icon :name="props.value === 'healthy' ? 'check_circle' :
                               props.value === 'degraded' ? 'warning' :
                               props.value === 'unhealthy' ? 'cancel' : 'help_outline'"
                        :color="props.value === 'healthy' ? 'positive' :
                                props.value === 'degraded' ? 'warning' :
                                props.value === 'unhealthy' ? 'negative' : 'grey'"
                        size="sm" />
                {{ props.value }}
            </q-td>
        """)


# ── Tab 4: Usage Analytics ────────────────────────────────────────────

async def _build_usage_tab(session: dict):
    from tools.health_engine import tool_health_engine
    from tools.registry import tool_registry
    from tools.discovery import tool_discovery_engine

    with ui.column().classes("w-full p-4 gap-4"):
        ui.label("Usage Analytics").classes("text-h6 font-bold")

        all_health = tool_health_engine.get_all_health()
        all_tools  = {t.tool_id: t for t in tool_registry._tools.values()}

        # Category breakdown
        cat_summary = tool_discovery_engine.get_category_summary()
        with ui.card().classes("w-full"):
            ui.label("Tools per Category").classes("font-bold text-subtitle2 mb-2")
            with ui.row().classes("gap-2 flex-wrap"):
                for cat, count in sorted(cat_summary.items(), key=lambda x: -x[1]):
                    color = CATEGORY_COLORS.get(cat, "grey")
                    ui.chip(text=f"{cat}: {count}").props(f"color={color} text-color=white")

        # Top called tools
        top_by_calls = sorted(all_health, key=lambda h: -h["total_calls"])[:15]
        if top_by_calls:
            with ui.card().classes("w-full"):
                ui.label("Top Called Tools").classes("font-bold text-subtitle2 mb-2")
                cols = [
                    {"name": "rank",    "label": "#",           "field": "rank",    "align": "center"},
                    {"name": "name",    "label": "Tool",        "field": "name",    "align": "left"},
                    {"name": "calls",   "label": "Calls",       "field": "calls",   "align": "right", "sortable": True},
                    {"name": "sr",      "label": "Success %",   "field": "sr",      "align": "right"},
                    {"name": "lat",     "label": "Avg Latency", "field": "lat",     "align": "right"},
                    {"name": "last",    "label": "Last Used",   "field": "last",    "align": "left"},
                ]
                rows = []
                for i, h in enumerate(top_by_calls, 1):
                    tdef = all_tools.get(h["tool_id"])
                    rows.append({
                        "rank":  i,
                        "name":  tdef.name if tdef else h["tool_id"][:16],
                        "calls": h["total_calls"],
                        "sr":    f"{h['success_rate']:.1%}",
                        "lat":   f"{h['avg_latency_ms']:.0f}ms",
                        "last":  (h.get("last_used") or "")[:19],
                    })
                ui.table(columns=cols, rows=rows, row_key="rank").classes("w-full")

        # Type distribution
        type_counts: dict[str, int] = {}
        for t in tool_registry._tools.values():
            tv = t.tool_type.value if hasattr(t.tool_type, "value") else t.tool_type
            type_counts[tv] = type_counts.get(tv, 0) + 1

        with ui.card().classes("w-full"):
            ui.label("Tool Type Distribution").classes("font-bold text-subtitle2 mb-2")
            with ui.row().classes("gap-2 flex-wrap"):
                for ttype, count in sorted(type_counts.items(), key=lambda x: -x[1]):
                    color = TYPE_COLORS.get(ttype, "primary")
                    ui.chip(text=f"{ttype}: {count}").props(f"color={color} text-color=white outline")
