"""Memory Center UI — 9-tab management console for all memory layers.

Tabs:
    Overview · Working Memory · Conversations · Semantic Memory ·
    Episodic Memory · Analytics · Policies · Audit Log · Backup & Restore
"""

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


=======
>>>>>>> origin/main
# ──────────────────────────────────────────────────────────────────────────────
# Overview tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_overview(user_id: int):
    from memory.memory_service import memory_service

    stats = await memory_service.get_stats(user_id)

    def _card(label, value, icon, color):
        with ui.card().classes(f"flex-1 min-w-44 {color} border-0"):
            with ui.row().classes("items-center gap-3"):
                ui.icon(icon, size="2rem").classes("text-gray-600")
                with ui.column().classes("gap-0"):
                    ui.label(str(value)).classes("text-2xl font-bold text-gray-800")
                    ui.label(label).classes("text-sm text-gray-500")

    with ui.row().classes("w-full gap-4 flex-wrap"):
        wm = stats.get("working", {})
        _card("Working Keys",    wm.get("total_active_keys", 0),  "bolt",        "bg-yellow-50")
        _card("Messages",        stats.get("total_messages", 0),   "chat",        "bg-blue-50")
        _card("Semantic Facts",  stats.get("total_facts", 0),      "psychology",  "bg-purple-50")
        _card("Episodes",        stats.get("total_episodes", 0),   "history_edu", "bg-green-50")
        _card("Indexed Docs",    stats.get("indexed_documents", 0),"description", "bg-orange-50")
        _card("Chunks",          stats.get("total_chunks", 0),     "segment",     "bg-teal-50")
        _card("Knowledge Bases", stats.get("knowledge_bases", 0),  "library_books","bg-red-50")

    with ui.card().classes("w-full mt-4 bg-blue-50"):
        ui.label("Memory Architecture").classes("text-lg font-semibold mb-2")
        layers = [
            ("L1", "Working Memory",    "TTL in-process cache, per-session.  Auto-expires."),
            ("L2", "Conversation",      "Full chat history in SQLite.  Searchable, exportable."),
            ("L3", "Semantic Memory",   "Facts, preferences, knowledge stored in ChromaDB."),
            ("L4", "Episodic Memory",   "Task execution episodes with outcomes and lessons."),
            ("L5", "Knowledge / RAG",   "Named document collections — PDFs, DOCX, XLSX, etc."),
        ]
        for layer, name, desc in layers:
            with ui.row().classes("items-start gap-3 py-1"):
                ui.badge(layer).props("color=blue outline")
                with ui.column().classes("gap-0"):
                    ui.label(name).classes("font-semibold text-sm")
                    ui.label(desc).classes("text-xs text-gray-500")


# ──────────────────────────────────────────────────────────────────────────────
# Working memory tab
# ──────────────────────────────────────────────────────────────────────────────

def _tab_working():
    from memory.working_memory import working_memory

    container = ui.column().classes("w-full gap-2")

    def refresh():
        container.clear()
        stats = working_memory.stats()
        with container:
            with ui.row().classes("gap-4 mb-2"):
                ui.label(f"Active sessions: {stats['active_sessions']}").classes("text-sm text-gray-600")
                ui.label(f"Total keys: {stats['total_active_keys']}").classes("text-sm text-gray-600")

            sessions = working_memory.list_sessions()
            if not sessions:
                ui.label("No active working-memory sessions.").classes("text-gray-400")
                return

            for sid in sessions[:20]:
                data = working_memory.get_all(sid)
                with ui.expansion(f"Session: {sid[:16]}…  ({len(data)} keys)",
                                  icon="memory").classes("w-full"):
                    if data:
                        cols = [
                            {"name": "key",   "label": "Key",   "field": "key"},
                            {"name": "value", "label": "Value", "field": "value"},
                        ]
                        rows = [{"key": k, "value": str(v)[:120]} for k, v in data.items()]
                        ui.table(columns=cols, rows=rows, row_key="key").classes("w-full text-sm")
                    else:
                        ui.label("(empty)").classes("text-gray-400 text-sm")

    with ui.row().classes("items-center gap-2 mb-3"):
        ui.label("Live Working Memory").classes("text-lg font-semibold")
        ui.button(icon="refresh", on_click=refresh).props("flat round dense")
        ui.button("Prune Expired", icon="cleaning_services",
                  on_click=lambda: (working_memory.prune(), refresh())).props("flat dense").classes("text-orange-600")

    refresh()


# ──────────────────────────────────────────────────────────────────────────────
# Conversations tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_conversations(user_id: int):
    from memory.memory_service import memory_service

    search_inp = ui.input("Search messages…").classes("w-full").props("outlined dense clearable")
    container = ui.column().classes("w-full gap-2")

    async def load(search: str = ""):
        rows = await memory_service.get_conversations(user_id, limit=100, search=search)
        container.clear()
        with container:
            if not rows:
                ui.label("No conversation history found.").classes("text-gray-400")
                return
            cols = [
                {"name": "ts",      "label": "Time",    "field": "created_at",  "sortable": True},
                {"name": "thread",  "label": "Thread",  "field": "thread_short"},
                {"name": "role",    "label": "Role",    "field": "role"},
                {"name": "preview", "label": "Content", "field": "preview"},
            ]
            tbl_rows = [
                {
                    "created_at":    r["created_at"][:19],
                    "thread_short":  r["thread_id"][:12] + "…",
                    "role":          r["role"],
                    "preview":       r["content"][:100],
                }
                for r in rows
            ]
            ui.table(
                columns=cols,
                rows=tbl_rows,
                row_key="ts",
                pagination={"rowsPerPage": 20},
            ).classes("w-full text-sm")

    async def on_search():
        await load(search_inp.value or "")

    search_inp.on("keyup.enter", lambda: asyncio.ensure_future(on_search()))
    ui.button("Search", icon="search", on_click=on_search).props("flat dense").classes("text-blue-600")

    await load()


# ──────────────────────────────────────────────────────────────────────────────
# Semantic Memory tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_semantic(user_id: int):
    from memory.memory_service import memory_service

    type_filter = ui.select(
        label="Type filter",
        options=["all", "fact", "preference", "knowledge"],
        value="all",
    ).props("outlined dense").classes("w-48")
    container = ui.column().classes("w-full gap-2")

    async def load():
        mt = type_filter.value if type_filter.value != "all" else None
        facts = await memory_service.list_facts(user_id, limit=200, memory_type=mt)
        container.clear()
        with container:
            if not facts:
                ui.label("No semantic memories stored yet.").classes("text-gray-400")
                return

            cols = [
                {"name": "type",       "label": "Type",       "field": "memory_type"},
                {"name": "content",    "label": "Content",    "field": "preview"},
                {"name": "confidence", "label": "Confidence", "field": "confidence"},
                {"name": "source",     "label": "Source",     "field": "source"},
                {"name": "created",    "label": "Created",    "field": "created_at"},
                {"name": "actions",    "label": "",           "field": "memory_id"},
            ]

            rows = []
            for f in facts:
                rows.append({
                    "memory_id":   f["memory_id"],
                    "memory_type": f["memory_type"],
                    "preview":     f["content"][:120],
                    "confidence":  f"{f['confidence']:.2f}",
                    "source":      f.get("source", ""),
                    "created_at":  f["created_at"][:10],
                })

            with ui.table(
                columns=cols,
                rows=rows,
                row_key="memory_id",
                pagination={"rowsPerPage": 20},
            ).classes("w-full text-sm") as tbl:
                tbl.add_slot("body-cell-actions", """
                    <q-td :props="props">
                        <q-btn flat dense icon="delete" color="red"
                               @click="$emit('delete', props.row.memory_id)" />
                    </q-td>
                """)
                tbl.on("delete", lambda e: asyncio.ensure_future(
                    _delete_fact(e.args, user_id, load)
                ))

    async def _delete_fact(memory_id, uid, reload_fn):
        from memory.memory_service import memory_service as ms
        await ms.delete_fact(memory_id)
        ui.notify("Fact archived.", type="positive")
        await reload_fn()

    with ui.row().classes("items-center gap-2 mb-2"):
        type_filter.on("update:model-value", lambda _: asyncio.ensure_future(load()))
        ui.button(icon="refresh", on_click=load).props("flat round dense")

        async def add_fact_dialog():
            with ui.dialog() as dlg, ui.card().classes("w-96"):
                ui.label("Add Fact").classes("font-semibold mb-2")
                fact_inp = ui.textarea("Fact content").classes("w-full").props("outlined rows=3")
                type_inp = ui.select(["fact", "preference", "knowledge"],
                                     label="Type",
                                     value="fact").props("outlined dense").classes("w-full mt-2")
                async def save():
                    txt = fact_inp.value.strip()
                    if txt:
                        await memory_service.store_fact(user_id, txt, memory_type=type_inp.value, source="manual")
                        ui.notify("Fact stored.", type="positive")
                        dlg.close()
                        await load()
                with ui.row().classes("gap-2 mt-3 justify-end"):
                    ui.button("Cancel", on_click=dlg.close).props("flat dense")
                    ui.button("Save", icon="save", on_click=save).classes("bg-blue-600 text-white").props("dense")
            dlg.open()

        ui.button("Add Fact", icon="add", on_click=add_fact_dialog).classes("bg-blue-600 text-white").props("dense")

    await load()


# ──────────────────────────────────────────────────────────────────────────────
# Episodic Memory tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_episodic(user_id: int):
    from memory.episodic_memory import episodic_memory

    quality_filter = ui.select(
        label="Outcome filter",
        options=["all", "success", "failure", "partial", "neutral"],
        value="all",
    ).props("outlined dense").classes("w-48")
    container = ui.column().classes("w-full gap-2")

    async def load():
        q = quality_filter.value if quality_filter.value != "all" else None
        episodes = await episodic_memory.list_episodes(user_id, limit=100, outcome_quality=q)
        stats = await episodic_memory.stats(user_id)
        container.clear()
        with container:
            # Stats chips
            with ui.row().classes("gap-2 mb-3"):
                by_q = stats.get("by_quality", {})
                for q_name, cnt in by_q.items():
                    color = {"success": "positive", "failure": "negative",
                             "partial": "warning", "neutral": "grey"}.get(q_name, "grey")
                    ui.badge(f"{q_name}: {cnt}").props(f"color={color} rounded")

            if not episodes:
                ui.label("No episodes recorded yet.").classes("text-gray-400")
                return

            cols = [
                {"name": "created",  "label": "Date",     "field": "created_at",      "sortable": True},
                {"name": "task",     "label": "Task",      "field": "task_preview"},
                {"name": "outcome",  "label": "Outcome",   "field": "outcome_preview"},
                {"name": "quality",  "label": "Quality",   "field": "outcome_quality"},
                {"name": "agent",    "label": "Agent",     "field": "agent_id"},
            ]
            rows = [
                {
                    "episode_id":      ep["episode_id"],
                    "created_at":      ep["created_at"][:10],
                    "task_preview":    ep["task"][:80],
                    "outcome_preview": ep["outcome"][:80],
                    "outcome_quality": ep["outcome_quality"],
                    "agent_id":        ep.get("agent_id", "")[:16],
                }
                for ep in episodes
            ]
            ui.table(
                columns=cols,
                rows=rows,
                row_key="episode_id",
                pagination={"rowsPerPage": 20},
            ).classes("w-full text-sm")

    quality_filter.on("update:model-value", lambda _: asyncio.ensure_future(load()))
    with ui.row().classes("items-center gap-2 mb-2"):
        ui.button(icon="refresh", on_click=load).props("flat round dense")

    await load()


# ──────────────────────────────────────────────────────────────────────────────
# Analytics tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_analytics(user_id: int):
    from memory.memory_service import memory_service

    daily = await memory_service.get_daily_stats(days=30)
    stats = await memory_service.get_stats(user_id)

    with ui.row().classes("w-full gap-4 flex-wrap"):
        for label, val in [
            ("Total Messages",   stats.get("total_messages", 0)),
            ("Semantic Facts",   stats.get("total_facts", 0)),
            ("Episodes",         stats.get("total_episodes", 0)),
            ("Indexed Documents",stats.get("indexed_documents", 0)),
            ("Total Chunks",     stats.get("total_chunks", 0)),
        ]:
            with ui.card().classes("flex-1 min-w-36 bg-gray-50"):
                ui.label(str(val)).classes("text-2xl font-bold text-blue-700")
                ui.label(label).classes("text-xs text-gray-500")

    if daily:
        with ui.card().classes("w-full mt-4"):
            ui.label("Messages per Day (last 30 days)").classes("font-semibold mb-2")
            chart_data = {
                "chart": {"type": "bar"},
                "title": {"text": ""},
                "xAxis": {"categories": [r["day"] for r in daily]},
                "yAxis": {"title": {"text": "Messages"}},
                "series": [{"name": "Messages", "data": [r["cnt"] for r in daily]}],
                "credits": {"enabled": False},
            }
            ui.highchart(chart_data).classes("w-full h-64")
    else:
        ui.label("No conversation data yet to chart.").classes("text-gray-400 mt-4")

    # Working memory live stats
    from memory.working_memory import working_memory
    wm = working_memory.stats()
    with ui.card().classes("w-full mt-4"):
        ui.label("Working Memory (Live)").classes("font-semibold mb-2")
        with ui.row().classes("gap-4"):
            ui.label(f"Active sessions: {wm['active_sessions']}").classes("text-sm")
            ui.label(f"Active keys: {wm['total_active_keys']}").classes("text-sm")
            ui.label(f"Total stored: {wm['total_stored_keys']}").classes("text-sm")


# ──────────────────────────────────────────────────────────────────────────────
# Policies tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_policies():
    from memory.memory_service import memory_service

    container = ui.column().classes("w-full gap-2")

    async def load():
        policies = await memory_service.list_policies()
        container.clear()
        with container:
            if not policies:
                ui.label("No retention policies defined.").classes("text-gray-400")
            else:
                cols = [
                    {"name": "name",       "label": "Name",         "field": "name"},
                    {"name": "type",       "label": "Memory Type",  "field": "memory_type"},
                    {"name": "days",       "label": "Retain (days)","field": "retention_days"},
                    {"name": "max",        "label": "Max Items",    "field": "max_items"},
                    {"name": "class",      "label": "Classification","field": "classification"},
                    {"name": "archive",    "label": "Auto-archive", "field": "auto_archive"},
                    {"name": "delete",     "label": "Auto-delete",  "field": "auto_delete"},
                ]
                rows = [
                    {
                        "policy_id":    p["policy_id"],
                        "name":         p["name"],
                        "memory_type":  p["memory_type"],
                        "retention_days": p["retention_days"],
                        "max_items":    p["max_items"] or "∞",
                        "classification": p["classification"],
                        "auto_archive": "Yes" if p["auto_archive"] else "No",
                        "auto_delete":  "Yes" if p["auto_delete"] else "No",
                    }
                    for p in policies
                ]
                ui.table(columns=cols, rows=rows, row_key="policy_id").classes("w-full text-sm")

    async def add_policy_dialog():
        with ui.dialog() as dlg, ui.card().classes("w-96"):
            ui.label("New Retention Policy").classes("font-semibold mb-3")
            name_inp    = ui.input("Policy name").props("outlined dense").classes("w-full")
            type_inp    = ui.select(["conversation","semantic","episodic","working","rag"],
                                    label="Memory type",
                                    value="conversation").props("outlined dense").classes("w-full mt-2")
            days_inp    = ui.number("Retention days", value=90, min=1).props("outlined dense").classes("w-full mt-2")
            class_inp   = ui.select(["public","internal","confidential","restricted"],
                                    label="Classification",
                                    value="internal").props("outlined dense").classes("w-full mt-2")
            archive_chk = ui.checkbox("Auto-archive when expired")
            delete_chk  = ui.checkbox("Auto-delete when expired")

            async def save():
                await memory_service.upsert_policy(
                    name=name_inp.value.strip(),
                    memory_type=type_inp.value,
                    retention_days=int(days_inp.value),
                    auto_archive=archive_chk.value,
                    auto_delete=delete_chk.value,
                    classification=class_inp.value,
                )
                ui.notify("Policy saved.", type="positive")
                dlg.close()
                await load()

            with ui.row().classes("gap-2 mt-4 justify-end"):
                ui.button("Cancel", on_click=dlg.close).props("flat dense")
                ui.button("Save", on_click=save).classes("bg-blue-600 text-white").props("dense")
        dlg.open()

    with ui.row().classes("items-center gap-2 mb-2"):
        ui.label("Retention Policies").classes("text-lg font-semibold")
        ui.button(icon="refresh", on_click=load).props("flat round dense")
        ui.button("New Policy", icon="add", on_click=add_policy_dialog).classes("bg-blue-600 text-white").props("dense")

    await load()


# ──────────────────────────────────────────────────────────────────────────────
# Audit Log tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_audit():
    from memory.memory_service import memory_service

    type_filter = ui.select(
        label="Memory type",
        options=["all", "working", "conversation", "semantic", "episodic", "rag"],
        value="all",
    ).props("outlined dense").classes("w-48")
    container = ui.column().classes("w-full")

    async def load():
        mt = type_filter.value if type_filter.value != "all" else None
        logs = await memory_service.get_audit_log(limit=200, memory_type=mt)
        container.clear()
        with container:
            if not logs:
                ui.label("No memory audit events.").classes("text-gray-400")
                return
            cols = [
                {"name": "ts",     "label": "Time",        "field": "timestamp",   "sortable": True},
                {"name": "action", "label": "Action",      "field": "action"},
                {"name": "type",   "label": "Memory Type", "field": "memory_type"},
                {"name": "obj",    "label": "Object ID",   "field": "object_id"},
                {"name": "agent",  "label": "Agent",       "field": "agent_id"},
            ]
            rows = [
                {
                    "timestamp":   l["timestamp"][:19],
                    "action":      l["action"],
                    "memory_type": l["memory_type"],
                    "object_id":   l.get("object_id", "")[:20],
                    "agent_id":    l.get("agent_id", "")[:20],
                }
                for l in logs
            ]
            ui.table(
                columns=cols,
                rows=rows,
                row_key="timestamp",
                pagination={"rowsPerPage": 20},
            ).classes("w-full text-sm")

    type_filter.on("update:model-value", lambda _: asyncio.ensure_future(load()))
    with ui.row().classes("items-center gap-2 mb-2"):
        ui.button(icon="refresh", on_click=load).props("flat round dense")

    await load()


# ──────────────────────────────────────────────────────────────────────────────
# Backup & Restore tab
# ──────────────────────────────────────────────────────────────────────────────

async def _tab_backup():
    from memory.memory_service import memory_service

    backup_list = ui.column().classes("w-full gap-2")

    async def refresh_list():
        backups = await memory_service.list_backups()
        backup_list.clear()
        with backup_list:
            if not backups:
                ui.label("No backups yet.").classes("text-gray-400 text-sm")
                return
            cols = [
                {"name": "filename",   "label": "File",        "field": "filename"},
                {"name": "size_mb",    "label": "Size (MB)",   "field": "size_mb"},
                {"name": "created_at", "label": "Created",     "field": "created_at"},
            ]
            ui.table(columns=cols, rows=backups, row_key="filename").classes("w-full text-sm")

    async def do_backup():
        ui.notify("Creating backup…")
        path = await memory_service.create_backup()
        ui.notify(f"Backup created: {path}", type="positive", timeout=8000)
        await refresh_list()

    async def restore_dialog():
        backups = await memory_service.list_backups()
        if not backups:
            ui.notify("No backups available.", type="warning")
            return
        options = {b["filename"]: b["path"] for b in backups}
        with ui.dialog() as dlg, ui.card().classes("w-96"):
            ui.label("Restore from Backup").classes("font-semibold mb-3")
            sel = ui.select(list(options.keys()), label="Select backup").props("outlined dense").classes("w-full")
            ui.label("Warning: this will overwrite current storage!").classes("text-red-500 text-xs mt-2")

            async def confirm():
                path = options.get(sel.value, "")
                if path:
                    ok = await memory_service.restore_backup(path)
                    if ok:
                        ui.notify("Restore complete. Restart the platform.", type="positive")
                    else:
                        ui.notify("Restore failed.", type="negative")
                dlg.close()

            with ui.row().classes("gap-2 mt-4 justify-end"):
                ui.button("Cancel", on_click=dlg.close).props("flat dense")
                ui.button("Restore", icon="restore", on_click=confirm).classes("bg-red-600 text-white").props("dense")
        dlg.open()

    with ui.card().classes("w-full bg-blue-50"):
        ui.label("Backup & Restore").classes("text-lg font-semibold mb-2")
        ui.label(
            "One-click backup creates a ZIP of all storage: database, vectors, documents, and audit logs."
        ).classes("text-sm text-gray-600 mb-3")
        with ui.row().classes("gap-3"):
            ui.button("Create Backup Now", icon="backup", on_click=do_backup).classes("bg-blue-600 text-white").props("dense")
            ui.button("Restore from Backup", icon="restore", on_click=restore_dialog).classes("bg-orange-600 text-white").props("dense")

    with ui.card().classes("w-full mt-4"):
        with ui.row().classes("items-center gap-2 mb-2"):
            ui.label("Existing Backups").classes("font-semibold")
            ui.button(icon="refresh", on_click=refresh_list).props("flat round dense")
        await refresh_list()


# ──────────────────────────────────────────────────────────────────────────────
# Main page
# ──────────────────────────────────────────────────────────────────────────────

@ui.page("/memory")
async def memory_center_page():
<<<<<<< HEAD
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("memory"):
        return

=======
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
>>>>>>> origin/main
    nav_bar("memory")

    user_id = app.storage.user.get("user_id", 1)

    with ui.column().classes("w-full p-4 gap-2"):
        ui.label("Memory Center").classes("text-2xl font-bold text-gray-800")
        ui.label("Manage all memory layers: working, conversation, semantic, episodic, and knowledge.").classes(
            "text-sm text-gray-500 -mt-1"
        )

<<<<<<< HEAD
        _help("Memory Center", [
            "The Memory Center shows all 8 layers of the agent's memory system.",
            "Working (L1): very short-lived scratch notes during a single conversation turn.",
            "Conversations (L2): full message history — searchable across all threads.",
            "Semantic (L3): vector-indexed facts — the agent retrieves these by meaning.",
            "Episodic (L4): structured records of past tasks and their outcomes.",
            "User Profile (L6): the agent's persistent understanding of who you are.",
            "Domain Knowledge (L8): expert knowledge added manually or via training.",
        ], tips=[
            "Delete stale L3 semantic facts if the agent is retrieving outdated information.",
            "L6 User Profile is how the agent personalises responses over time — review it periodically.",
            "Use the Backup & Restore tab before making large-scale changes to memory.",
        ])

=======
>>>>>>> origin/main
        with ui.tabs().classes("w-full") as tabs:
            t_overview  = ui.tab("overview",     label="Overview",     icon="dashboard")
            t_working   = ui.tab("working",      label="Working",      icon="bolt")
            t_convo     = ui.tab("conversations",label="Conversations", icon="chat")
            t_semantic  = ui.tab("semantic",     label="Semantic",     icon="psychology")
            t_episodic  = ui.tab("episodic",     label="Episodic",     icon="history_edu")
            t_analytics = ui.tab("analytics",    label="Analytics",    icon="bar_chart")
            t_policies  = ui.tab("policies",     label="Policies",     icon="policy")
            t_audit     = ui.tab("audit",        label="Audit Log",    icon="fact_check")
            t_backup    = ui.tab("backup",       label="Backup",       icon="backup")

        with ui.tab_panels(tabs, value=t_overview).classes("w-full mt-2"):
            with ui.tab_panel(t_overview):
                await _tab_overview(user_id)
            with ui.tab_panel(t_working):
                _tab_working()
            with ui.tab_panel(t_convo):
                await _tab_conversations(user_id)
            with ui.tab_panel(t_semantic):
                await _tab_semantic(user_id)
            with ui.tab_panel(t_episodic):
                await _tab_episodic(user_id)
            with ui.tab_panel(t_analytics):
                await _tab_analytics(user_id)
            with ui.tab_panel(t_policies):
                await _tab_policies()
            with ui.tab_panel(t_audit):
                await _tab_audit()
            with ui.tab_panel(t_backup):
                await _tab_backup()
