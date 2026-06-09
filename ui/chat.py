"""Enterprise Agentic Workspace — parallel-session chat interface."""

from __future__ import annotations

import asyncio
import json
import time
import uuid

from nicegui import ui, app

from agents.graph import agent_graph
from agents.state import initial_state
from agents.approval_node import get_pending_approvals
from memory.long_term import long_term_memory
from memory.working_memory import working_memory
from audit.audit_logger import audit_logger
from models.ollama_client import ollama_client
from database.init_db import get_connection


def _require_auth() -> bool:
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


async def _fetch_recent_tasks(user_id: int, limit: int = 8) -> list[str]:
    """Return up to *limit* distinct recent user messages for the quick-start panel."""
    async with get_connection() as db:
        cur = await db.execute(
            """SELECT content FROM chat_history
               WHERE user_id=? AND role='user'
                 AND length(content) > 4 AND length(content) < 220
               ORDER BY created_at DESC
               LIMIT 60""",
            (user_id,),
        )
        rows = await cur.fetchall()
    seen: set = set()
    tasks: list[str] = []
    for r in rows:
        txt = (r["content"] or "").strip()
        key = txt.lower()
        if key and key not in seen:
            seen.add(key)
            tasks.append(txt)
        if len(tasks) >= limit:
            break
    return tasks


async def _delete_thread(thread_id: str) -> None:
    """Permanently remove all messages for a thread from chat_history."""
    async with get_connection() as db:
        await db.execute("DELETE FROM chat_history WHERE thread_id=?", (thread_id,))
        await db.commit()


async def _fetch_sessions(user_id: int, limit: int = 40) -> list[dict]:
    async with get_connection() as db:
        cur = await db.execute(
            """SELECT c.thread_id,
                      (SELECT content FROM chat_history
                       WHERE thread_id = c.thread_id AND role = 'user'
                       ORDER BY created_at LIMIT 1) AS title,
                      MAX(c.created_at) AS last_msg,
                      COUNT(*) AS msg_count
               FROM chat_history c
               WHERE c.user_id = ?
               GROUP BY c.thread_id
               ORDER BY last_msg DESC
               LIMIT ?""",
            (user_id, limit),
        )
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@ui.page("/chat")
async def chat_page():
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
    nav_bar("chat")

    session_id = app.storage.user.get("session_id", "")
    user_id    = app.storage.user.get("user_id", 0)
    username   = app.storage.user.get("username", "user")
    role       = app.storage.user.get("role", "viewer")
    workspace  = app.storage.user.get("workspace", "default")

    # Fetch user quota for parallel session limit
    max_parallel = 3
    try:
        from auth.rbac import rbac_engine
        _quota = await rbac_engine.get_quota(user_id)
        max_parallel = _quota.get("max_concurrent_sessions", 3)
    except Exception:
        pass

    # Load models & agents
    models = await ollama_client.list_models()
    from agents.agent_definition import list_agent_definitions
    custom_agents = await list_agent_definitions()

    agent_opts: dict[str, str] = {
        "":               "Auto (smart routing)",
        "researcher":     "Researcher",
        "coder":          "Coder",
        "document_agent": "Document Agent",
        "ansa_agent":     "ANSA Engineer",
    }
    # Exclude the ANSA plugin if it was saved to DB (already listed above as built-in)
    _ansa_builtin_ids = {"ansa-engineer-v1"}
    for ca in custom_agents:
        if ca["agent_id"] not in _ansa_builtin_ids:
            agent_opts[ca["agent_id"]] = ca["name"]

    # Add saved multi-agent workflows — shown as "▶ <name> (pipeline)"
    try:
        from workflows.storage import workflow_storage
        _wf_list = await workflow_storage.list_all()
        for _wf in _wf_list:
            agent_opts[f"wf_{_wf['workflow_id']}"] = f"▶ {_wf['name']} (pipeline)"
    except Exception:
        pass

    model_opts: dict[str, str] = {"": "Default (auto)"}
    for m in models:
        model_opts[m] = m

    sessions: list[dict] = await _fetch_sessions(user_id)

    # ── parallel panel registry ────────────────────────────────────────────
    open_panels: list[dict] = []      # each entry holds all state + UI refs
    active_idx: list[int]   = [0]     # mutable int wrapper

    _PHASE = {
        "idle":     ("fiber_manual_record", "#475569",  "Ready"),
        "thinking": ("pending",             "#fbbf24",  "Thinking…"),
        "planning": ("account_tree",        "#60a5fa",  "Planning…"),
        "running":  ("play_circle",         "#3b82f6",  "Running…"),
        "done":     ("check_circle",        "#34d399",  "Done"),
        "error":    ("error",               "#f87171",  "Error"),
        "waiting":  ("hourglass_top",       "#fb923c",  "Awaiting approval"),
    }
    _NODE_START: dict[str, tuple] = {
        "memory_load":        ("psychology",       "Loading memory…",      "thinking"),
        "planner":            ("account_tree",      "Planning…",            "planning"),
        "researcher":         ("search",            "Researching…",         "running"),
        "coder":              ("code",              "Writing code…",        "running"),
        "document_agent":     ("description",       "Analyzing documents…", "running"),
        "custom_agent":       ("smart_toy",         "Agent running…",       "running"),
        "ansa_agent":         ("engineering",       "ANSA Agent running…",  "running"),
        "response_formatter": ("format_align_left", "Formatting response…", "running"),
        "memory_save":        ("save",              "Saving memory…",       "running"),
    }
    _NODE_END: dict[str, tuple] = {
        "memory_load":        ("psychology",       "Memory loaded"),
        "planner":            ("account_tree",     "Plan ready"),
        "researcher":         ("search",           "Research done"),
        "coder":              ("code",             "Code ready"),
        "document_agent":     ("description",      "Documents analyzed"),
        "custom_agent":       ("smart_toy",        "Agent done"),
        "ansa_agent":         ("engineering",      "ANSA Agent done"),
        "response_formatter": ("format_align_left","Response ready"),
        "memory_save":        ("save",             "Memory saved"),
    }

    # ── CSS: VS Code–style animations ─────────────────────────────────────────
    ui.add_head_html("""
<style>
@keyframes _td_bounce {
  0%,80%,100%{transform:scale(.55);opacity:.35}
  40%{transform:scale(1);opacity:1}
}
.thinking-dot{animation:_td_bounce 1.4s infinite ease-in-out}
.td1{animation-delay:.18s}
.td2{animation-delay:.36s}
@keyframes _msg_in {
  from{opacity:0;transform:translateY(6px)}
  to{opacity:1;transform:translateY(0)}
}
.vsc-msg{animation:_msg_in .18s ease-out}
@keyframes _appr_ring {
  0%,100%{box-shadow:0 0 0 0 rgba(251,191,36,.35)}
  60%{box-shadow:0 0 0 9px rgba(251,191,36,0)}
}
.appr-card{animation:_appr_ring 2.2s infinite}
</style>
""")

    # ═══════════════════════════════════════════════════════════════════
    # PAGE LAYOUT
    # ═══════════════════════════════════════════════════════════════════
    with ui.element("div").classes("w-full flex overflow-hidden").style(
        "height:calc(100vh - 52px);background:#070c18;"
    ):
        with ui.splitter(value=18).classes("w-full h-full") as outer:

            # ── LEFT: session sidebar ──────────────────────────────────────
            with outer.before:
                with ui.column().classes("w-full h-full flex flex-col overflow-hidden").style(
                    "background:#070c18;border-right:1px solid #1e293b;"
                ):
                    with ui.row().classes("px-3 pt-3 pb-2 items-center gap-2 w-full flex-shrink-0"):
                        ui.label("CHATS").style(
                            "font-size:.65rem;font-weight:700;color:#475569;"
                            "letter-spacing:.1em;flex:1;"
                        )
                        ui.button(
                            icon="add",
                            on_click=lambda: asyncio.ensure_future(_new_panel()),
                        ).props("flat dense round").style("color:#475569;").tooltip("New chat")

                    search_inp = ui.input(
                        placeholder="Search chats…",
                        on_change=lambda e: _render_sidebar(e.value or ""),
                    ).props("outlined dense dark").classes("mx-3 mb-2 flex-shrink-0")

                    with ui.scroll_area().classes("flex-1 w-full"):
                        sess_col = ui.column().classes("w-full gap-0 px-2 pb-4")

            # ── CENTER + RIGHT ─────────────────────────────────────────────
            with outer.after:
                with ui.splitter(value=72).classes("w-full h-full") as inner:

                    # ── CENTER: tab bar + panel stack ──────────────────────
                    with inner.before:
                        with ui.column().classes("w-full h-full flex flex-col overflow-hidden").style(
                            "background:#0d1117;"
                        ):
                            # ── Tab bar ────────────────────────────────────
                            with ui.row().classes(
                                "w-full flex-shrink-0 items-center gap-0 overflow-x-auto"
                            ).style(
                                "min-height:36px;background:#070c18;"
                                "border-bottom:1px solid #1e293b;"
                            ):
                                tab_bar = ui.row().classes("items-center gap-0 flex-1")
                                add_tab_btn = ui.button(
                                    icon="add",
                                    on_click=lambda: asyncio.ensure_future(_new_panel()),
                                ).props("flat dense round").style("color:#3b82f6;margin:0 4px;").tooltip(
                                    f"New parallel session (max {max_parallel})"
                                )

                            # ── Panel container ────────────────────────────
                            panels_container = ui.element("div").classes(
                                "flex-1 w-full overflow-hidden flex flex-col"
                            )

                    # ── RIGHT: activity panel ──────────────────────────────
                    with inner.after:
                        with ui.column().classes("w-full h-full flex flex-col overflow-hidden right-panel"):
                            with ui.tabs().classes("w-full flex-shrink-0") as rtabs:
                                tab_info      = ui.tab("Info",      icon="info")
                                tab_activity  = ui.tab("Activity",  icon="bolt")
                                tab_metrics   = ui.tab("Metrics",   icon="monitoring")
                                tab_approvals = ui.tab("Approvals", icon="approval")

                            with ui.tab_panels(rtabs, value=tab_info).classes(
                                "flex-1 overflow-hidden w-full"
                            ):
                                # INFO tab
                                with ui.tab_panel(tab_info).classes(
                                    "p-3 overflow-y-auto h-full flex flex-col gap-2"
                                ):
                                    with ui.element("div").style(
                                        "background:#0f1624;border:1px solid #1e293b;"
                                        "border-radius:10px;padding:12px;"
                                    ):
                                        ui.label("SESSION").style(
                                            "font-size:.6rem;font-weight:700;color:#475569;"
                                            "letter-spacing:.1em;"
                                        )
                                        thread_lbl = ui.label("—").style(
                                            "font-size:.7rem;font-family:monospace;"
                                            "color:#94a3b8;word-break:break-all;margin-top:4px;"
                                        )
                                    with ui.element("div").style(
                                        "background:#0f1624;border:1px solid #1e293b;"
                                        "border-radius:10px;padding:12px;"
                                    ):
                                        ui.label("TASK").style(
                                            "font-size:.6rem;font-weight:700;color:#475569;letter-spacing:.1em;"
                                        )
                                        task_lbl = ui.label("—").style(
                                            "font-size:.72rem;color:#94a3b8;margin-top:4px;word-break:break-word;"
                                        )
                                    with ui.element("div").style(
                                        "background:#0f1624;border:1px solid #1e293b;"
                                        "border-radius:10px;padding:12px;"
                                    ):
                                        ui.label("AGENT").style(
                                            "font-size:.6rem;font-weight:700;color:#475569;letter-spacing:.1em;"
                                        )
                                        active_agent_lbl = ui.label("Auto").style(
                                            "font-size:.85rem;font-weight:600;color:#60a5fa;margin-top:4px;"
                                        )
                                        active_model_lbl = ui.label("Default").style(
                                            "font-size:.72rem;color:#475569;"
                                        )
                                    with ui.expansion("Pending Approvals", icon="approval").classes("w-full"):
                                        approval_quick_col = ui.column().classes("w-full gap-2 pt-2")
                                        no_appr_quick = ui.label("None pending").style(
                                            "font-size:.72rem;color:#475569;"
                                        )

                                # ACTIVITY tab
                                with ui.tab_panel(tab_activity).classes("p-3 overflow-y-auto h-full"):
                                    with ui.row().classes("items-center gap-2 mb-3 pb-2 w-full").style(
                                        "border-bottom:1px solid #1e293b;"
                                    ):
                                        phase_dot = ui.icon("circle", size="0.75rem").style("color:#475569;")
                                        phase_lbl = ui.label("Idle").style(
                                            "font-size:.72rem;font-weight:600;color:#475569;"
                                        )
                                    ui.label("TIMELINE").style(
                                        "font-size:.6rem;font-weight:700;color:#475569;"
                                        "letter-spacing:.1em;margin-bottom:6px;"
                                    )
                                    events_col = ui.column().classes("w-full gap-1 mb-3")
                                    with events_col:
                                        ui.label("No events yet.").style(
                                            "font-size:.72rem;color:#475569;font-style:italic;"
                                        )
                                    ui.separator()
                                    ui.label("MEMORY").style(
                                        "font-size:.6rem;font-weight:700;color:#475569;"
                                        "letter-spacing:.1em;margin:12px 0 6px;"
                                    )
                                    mem_ret_lbl = ui.label("Retrieved: 0").style("font-size:.72rem;color:#94a3b8;")
                                    mem_sem_lbl = ui.label("Semantic: 0").style("font-size:.72rem;color:#94a3b8;")
                                    mem_epi_lbl = ui.label("Episodic: 0").style("font-size:.72rem;color:#94a3b8;")

                                # METRICS tab
                                with ui.tab_panel(tab_metrics).classes("p-3 overflow-y-auto h-full"):
                                    ui.label("LAST RESPONSE").style(
                                        "font-size:.6rem;font-weight:700;color:#475569;"
                                        "letter-spacing:.1em;margin-bottom:8px;"
                                    )
                                    def _mrow(label: str) -> ui.label:
                                        with ui.row().classes("w-full justify-between items-center py-1.5").style(
                                            "border-bottom:1px solid #1e293b;"
                                        ):
                                            ui.label(label).style("font-size:.72rem;color:#475569;")
                                            v = ui.label("—").style(
                                                "font-size:.72rem;font-family:monospace;"
                                                "font-weight:600;color:#60a5fa;"
                                            )
                                        return v
                                    latency_lbl  = _mrow("Latency")
                                    tok_lbl      = _mrow("Tokens (est.)")
                                    tool_cnt_lbl = _mrow("Tool calls")

                                # APPROVALS tab
                                with ui.tab_panel(tab_approvals).classes("p-3 overflow-y-auto h-full"):
                                    approvals_full_col = ui.column().classes("w-full gap-3")
                                    no_appr_full = ui.label("No pending approvals.").style(
                                        "font-size:.85rem;color:#475569;"
                                    )

    # ═══════════════════════════════════════════════════════════════════
    # RIGHT-PANEL HELPERS  (reflect active panel's state)
    # ═══════════════════════════════════════════════════════════════════

    def _sync_right_panel():
        """Refresh right-panel labels from the currently active panel."""
        if not open_panels:
            return
        p = open_panels[active_idx[0]]
        s = p["_s"]
        a = p["_act"]
        thread_lbl.text        = s["thread_id"][:20] + "…"
        task_lbl.text          = s.get("last_task", "—")[:80]
        active_agent_lbl.text  = s.get("agent_label", "Auto")
        active_model_lbl.text  = s.get("model_label", "Default")
        # Redraw events
        events_col.clear()
        with events_col:
            if not a["events"]:
                ui.label("No events yet.").style("font-size:.72rem;color:#475569;font-style:italic;")
            else:
                STATUS_COL = {
                    "running": "#3b82f6", "done": "#10b981",
                    "error": "#ef4444",   "waiting": "#f59e0b",
                }
                for ev in a["events"][-14:]:
                    c = STATUS_COL.get(ev["status"], "#475569")
                    with ui.row().classes("w-full items-start gap-2 py-0.5"):
                        ui.icon(ev["icon"], size="0.85rem").style(
                            f"color:{c};flex-shrink:0;margin-top:2px;"
                        )
                        ui.label(ev["label"]).style(
                            "font-size:.72rem;color:#94a3b8;line-height:1.3;word-break:break-word;"
                        )
        m = a["memory"]
        mem_ret_lbl.text = f"Retrieved: {m['retrieved']}"
        mem_sem_lbl.text = f"Semantic: {m['semantic']}"
        mem_epi_lbl.text = f"Episodic: {m['episodic']}"
        met = a["metrics"]
        latency_lbl.text  = f"{met['latency_ms']} ms"
        tok_lbl.text      = str(met["tokens"])
        tool_cnt_lbl.text = str(met["tool_calls"])
        ico, col, txt = _PHASE.get(s.get("phase", "idle"), ("circle", "text-gray-400", "Idle"))
        phase_dot.name  = ico
        phase_dot.classes(replace=col)
        phase_lbl.text  = txt

    # ═══════════════════════════════════════════════════════════════════
    # SIDEBAR
    # ═══════════════════════════════════════════════════════════════════

    def _render_sidebar(filter_txt: str = ""):
        active_tid = open_panels[active_idx[0]]["_s"]["thread_id"] if open_panels else ""
        sess_col.clear()
        with sess_col:
            visible = [
                s for s in sessions
                if not filter_txt or filter_txt.lower() in (s.get("title") or "").lower()
            ]
            if not visible:
                ui.label("No conversations yet.").style(
                    "font-size:.72rem;color:#475569;font-style:italic;padding:12px 8px;"
                )
                return
            for s in visible:
                title     = (s.get("title") or "Untitled")[:40]
                is_active = s["thread_id"] == active_tid
                meta      = f"{(s.get('last_msg') or '')[:10]}  ·  {s.get('msg_count', 0)} msgs"
                _bg = "background:rgba(59,130,246,.12);border-left:2px solid #3b82f6;" if is_active else ""
                with ui.element("div").style(
                    f"width:100%;padding:6px 8px 6px 12px;border-radius:8px;"
                    f"transition:background .15s;display:flex;align-items:center;gap:4px;{_bg}"
                ):
                    # Clickable text area
                    with ui.element("div").style(
                        "flex:1;min-width:0;cursor:pointer;"
                    ).on("click", lambda _e, t=s["thread_id"], tl=(s.get("title") or "Chat"):
                            asyncio.ensure_future(_load_into_active(t, tl))):
                        ui.label(title).style(
                            "font-size:.75rem;color:#e2e8f0;font-weight:500;"
                            "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:block;"
                        )
                        ui.label(meta).style("font-size:.65rem;color:#475569;margin-top:2px;")

                    # Delete button
                    async def _do_delete(tid=s["thread_id"]):
                        await _delete_thread(tid)
                        sessions.clear()
                        sessions.extend(await _fetch_sessions(user_id))
                        # Reset any open panel that was showing this thread
                        for _p in open_panels:
                            if _p["_s"]["thread_id"] == tid:
                                _p["_s"].update({
                                    "thread_id": str(uuid.uuid4()),
                                    "title": "New Chat",
                                    "msg_count": 0,
                                    "last_task": "—",
                                })
                                _p["chat_col"].clear()
                        _redraw_tab_bar()
                        _render_sidebar()
                        _sync_right_panel()
                        ui.notify("Conversation deleted.", type="positive", timeout=2000)

                    ui.button(
                        icon="delete_outline",
                        on_click=_do_delete,
                    ).props("flat dense round").style(
                        "color:#475569;min-height:unset;padding:2px;"
                        "font-size:.7rem;flex-shrink:0;"
                    ).tooltip("Delete conversation")

    # ═══════════════════════════════════════════════════════════════════
    # PANEL FACTORY
    # ═══════════════════════════════════════════════════════════════════

    def _make_panel(thread_id: str | None = None, title: str = "New Chat") -> dict:
        """Create a self-contained parallel session panel and return its state dict."""
        p: dict = {
            "_s": {
                "thread_id":   thread_id or str(uuid.uuid4()),
                "title":       title,
                "agent":       "",
                "model":       "",
                "busy":        False,
                "start_ts":    0.0,
                "msg_count":   0,
                "last_task":   "—",
                "agent_label": "Auto",
                "model_label": "Default",
                "phase":       "idle",
            },
            "_act": {
                "events":  [],
                "memory":  {"retrieved": 0, "semantic": 0, "episodic": 0},
                "metrics": {"tokens": 0, "latency_ms": 0, "tool_calls": 0},
            },
            # UI elements filled below
            "container":  None,
            "chat_col":   None,
            "chat_scroll":None,
            "user_input": None,
            "send_btn":   None,
            "status_lbl": None,
            "phase_icon": None,
            "metrics_lbl":None,
            "tab_chip":   None,
        }

        with panels_container:
            p["container"] = ui.element("div").classes(
                "flex-1 flex flex-col w-full overflow-hidden"
            ).style("background:#0d1117;")
            p["container"].set_visibility(False)
            with p["container"]:
                # message scroll area
                with ui.scroll_area().classes("flex-1 w-full"):
                    p["chat_scroll"] = None
                    p["chat_col"] = ui.column().classes("w-full px-5 pt-5 pb-3 gap-4")
                    with p["chat_col"]:
                        # welcome quick-start — populated async after panel creation
                        p["_welcome"] = ui.element("div").classes("w-full")

                # status strip
                with ui.row().classes(
                    "w-full px-4 py-1 items-center gap-2 flex-shrink-0"
                ).style("background:#070c18;border-top:1px solid #1e293b;"):
                    p["phase_icon"] = ui.icon("fiber_manual_record", size="0.75rem").style("color:#475569;")
                    p["status_lbl"] = ui.label("Ready").style(
                        "font-size:.7rem;color:#475569;flex:1;"
                    )
                    p["metrics_lbl"] = ui.label("").style(
                        "font-size:.7rem;font-family:monospace;color:#3b82f6;"
                    )

                # composer
                with ui.element("div").classes("flex-shrink-0 px-4 pb-4 pt-3").style(
                    "background:#070c18;border-top:1px solid #1e293b;"
                ):
                    with ui.row().classes("w-full gap-3 mb-3"):
                        p["agent_sel"] = ui.select(
                            options=agent_opts, value="", label="Agent",
                            on_change=lambda e, _p=p: _on_agent_change(_p, e.value),
                        ).props("outlined dense options-dense dark").classes("flex-1 text-xs")
                        p["model_sel"] = ui.select(
                            options=model_opts, value="", label="Model",
                            on_change=lambda e, _p=p: _on_model_change(_p, e.value),
                        ).props("outlined dense options-dense dark").classes("flex-1 text-xs")
                    with ui.row().classes("w-full gap-3 items-end"):
                        p["user_input"] = ui.textarea(
                            placeholder="Ask anything…   Enter = send · Shift+Enter = newline",
                        ).props("outlined autogrow rows=2 dark").classes("flex-1 text-sm")
                        p["send_btn"] = ui.button(
                            icon="send",
                            on_click=lambda _p=p: asyncio.ensure_future(_send(_p)),
                        ).props("round unelevated").style(
                            "height:40px;width:40px;"
                            "background:linear-gradient(135deg,#3b82f6,#8b5cf6);"
                            "color:white;box-shadow:0 0 16px rgba(99,102,241,.4);"
                        )

        # Keyboard shortcut for this panel
        p["user_input"].on(
            "keydown.enter",
            lambda e, _p=p: asyncio.ensure_future(_send(_p))
            if not (e.args or {}).get("shiftKey") else None,
        )

        return p

    # ═══════════════════════════════════════════════════════════════════
    # TAB BAR MANAGEMENT
    # ═══════════════════════════════════════════════════════════════════

    def _redraw_tab_bar():
        tab_bar.clear()
        with tab_bar:
            for i, p in enumerate(open_panels):
                is_active = i == active_idx[0]
                title = p["_s"]["title"][:22]
                busy  = p["_s"]["busy"]
                if is_active:
                    _style = (
                        "background:#0f1624;border-bottom:2px solid #3b82f6;"
                        "color:#60a5fa;box-shadow:inset 0 -1px 0 #3b82f6;"
                    )
                else:
                    _style = "background:transparent;color:#475569;"

                with ui.element("div").style(
                    f"display:flex;align-items:center;gap:6px;padding:7px 14px;"
                    f"cursor:pointer;font-size:.72rem;font-weight:500;"
                    f"border-right:1px solid #1e293b;min-width:100px;max-width:160px;"
                    f"transition:background .15s;{_style}"
                ).on("click", lambda _e, idx=i: asyncio.ensure_future(_activate_panel(idx))):
                    if busy:
                        ui.icon("pending", size="0.8rem").style("color:#f59e0b;flex-shrink:0;")
                    ui.label(title).style(
                        "flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
                    )
                    if len(open_panels) > 1:
                        ui.icon("close", size="0.7rem").style(
                            "color:#475569;flex-shrink:0;"
                        ).on("click.stop", lambda _e, idx=i: asyncio.ensure_future(_close_panel(idx)))

        # Disable "+" when limit reached
        add_tab_btn.set_enabled(len(open_panels) < max_parallel)

    async def _activate_panel(idx: int):
        if idx < 0 or idx >= len(open_panels):
            return
        for i, p in enumerate(open_panels):
            p["container"].set_visibility(i == idx)
        active_idx[0] = idx
        _redraw_tab_bar()
        _sync_right_panel()
        _render_sidebar()

    # ── Quick-start welcome panel ──────────────────────────────────────────

    _QUICK_COLORS = [
        ("linear-gradient(135deg,#1e3a5f,#1e40af)", "#93c5fd"),
        ("linear-gradient(135deg,#2d1b69,#4c1d95)", "#c4b5fd"),
        ("linear-gradient(135deg,#064e3b,#065f46)", "#6ee7b7"),
        ("linear-gradient(135deg,#78350f,#92400e)", "#fde68a"),
        ("linear-gradient(135deg,#155e75,#0e7490)", "#67e8f9"),
        ("linear-gradient(135deg,#831843,#9d174d)", "#fbcfe8"),
        ("linear-gradient(135deg,#1e3a3a,#134e4a)", "#99f6e4"),
        ("linear-gradient(135deg,#1c1917,#3f3632)", "#d6d3d1"),
    ]

    async def _populate_welcome(p: dict):
        """Fill the welcome slot with recent task quick-start buttons.

        Must be awaited directly (not via ensure_future) so it runs in the
        same NiceGUI client context as the caller — otherwise UI mutations
        after an async DB call lose the slot context and crash.
        """
        try:
            tasks = await _fetch_recent_tasks(user_id)
        except Exception:
            return

        welcome = p.get("_welcome")
        if not welcome:
            return

        try:
            welcome.clear()
        except RuntimeError:
            return  # panel was closed/replaced before we ran — silently skip

        try:
            with welcome:
                # ── Title ─────────────────────────────────────────────────
                with ui.column().classes("w-full items-center gap-1 pb-5"):
                    ui.label("What would you like to do today?").style(
                        "font-size:1rem;font-weight:600;color:#94a3b8;"
                    )
                    if tasks:
                        ui.label("Click a recent task to run it instantly.").style(
                            "font-size:.72rem;color:#475569;"
                        )

                # ── Recent task buttons ────────────────────────────────────
                if tasks:
                    ui.label("RECENT TASKS").style(
                        "font-size:.6rem;font-weight:700;color:#475569;"
                        "letter-spacing:.12em;margin-bottom:6px;"
                    )
                    with ui.element("div").style(
                        "display:flex;flex-wrap:wrap;gap:10px;width:100%;padding-bottom:16px;"
                    ):
                        for i, task_text in enumerate(tasks):
                            bg, fg = _QUICK_COLORS[i % len(_QUICK_COLORS)]
                            label_txt = (task_text[:60] + "…") if len(task_text) > 60 else task_text

                            def _run_task(t=task_text, _p=p):
                                _p["user_input"].value = t
                                asyncio.ensure_future(_send(_p))

                            ui.button(label_txt, on_click=_run_task).style(
                                f"background:{bg};color:{fg};"
                                "border-radius:10px;padding:8px 14px;"
                                "font-size:.78rem;font-weight:500;text-align:left;"
                                "max-width:300px;white-space:normal;line-height:1.35;"
                                "box-shadow:0 2px 8px rgba(0,0,0,.4);"
                                "border:1px solid rgba(255,255,255,.07);"
                            ).props("flat no-caps")
        except RuntimeError:
            pass  # element deleted mid-render — ignore

    async def _new_panel(thread_id: str | None = None, title: str = "New Chat"):
        if len(open_panels) >= max_parallel:
            ui.notify(
                f"Parallel session limit ({max_parallel}) reached. "
                "Close a session or ask your admin to increase the quota.",
                type="warning", timeout=4000,
            )
            return
        p = _make_panel(thread_id, title)
        open_panels.append(p)
        await _activate_panel(len(open_panels) - 1)
        # Show quick-start buttons only for genuinely new conversations.
        # Direct await keeps us in the same NiceGUI client context so UI
        # mutations are safe.
        if not thread_id:
            await _populate_welcome(p)

    async def _close_panel(idx: int):
        if len(open_panels) <= 1:
            # Single panel — save state then reset to blank
            p = open_panels[0]
            _save_tid   = p["_s"]["thread_id"]
            _save_title = p["_s"]["title"]
            if _save_tid and p["_s"].get("msg_count", 0) > 0:
                asyncio.ensure_future(long_term_memory.save_memory(
                    user_id, "last_active_thread",
                    {"thread_id": _save_tid, "title": _save_title},
                ))
            working_memory.clear_session(_save_tid)
            p["_s"].update({"thread_id": str(uuid.uuid4()), "title": "New Chat", "msg_count": 0})
            p["chat_col"].clear()
            _redraw_tab_bar()
            _sync_right_panel()
            return
        p = open_panels.pop(idx)
        _save_tid   = p["_s"]["thread_id"]
        _save_title = p["_s"]["title"]
        if _save_tid and p["_s"].get("msg_count", 0) > 0:
            asyncio.ensure_future(long_term_memory.save_memory(
                user_id, "last_active_thread",
                {"thread_id": _save_tid, "title": _save_title},
            ))
        working_memory.clear_session(_save_tid)
        p["container"].delete()
        new_active = min(idx, len(open_panels) - 1)
        await _activate_panel(new_active)

    # ═══════════════════════════════════════════════════════════════════
    # PER-PANEL HELPERS
    # ═══════════════════════════════════════════════════════════════════

    def _on_agent_change(p: dict, v: str):
        p["_s"]["agent"]       = v or ""
        p["_s"]["agent_label"] = agent_opts.get(v or "", "Auto")
        if active_idx[0] == open_panels.index(p):
            active_agent_lbl.text = p["_s"]["agent_label"]

    def _on_model_change(p: dict, v: str):
        p["_s"]["model"]       = v or ""
        p["_s"]["model_label"] = v or "Default"
        if active_idx[0] == open_panels.index(p):
            active_model_lbl.text = p["_s"]["model_label"]

    def _user_bubble(p: dict, text: str):
        with p["chat_col"]:
            with ui.element("div").classes("vsc-msg w-full flex justify-end items-end gap-2 py-1"):
                with ui.column().classes("items-end gap-1 max-w-2xl"):
                    with ui.element("div").style(
                        "background:#1c2333;color:#cdd9e5;"
                        "border:1px solid #30363d;"
                        "border-radius:12px 12px 2px 12px;"
                        "padding:9px 15px;font-size:.85rem;"
                        "white-space:pre-wrap;word-break:break-word;line-height:1.55;"
                    ):
                        ui.label(text)
                    with ui.row().classes("items-center gap-2 pr-1"):
                        ui.label(f"{username[0].upper()} · You").style(
                            "font-size:.62rem;color:#484f58;"
                        )
                        ui.button(icon="content_copy", on_click=lambda t=text: ui.run_javascript(
                            f"navigator.clipboard.writeText({json.dumps(t)})"
                        )).props("flat dense round").style(
                            "color:#484f58;font-size:.65rem;min-height:unset;padding:2px 4px;"
                        )

    def _agent_bubble_start(p: dict, agent_name: str) -> tuple:
        result: list = []
        with p["chat_col"]:
            with ui.element("div").classes("vsc-msg w-full flex justify-start items-start gap-2 py-1"):
                # Square VS Code–style icon
                with ui.element("div").style(
                    "width:26px;height:26px;border-radius:6px;flex-shrink:0;margin-top:2px;"
                    "background:#162032;border:1px solid #1f6feb;"
                    "display:flex;align-items:center;justify-content:center;"
                ):
                    ui.icon("smart_toy", size="0.85rem").style("color:#58a6ff;")
                with ui.column().classes("flex-1 max-w-3xl gap-0.5"):
                    ui.label(agent_name).style(
                        "font-size:.65rem;font-weight:600;color:#58a6ff;padding-left:2px;"
                    )
                    msg_card = ui.element("div").style(
                        "background:#161b22;border:1px solid #21262d;"
                        "border-radius:0 8px 8px 8px;padding:10px 14px;width:100%;"
                    )
                    with msg_card:
                        # Tool-call badges appear here (hidden until first tool fires)
                        tool_area = ui.column().classes("w-full gap-1 mb-2")
                        tool_area.set_visibility(False)
                        # Response text
                        stream_lbl = ui.label("").style(
                            "font-size:.85rem;color:#cdd9e5;"
                            "white-space:pre-wrap;word-break:break-word;line-height:1.6;"
                        )
                        # Thinking animation — three bouncing dots
                        thinking_row = ui.element("div").style(
                            "display:flex;align-items:center;gap:5px;padding:4px 0;"
                        )
                        with thinking_row:
                            for _i in range(3):
                                ui.element("div").classes(f"thinking-dot td{_i}").style(
                                    "width:7px;height:7px;border-radius:50%;"
                                    "background:#4b5563;"
                                )
                    p["_cur_tool_area"] = tool_area
                    p["_cur_thinking"]  = thinking_row
                    result.extend([msg_card, stream_lbl])
        return result[0], result[1]

    def _agent_bubble_finish(msg_card, stream_lbl, final_text: str):
        msg_card.clear()
        with msg_card:
            ui.markdown(final_text).classes(
                "text-sm prose prose-sm max-w-none leading-relaxed prose-invert "
                "prose-p:my-1 prose-li:my-0.5 "
                "prose-pre:bg-[#0d1117] prose-pre:text-green-400 prose-pre:rounded-xl "
                "prose-pre:text-xs prose-pre:border prose-pre:border-[#1e293b] "
                "prose-code:bg-[#1a2035] prose-code:text-cyan-400 "
                "prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded prose-code:text-xs "
                "prose-headings:font-semibold prose-headings:text-blue-300 "
                "prose-strong:text-white prose-a:text-blue-400"
            ).style("color:#e2e8f0;")

    def _set_phase(p: dict, phase: str, detail: str = ""):
        p["_s"]["phase"] = phase
        ico, col, txt = _PHASE.get(phase, ("circle", "#475569", phase))
        label = f"{txt} — {detail.replace('_', ' ')}" if detail and phase == "running" else txt
        p["phase_icon"].name = ico
        p["phase_icon"].style(f"color:{col};")
        p["status_lbl"].text = label
        p["status_lbl"].style(f"font-size:.7rem;color:{col};flex:1;")
        if open_panels and open_panels[active_idx[0]] is p:
            phase_dot.name = ico
            phase_dot.style(f"color:{col};")
            phase_lbl.text = label
            phase_lbl.style(f"font-size:.72rem;font-weight:600;color:{col};")

    def _push_ev(p: dict, icon: str, label: str, status: str = "running"):
        p["_act"]["events"].append({"icon": icon, "label": label, "status": status})
        if open_panels and open_panels[active_idx[0]] is p:
            _sync_right_panel()

    def _tool_call_card(p: dict, tool_name: str) -> None:
        """Inject a compact tool-call badge into the current agent bubble."""
        ta = p.get("_cur_tool_area")
        if not ta:
            return
        try:
            ta.set_visibility(True)
            with ta:
                with ui.element("div").style(
                    "display:flex;align-items:center;gap:7px;"
                    "background:#0d1117;border:1px solid #21262d;"
                    "border-left:3px solid #1f6feb;"
                    "border-radius:0 5px 5px 0;padding:4px 10px;"
                ):
                    ui.icon("build", size="0.72rem").style("color:#58a6ff;flex-shrink:0;")
                    ui.label("Calling").style("font-size:.68rem;color:#8b949e;")
                    ui.label(tool_name).style(
                        "font-size:.72rem;font-family:monospace;color:#79c0ff;"
                    )
                    ui.spinner("dots", size="xs").style("color:#484f58;margin-left:auto;")
        except Exception:
            pass

    # ═══════════════════════════════════════════════════════════════════
    # APPROVALS
    # ═══════════════════════════════════════════════════════════════════

    async def _refresh_approvals(p: dict | None = None):
        tid = (p["_s"]["thread_id"] if p else
               open_panels[active_idx[0]]["_s"]["thread_id"] if open_panels else session_id)
        approvals = await get_pending_approvals(tid)
        for col_el, no_lbl in [(approval_quick_col, no_appr_quick), (approvals_full_col, no_appr_full)]:
            col_el.clear()
            no_lbl.set_visibility(not approvals)
            if not approvals:
                continue
            with col_el:
                for ap in approvals:
                    with ui.card().classes("w-full bg-yellow-50 border-yellow-300 border p-2"):
                        ui.label("Approval Required").classes("text-xs font-semibold text-yellow-800")
                        ui.label(ap["description"]).classes("text-xs text-gray-700 mt-1 break-words")

                        async def _approve(tid=ap["thread_id"], rid=ap["request_id"]):
                            await agent_graph.resume(tid, "approve")
                            await audit_logger.log_approval(rid, "approve", session_id, user_id)
                            await _refresh_approvals()

                        async def _reject(tid=ap["thread_id"], rid=ap["request_id"]):
                            await agent_graph.resume(tid, "reject")
                            await audit_logger.log_approval(rid, "reject", session_id, user_id)
                            await _refresh_approvals()

                        with ui.row().classes("gap-2 mt-2"):
                            ui.button("Approve", icon="check", on_click=_approve).props("dense").classes(
                                "bg-green-600 text-white text-xs"
                            )
                            ui.button("Reject", icon="close", on_click=_reject).props("dense").classes(
                                "bg-red-600 text-white text-xs"
                            )

    async def _do_resume_and_finish(
        p: dict,
        thread_id: str,
        decision: str,
        request_id: str,
        msg_card,
        stream_lbl,
        message: str,
        start_ts: float,
        approval_el,
    ) -> None:
        """Called from inline approval Approve/Reject buttons.
        Resumes the interrupted graph, updates the chat bubble, saves history."""
        try:
            result = await agent_graph.resume(thread_id, decision)
            await audit_logger.log_approval(request_id, decision, session_id, user_id)

            if isinstance(result, dict):
                final_text = result.get("final_response", "")
            else:
                _gs = await agent_graph.get_state(thread_id)
                final_text = (_gs or {}).get("final_response", "") if _gs else ""

            if decision == "reject":
                final_text = "Action rejected. No changes were made."
            elif not final_text:
                final_text = "Done."

            _agent_bubble_finish(msg_card, stream_lbl, final_text)

            try:
                approval_el.delete()
            except Exception:
                pass

            elapsed = int((time.time() - start_ts) * 1000)
            p["_act"]["metrics"].update({
                "latency_ms": elapsed,
                "tokens": max(p["_act"]["metrics"]["tokens"], len(final_text) // 4),
            })
            _set_phase(p, "done")
            _push_ev(p, "check_circle", f"Done in {elapsed} ms", "done")
            if open_panels and open_panels[active_idx[0]] is p:
                _sync_right_panel()

            await long_term_memory.save_chat_message(
                thread_id=thread_id, session_id=thread_id,
                user_id=user_id, role="assistant", content=final_text,
            )
            await audit_logger.log_agent_action("orchestrator", message, session_id, user_id)

            if p["_s"]["msg_count"] == 0:
                p["_s"]["title"] = message[:40]
            p["_s"]["msg_count"] += 1
            p["_s"]["_interrupted"] = False

            await long_term_memory.save_memory(
                user_id, "last_active_thread",
                {"thread_id": thread_id, "title": p["_s"]["title"]},
            )
            sessions.clear()
            sessions.extend(await _fetch_sessions(user_id))
            _redraw_tab_bar()
            _render_sidebar()

        except Exception as exc:
            try:
                _agent_bubble_finish(msg_card, stream_lbl, f"**Resume error:** {exc}")
                _set_phase(p, "error")
            except RuntimeError:
                pass
        finally:
            p["_s"]["busy"] = False
            try:
                p["send_btn"].props(remove="disabled")
                _redraw_tab_bar()
            except RuntimeError:
                pass

    # ═══════════════════════════════════════════════════════════════════
    # SESSION LOADING
    # ═══════════════════════════════════════════════════════════════════

    async def _load_into_active(thread_id: str, title: str):
        """Load a history thread into the currently active panel."""
        p = open_panels[active_idx[0]]
        p["_s"]["thread_id"] = thread_id
        p["_s"]["title"]     = (title or "Chat")[:50]
        p["_welcome"] = None   # history panels never show the welcome
        p["chat_col"].clear()
        p["_act"].update({
            "events": [], "memory": {"retrieved": 0, "semantic": 0, "episodic": 0},
            "metrics": {"tokens": 0, "latency_ms": 0, "tool_calls": 0},
        })
        history = await long_term_memory.load_chat_history(thread_id, limit=100)
        p["_s"]["msg_count"] = sum(1 for h in history if h["role"] == "assistant")
        for msg in history:
            if msg["role"] == "user":
                _user_bubble(p, msg["content"])
            else:
                # Reuse the same dark-themed bubble renderer as live streaming
                msg_card, stream_lbl = _agent_bubble_start(p, "Agent")
                _agent_bubble_finish(msg_card, stream_lbl, msg["content"])
        _redraw_tab_bar()
        _sync_right_panel()
        _render_sidebar()

    # ═══════════════════════════════════════════════════════════════════
    # MAIN SEND HANDLER
    # ═══════════════════════════════════════════════════════════════════

    def _handle_slash(p: dict, cmd: str):
        routes = {"/memory": "/memory", "/agent": "/agents", "/workflow": "/workflows", "/rag": "/rag"}
        if cmd in routes:
            ui.navigate.to(routes[cmd])
        elif cmd == "/new":
            asyncio.ensure_future(_new_panel())

    async def _send(p: dict):
        message = p["user_input"].value.strip()
        if not message or p["_s"]["busy"]:
            return
        if message.startswith("/"):
            _handle_slash(p, message.split()[0])
            p["user_input"].value = ""
            return

        # Publish caller identity into the request-scoped ContextVar so that
        # every MCP tool call executed during this send (including those deep
        # inside LangGraph nodes) resolves per-user credentials automatically.
        from auth.context import current_user_id as _cur_uid
        _cur_uid.set(user_id)

        p["user_input"].value = ""
        p["_s"]["busy"]       = True
        p["_s"]["start_ts"]   = time.time()
        p["_s"]["last_task"]  = message
        p["send_btn"].props("disabled")

        # Dismiss the welcome quick-start panel on first send
        if p.get("_welcome"):
            try:
                p["_welcome"].clear()
                p["_welcome"].set_visibility(False)
            except Exception:
                pass
            p["_welcome"] = None

        _user_bubble(p, message)
        p["_act"].update({
            "events": [], "memory": {"retrieved": 0, "semantic": 0, "episodic": 0},
            "metrics": {"tokens": 0, "latency_ms": 0, "tool_calls": 0},
        })
        _set_phase(p, "thinking")
        _push_ev(p, "psychology", "Loading memory…")
        _redraw_tab_bar()
        if open_panels[active_idx[0]] is p:
            task_lbl.text = message[:80] + ("…" if len(message) > 80 else "")

        pref_agent     = p["_s"]["agent"]
        pref_model     = p["_s"]["model"]
        cur_agent_name = agent_opts.get(pref_agent, "Agent")

        # Ensure MCP credentials are populated
        if not app.storage.user.get("mcp_api_key"):
            try:
                from auth.auth import auth_manager as _am
                _creds = await _am.get_mcp_credentials(user_id)
                if _creds.get("mcp_api_key"):
                    app.storage.user["mcp_api_key"] = _creds["mcp_api_key"]
                if _creds.get("user_id"):
                    app.storage.user["mcp_user_id"] = _creds["user_id"]
            except Exception:
                pass

        # Set thread ID in storage so MCP session pool uses the right key
        app.storage.user["chat_thread_id"] = p["_s"]["thread_id"]

        await long_term_memory.save_chat_message(
            thread_id=p["_s"]["thread_id"],
            session_id=p["_s"]["thread_id"],
            user_id=user_id,
            role="user",
            content=message,
        )

        msg_card, stream_lbl = _agent_bubble_start(p, cur_agent_name)
        full_response = ""

        # ── Inline approval card — rendered directly in the chat flow ──────────
        def _show_inline_approval(request_id: str, description: str) -> None:
            with p["chat_col"]:
                appr_el = ui.element("div").classes("appr-card vsc-msg w-full").style(
                    "background:#271d04;border:1px solid #9e6a03;"
                    "border-left:4px solid #f0a500;"
                    "border-radius:8px;padding:12px 16px;"
                    "margin:4px 0;"
                )
                with appr_el:
                    with ui.row().classes("items-center gap-2 mb-2"):
                        ui.icon("approval", size="1rem").style("color:#f0a500;")
                        ui.label("Approval Required").style(
                            "font-size:.8rem;font-weight:600;color:#f0a500;"
                        )
                    ui.label(description).style(
                        "font-size:.8rem;color:#d4a657;line-height:1.4;"
                        "word-break:break-word;margin-bottom:10px;"
                    )
                    with ui.row().classes("gap-3"):
                        ui.button(
                            "Approve", icon="check",
                            on_click=lambda rid=request_id, el=appr_el: asyncio.ensure_future(
                                _do_resume_and_finish(
                                    p, p["_s"]["thread_id"], "approve", rid,
                                    msg_card, stream_lbl, message,
                                    p["_s"]["start_ts"], el,
                                )
                            ),
                        ).props("dense unelevated no-caps").style(
                            "background:#1a7f37;color:#fff;font-size:.75rem;"
                            "padding:4px 14px;border-radius:6px;"
                        )
                        ui.button(
                            "Reject", icon="close",
                            on_click=lambda rid=request_id, el=appr_el: asyncio.ensure_future(
                                _do_resume_and_finish(
                                    p, p["_s"]["thread_id"], "reject", rid,
                                    msg_card, stream_lbl, message,
                                    p["_s"]["start_ts"], el,
                                )
                            ),
                        ).props("dense unelevated no-caps").style(
                            "background:#b91c1c;color:#fff;font-size:.75rem;"
                            "padding:4px 14px;border-radius:6px;"
                        )

        try:
            state = initial_state(
                task=message,
                session_id=p["_s"]["thread_id"],  # per-thread session → own L1 working memory
                user_id=user_id,
                username=username,
                role=role,
                workspace=workspace,
                thread_id=p["_s"]["thread_id"],
            )
            # For existing threads, seed messages with recent history so agents
            # have conversation context (especially the ANSA ReAct loop which
            # uses state["messages"] as its running dialogue).
            if p["_s"]["msg_count"] > 0:
                prior = await long_term_memory.load_chat_history(
                    p["_s"]["thread_id"], limit=20
                )
                history_msgs = [
                    {"role": h["role"], "content": h["content"]}
                    for h in prior[-10:]
                    if h["role"] in ("user", "assistant")
                ]
                state["messages"] = history_msgs + [{"role": "user", "content": message}]
            else:
                state["messages"] = [{"role": "user", "content": message}]

            state["preferred_agent"] = pref_agent
            state["preferred_model"] = pref_model
            _builtin_agent_ids = {"researcher", "coder", "document_agent", "ansa_agent"}
            if pref_agent and pref_agent not in _builtin_agent_ids and not pref_agent.startswith("wf_"):
                state["custom_agent_id"] = pref_agent
            state["mcp_user_id"] = (
                app.storage.user.get("mcp_user_id") or app.storage.user.get("username", "")
            )
            state["mcp_api_key"] = app.storage.user.get("mcp_api_key", "")

            # ── Route: workflow pipeline vs standard agent graph ──────────
            if pref_agent.startswith("wf_"):
                wf_id = pref_agent[3:]
                from workflows.storage import workflow_storage
                from workflows.executor import workflow_executor
                _workflow = await workflow_storage.load(wf_id)
                if not _workflow:
                    full_response = f"Workflow '{wf_id}' not found."
                else:
                    _wf_session = {
                        "session_id": p["_s"]["thread_id"],
                        "user_id": user_id,
                        "workspace": workspace,
                        "role": role,
                    }
                    _set_phase(p, "planning")
                    _push_ev(p, "account_tree", f"Pipeline: {_workflow.name}", "running")
                    _node_icons = {
                        "agent": "smart_toy", "llm": "psychology", "tool": "build",
                        "mcp_tool": "electrical_services", "condition": "alt_route",
                        "loop": "refresh", "parallel": "merge_type",
                        "human_input": "person", "webhook": "webhook",
                        "start": "play_circle", "end": "stop_circle",
                    }
                    _step_outputs: list[str] = []
                    async for _ev in workflow_executor.stream_execute(_workflow, message, _wf_session):
                        _etype = _ev.get("type", "")
                        if _etype == "node_start":
                            _nlabel = _ev.get("label", _ev.get("node_type", "Node"))
                            _ntype  = _ev.get("node_type", "")
                            _icon   = _node_icons.get(_ntype, "circle")
                            _push_ev(p, _icon, f"▶ {_nlabel}", "running")
                            _set_phase(p, "running", _nlabel)
                            stream_lbl.text = f"▶ Running: {_nlabel}…"
                        elif _etype == "node_done":
                            _nlabel = _ev.get("label", "Step")
                            _ms     = _ev.get("latency_ms", 0)
                            _ntype  = _ev.get("node_type", "")
                            _out    = (_ev.get("output") or "").strip()
                            _icon   = _node_icons.get(_ntype, "circle")
                            _push_ev(p, _icon, f"✓ {_nlabel} ({_ms} ms)", "done")
                            if _out and _ntype not in ("start", "end", "condition"):
                                _step_outputs.append(f"**{_nlabel}**\n{_out}")
                                full_response = "\n\n---\n\n".join(_step_outputs)
                                stream_lbl.text = full_response + " ▌"
                        elif _etype == "node_error":
                            _push_ev(p, "error", f"✗ {_ev.get('label','node')}: {_ev.get('error','')[:80]}", "error")
                        elif _etype == "complete":
                            _final = (_ev.get("final_output") or "").strip()
                            if _final:
                                full_response = _final
                            elif _step_outputs:
                                full_response = "\n\n---\n\n".join(_step_outputs)
            else:
              async for event in agent_graph.stream_run(state, p["_s"]["thread_id"]):
                etype = event.get("event", "")
                ename = event.get("name", "")

                if etype == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk")
                    if chunk and hasattr(chunk, "content") and chunk.content:
                        if not full_response:
                            # First text — hide thinking dots
                            try:
                                p["_cur_thinking"].set_visibility(False)
                            except Exception:
                                pass
                        full_response += chunk.content
                        stream_lbl.text = full_response + " ▌"
                        p["_act"]["metrics"]["tokens"] = max(
                            p["_act"]["metrics"]["tokens"], len(full_response) // 4
                        )
                        p["metrics_lbl"].text = f"{p['_act']['metrics']['tokens']} tok"

                elif etype == "on_chain_start" and ename in _NODE_START:
                    ico, lbl, phase = _NODE_START[ename]
                    _push_ev(p, ico, lbl, "running")
                    _set_phase(p, phase, ename if phase == "running" else "")
                    if ename in ("researcher", "coder", "document_agent", "custom_agent", "ansa_agent"):
                        disp = "ANSA Engineer" if ename == "ansa_agent" else ename.replace("_", " ").title()
                        p["_s"]["agent_label"] = disp
                        if open_panels[active_idx[0]] is p:
                            active_agent_lbl.text = disp

                elif etype == "on_chain_end":
                    if ename in _NODE_END:
                        _push_ev(p, *_NODE_END[ename], "done")
                    if ename == "memory_load":
                        out = event.get("data", {}).get("output", {})
                        if isinstance(out, dict):
                            ctx = out.get("memory_context", {})
                            sem  = ctx.get("semantic", [])
                            epi  = ctx.get("episodic", [])
                            conv = ctx.get("conversation", [])
                            p["_act"]["memory"].update({
                                "retrieved": len(sem) + len(epi) + len(conv),
                                "semantic":  len(sem),
                                "episodic":  len(epi),
                            })
                            if open_panels[active_idx[0]] is p:
                                _sync_right_panel()
                    if ename == "ansa_agent":
                        out = event.get("data", {}).get("output", {})
                        if isinstance(out, dict):
                            tool_results = out.get("tool_results") or []
                            for tr in tool_results:
                                call_str = tr.get("call", "tool")
                                result_str = str(tr.get("result", ""))
                                # Show short summary: tool name + first line of result
                                first_line = result_str.split("\n")[0][:80]
                                _push_ev(p, "search", f"{call_str[:60]} → {first_line}", "done")
                            if tool_results:
                                p["_act"]["metrics"]["tool_calls"] = len(tool_results)
                                if open_panels[active_idx[0]] is p:
                                    _sync_right_panel()

                    if ename == "response_formatter":
                        out = event.get("data", {}).get("output", {})
                        if isinstance(out, dict):
                            final = out.get("final_response", "")
                            if final:
                                full_response = final

                elif etype == "on_tool_start":
                    tname = event.get("name", "tool")
                    _push_ev(p, "build", f"Tool: {tname}", "running")
                    p["_act"]["metrics"]["tool_calls"] += 1
                    _tool_call_card(p, tname)
                    # Tool starting means agent is no longer just thinking
                    try:
                        p["_cur_thinking"].set_visibility(False)
                    except Exception:
                        pass

                elif etype == "on_tool_end":
                    _push_ev(p, "check", f"Done: {event.get('name', 'tool')}", "done")

                elif etype == "on_chain_interrupt":
                    _set_phase(p, "waiting")
                    _push_ev(p, "hourglass_top", "Awaiting approval…", "waiting")
                    # Extract interrupt payload (LangGraph v2 wraps it under "value")
                    _iv = event.get("data") or {}
                    if isinstance(_iv, dict):
                        _iv = _iv.get("value") or {}
                    if not isinstance(_iv, dict):
                        _iv = {}
                    _req_id = _iv.get("request_id", "")
                    _desc   = _iv.get("description", "Action requires your approval")
                    # Mark as interrupted so finalize block is skipped
                    p["_s"]["_interrupted"] = True
                    # Show approval card inline in the chat
                    try:
                        p["_cur_thinking"].set_visibility(False)
                    except Exception:
                        pass
                    _show_inline_approval(_req_id, _desc)
                    await _refresh_approvals(p)

            # Skip finalization when the graph is paused at an approval interrupt.
            # _do_resume_and_finish() will complete the bubble after the user decides.
            if p["_s"].get("_interrupted"):
                return

            # Finalize — only pull from graph state for non-workflow runs
            if not full_response and not pref_agent.startswith("wf_"):
                graph_state = await agent_graph.get_state(p["_s"]["thread_id"])
                if graph_state:
                    full_response = graph_state.get("final_response", "Done.")

            final_text = full_response or "Processing complete."
            _agent_bubble_finish(msg_card, stream_lbl, final_text)

            elapsed = int((time.time() - p["_s"]["start_ts"]) * 1000)
            p["_act"]["metrics"].update({
                "latency_ms": elapsed,
                "tokens":     max(p["_act"]["metrics"]["tokens"], len(final_text) // 4),
            })
            _set_phase(p, "done")
            _push_ev(p, "check_circle", f"Done in {elapsed} ms", "done")
            if open_panels[active_idx[0]] is p:
                _sync_right_panel()

            await long_term_memory.save_chat_message(
                thread_id=p["_s"]["thread_id"],
                session_id=p["_s"]["thread_id"],
                user_id=user_id,
                role="assistant",
                content=final_text,
            )
            await audit_logger.log_agent_action(
                "orchestrator", message, session_id, user_id
            )

            if p["_s"]["msg_count"] == 0:
                p["_s"]["title"] = message[:40]
            p["_s"]["msg_count"] += 1

            # Persist as the last active thread so this window restores on next open
            await long_term_memory.save_memory(
                user_id, "last_active_thread",
                {"thread_id": p["_s"]["thread_id"], "title": p["_s"]["title"]},
            )

            sessions.clear()
            sessions.extend(await _fetch_sessions(user_id))
            _redraw_tab_bar()
            _render_sidebar()

        except Exception as exc:
            _client_gone = isinstance(exc, RuntimeError) and "deleted" in str(exc)
            if not _client_gone:
                try:
                    _agent_bubble_finish(msg_card, stream_lbl, f"**Error:** {exc}")
                    _set_phase(p, "error")
                    _push_ev(p, "error", str(exc)[:80], "error")
                except RuntimeError:
                    pass
        finally:
            # If waiting for approval, keep the panel locked until _do_resume_and_finish runs
            if not p["_s"].get("_interrupted"):
                p["_s"]["busy"] = False
                try:
                    p["send_btn"].props(remove="disabled")
                    _redraw_tab_bar()
                    await _refresh_approvals(p)
                except RuntimeError:
                    pass
            else:
                # Still redraw the tab bar so the pending indicator shows
                try:
                    _redraw_tab_bar()
                except RuntimeError:
                    pass

    # ═══════════════════════════════════════════════════════════════════
    # INITIAL RENDER — open first panel
    # ═══════════════════════════════════════════════════════════════════

    await _new_panel()   # opens panel 0 and activates it
    _render_sidebar()
    await _refresh_approvals()

    # ── Restore last active thread ─────────────────────────────────────────
    # When the user reopens the chat window, pick up exactly where they left off.
    # A new agent session_id (== thread_id) is used, so working memory is fresh,
    # but the full conversation history is reloaded from chat_history.
    try:
        last = await long_term_memory.load_memory(user_id, "last_active_thread")
        if last and isinstance(last, dict) and last.get("thread_id"):
            hist = await long_term_memory.load_chat_history(last["thread_id"], limit=1)
            if hist:
                await _load_into_active(last["thread_id"], last.get("title", "Chat"))
    except Exception:
        pass  # no prior state → fresh start is fine

    # ── Disconnect handler — save active thread when the browser tab closes ──
    async def _on_page_disconnect():
        if not open_panels:
            return
        try:
            p = open_panels[active_idx[0]]
            tid = p["_s"]["thread_id"]
            if tid and p["_s"].get("msg_count", 0) > 0:
                await long_term_memory.save_memory(
                    user_id, "last_active_thread",
                    {"thread_id": tid, "title": p["_s"]["title"]},
                )
            for _p in open_panels:
                working_memory.clear_session(_p["_s"]["thread_id"])
        except Exception:
            pass

    app.on_disconnect(_on_page_disconnect)

    if not models:
        p0 = open_panels[0]
        msg_card, stream_lbl = _agent_bubble_start(p0, "System")
        _agent_bubble_finish(
            msg_card, stream_lbl,
            "**Ollama is not running or has no models installed.**\n\n"
            "Start Ollama and pull a model:\n"
            "```bash\nollama serve\nollama pull llama3.2\n```",
        )
