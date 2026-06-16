"""
CAE Expert Panel — /cae

Live multi-agent workspace for CAE automation tasks.

Layout
------
  Left  (18%) — session history sidebar
  Center(57%) — task composer / orchestrator view / results
  Right (25%) — agent status cards + metrics
"""
from __future__ import annotations

import asyncio
import time
import uuid

from nicegui import ui, app

from agents.cae_orchestrator import (
    cae_orchestrator_node,
    get_cae_state,
    list_cae_sessions,
)


def _require_auth() -> bool:
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


# ── Status colours / icons ─────────────────────────────────────────────────────

_STATUS_STYLE = {
    "pending":     ("#475569", "radio_button_unchecked"),
    "running":     ("#3b82f6", "play_circle"),
    "evaluating":  ("#f59e0b", "rule"),
    "replanning":  ("#f97316", "refresh"),
    "done":        ("#10b981", "check_circle"),
    "failed":      ("#ef4444", "error"),
    "planning":    ("#60a5fa", "account_tree"),
    "executing":   ("#3b82f6", "bolt"),
    "synthesizing":("#8b5cf6", "auto_awesome"),
}

_AGENT_ICONS = {
    "ansa":        ("engineering",   "#06b6d4"),
    "animator":    ("movie_creation","#a78bfa"),
    "orchestrator":("smart_toy",     "#60a5fa"),
}


# ─────────────────────────────────────────────────────────────────────────────
# Page
# ─────────────────────────────────────────────────────────────────────────────

@ui.page("/cae")
async def cae_panel_page():
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
    nav_bar("cae")

    user_id   = app.storage.user.get("user_id", 0)
    username  = app.storage.user.get("username", "user")
    role      = app.storage.user.get("role", "viewer")
    workspace = app.storage.user.get("workspace", "default")

    # Active session tracked per page load
    active_sid: list[str] = [""]   # mutable single-element wrapper

    # ─────────────────────────────────────────────────────────────────────────
    # Page layout
    # ─────────────────────────────────────────────────────────────────────────
    with ui.element("div").classes("w-full flex overflow-hidden").style(
        "height:calc(100vh - 52px);background:#070c18;"
    ):
        with ui.splitter(value=18).classes("w-full h-full") as outer:

            # ── LEFT: session sidebar ─────────────────────────────────────────
            with outer.before:
                with ui.column().classes(
                    "w-full h-full flex flex-col overflow-hidden"
                ).style("background:#070c18;border-right:1px solid #1e293b;"):

                    with ui.row().classes("px-3 pt-3 pb-2 items-center gap-2 w-full flex-shrink-0"):
                        ui.label("SESSIONS").style(
                            "font-size:.62rem;font-weight:700;color:#475569;"
                            "letter-spacing:.1em;flex:1;"
                        )
                        ui.button(
                            icon="add",
                            on_click=lambda: _reset_workspace(),
                        ).props("flat dense round").style("color:#475569;").tooltip("New task")

                    with ui.scroll_area().classes("flex-1 w-full"):
                        sess_col = ui.column().classes("w-full gap-0 px-2 pb-4")

            # ── CENTER + RIGHT ────────────────────────────────────────────────
            with outer.after:
                with ui.splitter(value=70).classes("w-full h-full") as inner:

                    # ── CENTER: orchestrator workspace ────────────────────────
                    with inner.before:
                        with ui.column().classes(
                            "w-full h-full flex flex-col overflow-hidden"
                        ).style("background:#0d1117;"):

                            # Title strip
                            with ui.row().classes(
                                "w-full px-5 py-3 items-center gap-3 flex-shrink-0"
                            ).style("border-bottom:1px solid #1e293b;"):
                                with ui.element("div").style(
                                    "width:32px;height:32px;border-radius:8px;"
                                    "background:linear-gradient(135deg,#1d4ed8,#4f46e5);"
                                    "display:flex;align-items:center;justify-content:center;"
                                ):
                                    ui.icon("precision_manufacturing", size="1.1rem").style(
                                        "color:#93c5fd;"
                                    )
                                with ui.column().classes("gap-0"):
                                    ui.label("CAE Expert Orchestrator").style(
                                        "font-size:.9rem;font-weight:700;color:#e2e8f0;"
                                    )
                                    status_lbl = ui.label("Ready — enter a task below").style(
                                        "font-size:.7rem;color:#475569;"
                                    )

                            # Main scroll area (composer + execution view)
                            with ui.scroll_area().classes("flex-1 w-full"):
                                workspace_col = ui.column().classes(
                                    "w-full px-5 py-4 gap-4"
                                )

                            # Composer bar
                            with ui.element("div").classes("flex-shrink-0 px-4 pb-4 pt-3").style(
                                "background:#070c18;border-top:1px solid #1e293b;"
                            ):
                                with ui.row().classes("w-full gap-3 items-end"):
                                    task_inp = ui.textarea(
                                        placeholder=(
                                            "Describe your CAE task…\n"
                                            "e.g. 'Import the crash model, mesh with 5mm size, "
                                            "add contacts, run LS-DYNA, then animate the deformation'"
                                        ),
                                    ).props("outlined autogrow rows=3 dark").classes(
                                        "flex-1 text-sm"
                                    )
                                    run_btn = ui.button(
                                        icon="send",
                                        on_click=_run_task,
                                    ).props("round unelevated").style(
                                        "height:44px;width:44px;"
                                        "background:linear-gradient(135deg,#1d4ed8,#4f46e5);"
                                        "color:white;box-shadow:0 0 16px rgba(59,130,246,.4);"
                                    )

                    # ── RIGHT: agent status panel ─────────────────────────────
                    with inner.after:
                        with ui.column().classes(
                            "w-full h-full flex flex-col overflow-hidden"
                        ).style("background:#070c18;border-left:1px solid #1e293b;"):

                            ui.label("AGENT STATUS").style(
                                "font-size:.6rem;font-weight:700;color:#475569;"
                                "letter-spacing:.1em;padding:12px 16px 4px;"
                            )

                            with ui.scroll_area().classes("flex-1 w-full px-3 pb-3"):
                                agent_panel_col = ui.column().classes("w-full gap-3")
                                # Static agent cards built once; updated via _refresh_agents()
                                _agent_cards: dict = {}
                                with agent_panel_col:
                                    for key, label, sub in [
                                        ("orchestrator", "CAE Orchestrator", "Supervisor"),
                                        ("ansa",         "ANSA Agent",       "Pre-processing"),
                                        ("animator",     "Animator Agent",   "Post-processing"),
                                    ]:
                                        icon, icon_col = _AGENT_ICONS.get(key, ("smart_toy", "#60a5fa"))
                                        with ui.element("div").style(
                                            "background:#0f1624;border:1px solid #1e293b;"
                                            "border-radius:10px;padding:10px 12px;"
                                        ) as card:
                                            with ui.row().classes("items-center gap-2 mb-1"):
                                                ui.icon(icon, size="1rem").style(f"color:{icon_col};")
                                                ui.label(label).style(
                                                    "font-size:.8rem;font-weight:600;color:#e2e8f0;"
                                                )
                                                stat_chip = ui.chip("Idle").props("dense outline").style(
                                                    "font-size:.62rem;color:#475569;margin-left:auto;"
                                                )
                                            ui.label(sub).style(
                                                "font-size:.68rem;color:#475569;margin-bottom:4px;"
                                            )
                                            task_chip = ui.label("—").style(
                                                "font-size:.72rem;color:#94a3b8;"
                                                "white-space:normal;word-break:break-word;"
                                            )
                                        _agent_cards[key] = (card, stat_chip, task_chip)

                            ui.separator().style("margin:4px 0;")
                            ui.label("METRICS").style(
                                "font-size:.6rem;font-weight:700;color:#475569;"
                                "letter-spacing:.1em;padding:8px 16px 4px;"
                            )
                            with ui.column().classes("px-3 pb-3 gap-1"):
                                def _mrow(label):
                                    with ui.row().classes(
                                        "w-full justify-between items-center py-1"
                                    ).style("border-bottom:1px solid #1e293b;"):
                                        ui.label(label).style("font-size:.7rem;color:#475569;")
                                        v = ui.label("—").style(
                                            "font-size:.72rem;font-family:monospace;"
                                            "font-weight:600;color:#60a5fa;"
                                        )
                                    return v
                                m_subtasks  = _mrow("Sub-tasks")
                                m_done      = _mrow("Completed")
                                m_failed    = _mrow("Failed")
                                m_elapsed   = _mrow("Elapsed")

    # ─────────────────────────────────────────────────────────────────────────
    # Sidebar rendering
    # ─────────────────────────────────────────────────────────────────────────

    def _render_sidebar():
        sess_col.clear()
        rows = list_cae_sessions()
        with sess_col:
            if not rows:
                ui.label("No sessions yet.").style(
                    "font-size:.72rem;color:#475569;font-style:italic;padding:12px 8px;"
                )
                return
            for r in rows:
                is_active = r["session_id"] == active_sid[0]
                col_str, icon = _STATUS_STYLE.get(r["status"], ("#475569", "circle"))
                _bg = "background:rgba(59,130,246,.1);border-left:2px solid #3b82f6;" if is_active else ""
                elapsed = int(r.get("updated_at", 0) - r.get("started_at", 0))
                with ui.element("div").style(
                    f"width:100%;padding:6px 8px 6px 12px;border-radius:8px;"
                    f"cursor:pointer;transition:background .15s;{_bg}"
                ).on("click", lambda _e, sid=r["session_id"]: _load_session(sid)):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon(icon, size="0.7rem").style(f"color:{col_str};")
                        ui.label(r["goal"] or "Untitled").style(
                            "font-size:.73rem;color:#e2e8f0;font-weight:500;"
                            "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;"
                        )
                    ui.label(f"{r['status']} · {elapsed}s").style(
                        "font-size:.63rem;color:#475569;margin-top:1px;"
                    )

    # ─────────────────────────────────────────────────────────────────────────
    # Workspace rendering helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _render_welcome():
        workspace_col.clear()
        with workspace_col:
            with ui.column().classes("w-full items-center gap-3 pt-10"):
                with ui.element("div").style(
                    "width:64px;height:64px;border-radius:16px;"
                    "background:linear-gradient(135deg,#1d4ed8,#4f46e5);"
                    "display:flex;align-items:center;justify-content:center;"
                    "box-shadow:0 0 32px rgba(59,130,246,.3);"
                ):
                    ui.icon("precision_manufacturing", size="2rem").style("color:#93c5fd;")
                ui.label("CAE Expert Orchestrator").style(
                    "font-size:1.25rem;font-weight:700;color:#e2e8f0;"
                )
                ui.label(
                    "Describe your CAE task below. The orchestrator will plan it, "
                    "assign sub-tasks to ANSA and Animator agents, evaluate results, "
                    "and replan automatically on failure."
                ).style(
                    "font-size:.82rem;color:#94a3b8;text-align:center;max-width:500px;line-height:1.5;"
                )

                ui.separator().classes("w-full my-2").style("opacity:.3;")
                ui.label("Example tasks").style(
                    "font-size:.65rem;font-weight:700;color:#475569;letter-spacing:.1em;"
                )
                _examples = [
                    "Import the crash model, create 5 mm shell mesh, assign material MAT_24 steel, export LS-DYNA deck",
                    "Load d3plot results, extract max von-Mises stress, create deformation animation and export MP4",
                    "Build full frontal crash model: import geometry, mesh, contacts, BCs, solver card, then animate impact",
                    "Extract energy time-history curves and create a combined fringe/animation report",
                ]
                with ui.element("div").style(
                    "display:flex;flex-wrap:wrap;gap:10px;justify-content:center;max-width:600px;"
                ):
                    for ex in _examples:
                        ui.button(
                            ex[:65] + ("…" if len(ex) > 65 else ""),
                            on_click=lambda t=ex: _fill_task(t),
                        ).style(
                            "background:#1a2035;color:#94a3b8;"
                            "border:1px solid #243044;border-radius:10px;"
                            "padding:8px 14px;font-size:.75rem;text-align:left;"
                            "white-space:normal;max-width:280px;line-height:1.35;"
                        ).props("flat no-caps")

    def _fill_task(text: str):
        task_inp.value = text

    def _render_plan(cae_state: dict):
        """Render the planning / execution view from live cae_state."""
        workspace_col.clear()
        plan  = cae_state.get("plan", [])
        goal  = cae_state.get("goal", "")
        gstatus = cae_state.get("status", "planning")
        cur_i = cae_state.get("current_subtask", -1)

        with workspace_col:
            # ── Goal card ──────────────────────────────────────────────────
            with ui.element("div").style(
                "background:#0f1624;border:1px solid #243044;border-radius:12px;"
                "padding:14px 18px;"
            ):
                with ui.row().classes("items-center gap-2 mb-1"):
                    gicon, gcol = _STATUS_STYLE.get(gstatus, ("#60a5fa", "play_circle"))
                    ui.icon(gicon, size="1rem").style(f"color:{gcol};")
                    ui.label("MISSION GOAL").style(
                        "font-size:.62rem;font-weight:700;color:#475569;letter-spacing:.1em;"
                    )
                    if gstatus not in ("done", "failed"):
                        ui.spinner("dots", size="sm").style("color:#3b82f6;margin-left:auto;")
                ui.label(goal or "—").style(
                    "font-size:.88rem;color:#e2e8f0;line-height:1.5;"
                )

            # ── Sub-task pipeline ─────────────────────────────────────────
            if plan:
                ui.label("EXECUTION PIPELINE").style(
                    "font-size:.62rem;font-weight:700;color:#475569;"
                    "letter-spacing:.1em;margin-top:4px;"
                )
                for i, st in enumerate(plan):
                    _render_subtask_card(st, i == cur_i)

            # ── Final response ─────────────────────────────────────────────
            final = (cae_state.get("final_response") or "").strip()
            if final:
                ui.label("FINAL REPORT").style(
                    "font-size:.62rem;font-weight:700;color:#475569;"
                    "letter-spacing:.1em;margin-top:8px;"
                )
                with ui.element("div").style(
                    "background:#0f1624;border:1px solid #243044;"
                    "border-radius:12px;padding:16px 18px;"
                ):
                    ui.markdown(final).classes(
                        "text-sm prose prose-sm max-w-none leading-relaxed prose-invert "
                        "prose-p:my-1 prose-headings:font-semibold prose-headings:text-blue-300 "
                        "prose-pre:bg-[#0d1117] prose-pre:text-green-400 "
                        "prose-code:bg-[#1a2035] prose-code:text-cyan-400 "
                        "prose-strong:text-white"
                    ).style("color:#e2e8f0;")

    def _render_subtask_card(st: dict, is_current: bool):
        sid     = st.get("id", "?")
        agent   = st.get("agent", "ansa")
        task    = st.get("task", "")
        status  = st.get("status", "pending")
        result  = st.get("result", "")
        retries = st.get("retries", 0)
        evalu   = st.get("evaluation", {})

        col_str, icon = _STATUS_STYLE.get(status, ("#475569", "circle"))
        aicon, acol   = _AGENT_ICONS.get(agent, ("smart_toy", "#60a5fa"))

        border = "border-left:3px solid #3b82f6;" if is_current else "border-left:3px solid transparent;"
        bg     = "background:#111827;" if is_current else "background:#0f1624;"

        with ui.element("div").style(
            f"{bg}border:1px solid #1e293b;{border}"
            "border-radius:0 10px 10px 0;padding:12px 14px;margin-bottom:2px;"
        ):
            with ui.row().classes("items-start gap-3"):
                # Agent type icon
                with ui.element("div").style(
                    f"width:28px;height:28px;border-radius:6px;flex-shrink:0;margin-top:2px;"
                    f"background:#162032;border:1px solid #1f6feb;"
                    "display:flex;align-items:center;justify-content:center;"
                ):
                    ui.icon(aicon, size="0.85rem").style(f"color:{acol};")

                with ui.column().classes("flex-1 gap-1"):
                    with ui.row().classes("items-center gap-2"):
                        ui.label(f"#{sid} · {agent.upper()}").style(
                            "font-size:.68rem;font-weight:700;color:#475569;letter-spacing:.04em;"
                        )
                        # Status badge
                        with ui.element("div").style(
                            f"display:flex;align-items:center;gap:4px;"
                            f"background:rgba(0,0,0,.3);border:1px solid #243044;"
                            f"border-radius:20px;padding:1px 8px;"
                        ):
                            if status in ("running", "evaluating", "replanning"):
                                ui.spinner("dots", size="xs").style(f"color:{col_str};")
                            else:
                                ui.icon(icon, size="0.65rem").style(f"color:{col_str};")
                            ui.label(status).style(f"font-size:.62rem;color:{col_str};")

                        if retries:
                            ui.chip(f"retry {retries}").props("dense outline").style(
                                "font-size:.6rem;color:#f97316;"
                            )

                    # Task description
                    task_display = task.split("\n[RETRY")[0]  # strip retry guidance
                    ui.label(task_display[:200]).style(
                        "font-size:.78rem;color:#cdd9e5;line-height:1.4;"
                        "word-break:break-word;"
                    )

                    # Evaluation feedback (shown if evaluated)
                    if evalu:
                        reason = evalu.get("reason", "")
                        conf   = evalu.get("confidence", 0)
                        ev_col = "#10b981" if evalu.get("success") else "#f87171"
                        if reason:
                            ui.label(f"↳ {reason} ({conf:.0%})").style(
                                f"font-size:.68rem;color:{ev_col};font-style:italic;"
                            )

                    # Result preview (collapsed)
                    if result and status in ("done", "failed"):
                        preview = result.replace("\n", " ")[:160]
                        with ui.expansion("Result", icon="expand_more").props(
                            "dense"
                        ).style(
                            "font-size:.68rem;color:#475569;margin-top:4px;"
                        ):
                            ui.label(result[:600]).style(
                                "font-size:.72rem;color:#94a3b8;"
                                "white-space:pre-wrap;word-break:break-word;"
                                "font-family:monospace;"
                            )

    # ─────────────────────────────────────────────────────────────────────────
    # Right-panel agent status refresh
    # ─────────────────────────────────────────────────────────────────────────

    def _refresh_agents(cae_state: dict):
        plan    = cae_state.get("plan", [])
        gstatus = cae_state.get("status", "idle")
        cur_i   = cae_state.get("current_subtask", -1)

        # Determine per-agent status from plan
        agent_status: dict[str, tuple[str, str]] = {
            "orchestrator": (gstatus, cae_state.get("goal", "")[:60]),
            "ansa":         ("idle", "—"),
            "animator":     ("idle", "—"),
        }
        for i, st in enumerate(plan):
            agent = st.get("agent", "ansa")
            status = st.get("status", "pending")
            task = st.get("task", "")[:60]
            if i == cur_i or status in ("running", "evaluating", "replanning"):
                agent_status[agent] = (status, task)
            elif status in ("done", "failed"):
                agent_status[agent] = (status, task)

        for key, (card, stat_chip, task_chip) in _agent_cards.items():
            astatus, atask = agent_status.get(key, ("idle", "—"))
            col_str, _icon = _STATUS_STYLE.get(astatus, ("#475569", "circle"))
            stat_chip.text = astatus
            stat_chip.style(f"font-size:.62rem;color:{col_str};")
            task_chip.text = atask

        # Metrics
        total  = len(plan)
        done   = sum(1 for s in plan if s.get("status") == "done")
        failed = sum(1 for s in plan if s.get("status") == "failed")
        started = cae_state.get("started_at", 0)
        elapsed = int(time.time() - started) if started else 0

        m_subtasks.text  = str(total)
        m_done.text      = str(done)
        m_failed.text    = str(failed)
        m_elapsed.text   = f"{elapsed}s"

    # ─────────────────────────────────────────────────────────────────────────
    # Actions
    # ─────────────────────────────────────────────────────────────────────────

    def _reset_workspace():
        active_sid[0] = ""
        task_inp.value = ""
        _render_welcome()
        _render_sidebar()
        status_lbl.text = "Ready — enter a task below"

    def _load_session(sid: str):
        active_sid[0] = sid
        cae_state = get_cae_state(sid)
        if cae_state:
            _render_plan(cae_state)
            _refresh_agents(cae_state)
        _render_sidebar()

    async def _run_task():
        task_text = task_inp.value.strip()
        if not task_text:
            ui.notify("Please enter a task first.", type="warning")
            return

        sid = str(uuid.uuid4())
        active_sid[0] = sid
        task_inp.value = ""

        # Disable run button while executing
        run_btn.props("disabled")
        status_lbl.text = "Planning…"

        from agents.state import initial_state as _initial_state
        from auth.context import current_user_id as _cur_uid
        _cur_uid.set(user_id)

        state = _initial_state(
            task=task_text,
            session_id=sid,
            user_id=user_id,
            username=username,
            role=role,
            workspace=workspace,
            thread_id=sid,
        )
        state["preferred_agent"] = "cae_orchestrator"

        async def _run():
            try:
                await cae_orchestrator_node(state)
            except Exception as exc:
                from loguru import logger as _log
                _log.error(f"[cae_panel] orchestrator error: {exc}")
            finally:
                run_btn.props(remove="disabled")

        asyncio.ensure_future(_run())
        _render_sidebar()

    # ─────────────────────────────────────────────────────────────────────────
    # Polling timer — updates workspace + right panel every second
    # ─────────────────────────────────────────────────────────────────────────

    def _poll():
        sid = active_sid[0]
        if not sid:
            return
        cae_state = get_cae_state(sid)
        if not cae_state:
            return

        gstatus = cae_state.get("status", "")
        phase_labels = {
            "planning":    "Planning sub-tasks…",
            "executing":   "Executing sub-agents…",
            "evaluating":  "Evaluating results…",
            "replanning":  "Replanning…",
            "synthesizing":"Synthesising report…",
            "done":        "Done ✓",
            "failed":      "Failed ✗",
        }
        status_lbl.text = phase_labels.get(gstatus, gstatus or "Running…")

        _render_plan(cae_state)
        _refresh_agents(cae_state)
        _render_sidebar()

    ui.timer(1.0, _poll)

    # ─────────────────────────────────────────────────────────────────────────
    # Initial render
    # ─────────────────────────────────────────────────────────────────────────

    _render_welcome()
    _render_sidebar()
