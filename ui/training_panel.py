"""
Agent Training Panel — Human-in-the-Loop validation, learning, and deployment.

Rendered as the "Training" tab inside the Agent Builder editor panel.
Call:  await render_training_tab(container, agent_id, user_id)
"""

from __future__ import annotations

from nicegui import ui

from training.training_service import training_service

# ── Colour helpers ──────────────────────────────────────────────────────

_STATUS_COLOUR = {
    "pending":   "orange",
    "approved":  "green",
    "rejected":  "red",
    "edited":    "blue",
    "escalated": "purple",
}
_READINESS_COLOUR = {
    "Not Ready":         "red",
    "Needs Training":    "orange",
    "Ready for Pilot":   "blue",
    "Production Ready":  "green",
    "Enterprise Ready":  "teal",
}
_DIFFICULTY_COLOUR = {"easy": "green", "medium": "orange", "hard": "red"}
_KNOWLEDGE_COLOUR = {
    "correction":       "red",
    "example":          "green",
    "best_practice":    "blue",
    "policy":           "purple",
    "workflow_rule":    "indigo",
    "prompt_enhancement": "teal",
    "tool_guidance":    "cyan",
}

_FAILURE_CATEGORIES = [
    "", "reasoning_error", "tool_error", "missing_context",
    "incorrect_calculation", "hallucination", "formatting_issue",
    "policy_violation", "workflow_failure", "knowledge_gap", "api_failure",
]

_KNOWLEDGE_TYPES = [
    "correction", "example", "best_practice", "policy",
    "workflow_rule", "prompt_enhancement", "tool_guidance",
]


# ── Contextual help helper ──────────────────────────────────────────────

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


# ── Main entry point ────────────────────────────────────────────────────

async def render_training_tab(
    container: ui.column,
    agent_id: str,
    user_id: int,
) -> None:
    """Render the full training panel into *container*."""
    container.clear()
    with container:
        _render_training_panel(agent_id, user_id)


def _render_training_panel(agent_id: str, user_id: int) -> None:
    """Synchronous render — creates reactive sub-panels with lazy data loading."""

    # ── Inner sub-tab state ───────────────────────────────────────────
    _SUB_TABS = [
        ("dashboard",  "Dashboard",    "dashboard"),
        ("queue",      "Review Queue", "rate_review"),
        ("learning",   "Learning",     "school"),
        ("knowledge",  "Knowledge",    "library_books"),
        ("eval",       "Evaluation",   "analytics"),
        ("deploy",     "Deployment",   "rocket_launch"),
    ]
    _active = {"tab": "dashboard"}
    _panels: dict[str, ui.column] = {}
    _btns: list[ui.button] = []

    def _switch(name: str) -> None:
        _active["tab"] = name
        for n, col in _panels.items():
            col.set_visibility(n == name)
        for b in _btns:
            is_active = b._props.get("data-subtab") == name
            b.classes(
                replace="bg-indigo-600 text-white text-xs"
                if is_active else "bg-gray-100 text-gray-600 text-xs"
            )

    # Sub-tab nav row
    with ui.row().classes("w-full gap-1 flex-wrap border-b pb-1 mb-2"):
        for tname, tlabel, ticon in _SUB_TABS:
            btn = ui.button(
                tlabel, icon=ticon,
                on_click=lambda t=tname: _switch(t),
            ).props(f"dense flat data-subtab={tname}").classes(
                "bg-indigo-600 text-white text-xs"
                if tname == "dashboard"
                else "bg-gray-100 text-gray-600 text-xs"
            )
            _btns.append(btn)

    # Sub-panel containers
    with ui.column().classes("w-full"):
        for tname, *_ in _SUB_TABS:
            col = ui.column().classes("w-full gap-3")
            col.set_visibility(tname == "dashboard")
            _panels[tname] = col

    # ── Populate each sub-panel ───────────────────────────────────────
    with _panels["dashboard"]:
        _build_dashboard(agent_id, user_id)

    with _panels["queue"]:
        _build_review_queue(agent_id, user_id)

    with _panels["learning"]:
        _build_learning(agent_id, user_id)

    with _panels["knowledge"]:
        _build_knowledge(agent_id, user_id)

    with _panels["eval"]:
        _build_evaluation(agent_id, user_id)

    with _panels["deploy"]:
        _build_deployment(agent_id, user_id)


# ── Dashboard sub-panel ─────────────────────────────────────────────────

def _build_dashboard(agent_id: str, user_id: int) -> None:
    _help("Training Dashboard", [
        "Create a training session using '+ New Session' to start collecting agent interactions for review.",
        "Run tasks in the chat window (with this agent selected) — each interaction is captured for human review.",
        "Visit the Review Queue tab to approve or reject the agent's responses. This is the core training loop.",
        "Track Accuracy and Readiness scores here — aim for 'Ready for Pilot' before deploying.",
        "Once accuracy > 80% and approval rate is high, use the Deployment tab to promote the agent.",
    ], tips=[
        "Readiness score is calculated from: Accuracy (40%) + Approval Rate (20%) + Knowledge Coverage (15%) + Tool Reliability (15%) + Regression (10%).",
        "You need at least a few approved tasks before the score updates.",
    ])
    status_lbl = ui.label("Loading…").classes("text-gray-400 text-xs")
    stats_row = ui.row().classes("w-full gap-3 flex-wrap")
    sessions_col = ui.column().classes("w-full gap-2")

    async def refresh_dashboard() -> None:
        status_lbl.set_visibility(False)
        try:
            stats = await training_service.get_stats(agent_id)
            sessions = await training_service.list_sessions(agent_id)
        except Exception as exc:
            status_lbl.text = f"Error loading dashboard: {exc}"
            status_lbl.set_visibility(True)
            status_lbl.classes(add="text-red-500")
            return

        # Stats cards
        stats_row.clear()
        with stats_row:
            _kpi("Total Tasks",    str(stats.get("total_tasks") or 0),    "task_alt",      "blue")
            _kpi("Approved",       str(stats.get("approved_tasks") or 0), "check_circle",  "green")
            _kpi("Rejected",       str(stats.get("rejected_tasks") or 0), "cancel",        "red")
            _kpi("Pending Review", str(stats.get("pending_tasks") or 0),  "pending",       "orange")
            accuracy = stats.get("accuracy_score") or 0.0
            _kpi("Accuracy",       f"{accuracy*100:.0f}%",                "percent",       "indigo")
            readiness = stats.get("deployment_readiness", "Not Ready")
            _kpi("Readiness",      readiness, "rocket_launch",
                 _READINESS_COLOUR.get(readiness, "gray"))

        # Knowledge / learning counts
        with stats_row:
            _kpi("Knowledge Items", str(stats.get("knowledge_count") or 0), "library_books", "teal")
            _kpi("Learning Rules",  str(stats.get("learning_count") or 0),  "school",        "purple")
            last_eval = stats.get("last_eval_score") or 0.0
            _kpi("Last Eval Score", f"{last_eval*100:.0f}%",                "analytics",     "cyan")

        # Readiness breakdown
        comps = stats.get("readiness_components", {})
        composite = stats.get("composite_score") or 0.0
        with stats_row:
            with ui.card().classes("w-full bg-gray-50"):
                ui.label("Deployment Readiness Breakdown").classes(
                    "font-semibold text-sm mb-2"
                )
                _readiness_bar(composite, readiness)
                with ui.row().classes("w-full gap-4 mt-2 flex-wrap text-xs"):
                    _comp_row("Accuracy",           comps.get("accuracy") or 0,           40)
                    _comp_row("Approval Rate",       comps.get("approval_rate") or 0,       20)
                    _comp_row("Knowledge Coverage",  comps.get("knowledge_coverage") or 0,  15)
                    _comp_row("Tool Reliability",    comps.get("tool_reliability") or 0,    15)
                    _comp_row("Regression Score",    comps.get("regression_score") or 0,    10)

        # Sessions list
        sessions_col.clear()
        with sessions_col:
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Training Sessions").classes("font-semibold text-sm")
                ui.button(
                    "+ New Session", icon="add",
                    on_click=lambda: _new_session_dialog(agent_id, user_id, refresh_dashboard),
                ).props("dense flat").classes("text-indigo-600 text-xs")

            if not sessions:
                with ui.card().classes("w-full bg-blue-50 border-0 mt-2"):
                    with ui.row().classes("items-start gap-3"):
                        ui.icon("info", color="blue", size="1.3rem").classes("mt-0.5 flex-shrink-0")
                        with ui.column().classes("gap-1"):
                            ui.label("No training sessions yet").classes("font-semibold text-sm text-blue-800")
                            ui.label(
                                "Training sessions group agent runs for human review. "
                                "Click '+ New Session' to create one, then use the "
                                "Review Queue tab to run tasks and review agent responses."
                            ).classes("text-xs text-blue-700")
            for s in sessions[:10]:
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.column().classes("gap-0"):
                            ui.label(s["name"]).classes("font-semibold text-sm")
                            if s.get("description"):
                                ui.label(s["description"][:60]).classes("text-xs text-gray-500")
                        with ui.row().classes("items-center gap-2"):
                            ui.chip(
                                s.get("status", "active"),
                                color="green" if s.get("status") == "active" else "gray",
                            ).props("dense outline")
                            ui.label(
                                f"{s.get('approved_tasks',0)}✓ "
                                f"{s.get('rejected_tasks',0)}✗ "
                                f"{s.get('pending_tasks',0)} pending"
                            ).classes("text-xs text-gray-500")
                            if s.get("status") == "active":
                                sid = s["session_id"]
                                ui.button(
                                    icon="stop",
                                    on_click=lambda s_=sid: _close_session(s_, refresh_dashboard),
                                ).props("dense flat").tooltip("Close session")

    ui.timer(0.05, refresh_dashboard, once=True)
    ui.button(
        "Refresh", icon="refresh",
        on_click=refresh_dashboard,
    ).props("flat dense").classes("text-xs text-gray-500 mt-1")


def _kpi(label: str, value: str, icon: str, color: str) -> None:
    with ui.card().classes(f"min-w-28 flex-1 bg-{color}-50 border-0"):
        with ui.row().classes("items-center gap-2"):
            ui.icon(icon, size="1.2rem").classes(f"text-{color}-500")
            with ui.column().classes("gap-0"):
                ui.label(value).classes(f"text-lg font-bold text-{color}-700")
                ui.label(label).classes("text-xs text-gray-500")


def _readiness_bar(composite: float, label: str) -> None:
    pct = int(composite * 100)
    colour = _READINESS_COLOUR.get(label, "gray")
    with ui.row().classes("w-full items-center gap-3"):
        ui.label(f"{pct}%").classes(f"font-bold text-{colour}-700 text-lg w-10")
        with ui.element("div").classes("flex-1 h-3 rounded bg-gray-200"):
            ui.element("div").classes(
                f"h-3 rounded bg-{colour}-500"
            ).style(f"width:{pct}%")
        ui.chip(label, color=colour).props("dense outline")


def _comp_row(label: str, value: float, weight: int) -> None:
    with ui.column().classes("gap-0 min-w-36"):
        with ui.row().classes("items-center justify-between w-full"):
            ui.label(label).classes("text-gray-600")
            ui.label(f"{value*100:.0f}%").classes("font-semibold")
        ui.label(f"Weight: {weight}%").classes("text-gray-400 text-xs")


async def _new_session_dialog(
    agent_id: str, user_id: int, on_done
) -> None:
    with ui.dialog() as dlg, ui.card().classes("w-96"):
        ui.label("New Training Session").classes("font-bold text-lg mb-2")
        name_inp = ui.input("Session Name", placeholder="e.g. Sprint 1 Training").classes("w-full").props("outlined dense")
        desc_inp = ui.textarea("Description (optional)").classes("w-full").props("outlined rows=2")

        async def create():
            n = name_inp.value.strip()
            if not n:
                ui.notify("Name is required", type="warning")
                return
            await training_service.create_session(agent_id, n, desc_inp.value.strip(), user_id)
            ui.notify("Session created", type="positive")
            dlg.close()
            await on_done()

        with ui.row().classes("gap-2 justify-end mt-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat dense")
            ui.button("Create", on_click=create).classes("bg-indigo-600 text-white").props("dense")
    dlg.open()


async def _close_session(session_id: str, on_done) -> None:
    await training_service.close_session(session_id)
    ui.notify("Session closed", type="info")
    await on_done()


# ── Review Queue sub-panel ──────────────────────────────────────────────

def _build_review_queue(agent_id: str, user_id: int) -> None:
    _help("Review Queue", [
        "This queue shows AI responses waiting for your human validation.",
        "Click the green ✓ Approve button if the agent answered correctly and helpfully.",
        "Click the red ✗ Reject button (and optionally edit the correct answer) if the response was wrong.",
        "For nuanced cases use 'Edit & Approve' to correct the response text before approving — the corrected version becomes a training example.",
        "Approved examples teach the agent what good looks like; rejected ones teach it what to avoid.",
    ], tips=[
        "Filter by Status = 'pending' to see only items needing your attention.",
        "High confidence scores (> 0.85) usually mean the agent is already performing well on those tasks.",
        "Use 'Escalated' status for edge cases you want a senior reviewer to check.",
    ])
    # Filters
    with ui.row().classes("w-full items-center gap-2 flex-wrap"):
        status_sel = ui.select(
            options={"all": "All", "pending": "Pending", "approved": "Approved",
                     "rejected": "Rejected", "edited": "Edited"},
            value="all", label="Status",
        ).classes("w-32").props("outlined dense")

        sessions_sel_opts = {"": "All Sessions"}
        session_sel = ui.select(
            options=sessions_sel_opts, value="", label="Session",
        ).classes("w-44").props("outlined dense")

        ui.button(
            "Filter", icon="filter_list",
            on_click=lambda: refresh_queue(),
        ).props("dense").classes("bg-gray-100 text-xs")

        ui.button(
            "+ Run & Queue Task", icon="add",
            on_click=lambda: _run_queue_dialog(agent_id, user_id, refresh_queue),
        ).props("dense").classes("bg-indigo-600 text-white text-xs ml-auto")

        async def _delete_filtered():
            tasks = await training_service.get_tasks(
                agent_id,
                status=status_sel.value if status_sel.value != "all" else None,
                session_id=session_sel.value or None,
                limit=200,
            )
            if not tasks:
                ui.notify("No tasks to delete", type="info"); return
            ids = [t["task_id"] for t in tasks]
            with ui.dialog() as _dlg, ui.card().classes("p-4"):
                label = status_sel.value if status_sel.value != "all" else "all"
                ui.label(f"Delete {len(ids)} {label} task(s)?").classes("font-semibold mb-2")
                ui.label("This cannot be undone.").classes("text-sm text-gray-500 mb-3")
                with ui.row().classes("gap-2 justify-end"):
                    ui.button("Cancel", on_click=_dlg.close).props("flat dense")
                    async def _do_bulk(dlg=_dlg):
                        n = await training_service.delete_tasks_bulk(ids)
                        dlg.close()
                        ui.notify(f"Deleted {n} task(s)", type="warning")
                        await refresh_queue()
                    ui.button("Delete All", icon="delete_sweep", on_click=_do_bulk,
                               ).props("dense").classes("bg-red-600 text-white")
            _dlg.open()

        ui.button(
            icon="delete_sweep", on_click=_delete_filtered,
        ).props("flat dense").classes("text-red-400").tooltip("Delete all tasks matching current filter")

    queue_list = ui.column().classes("w-full gap-2 mt-2")

    async def refresh_queue() -> None:
        try:
            sessions = await training_service.list_sessions(agent_id)
            new_opts: dict = {"": "All Sessions"}
            for s in sessions:
                new_opts[s["session_id"]] = s["name"]
            session_sel.options = new_opts

            tasks = await training_service.get_tasks(
                agent_id,
                status=status_sel.value if status_sel.value != "all" else None,
                session_id=session_sel.value or None,
                limit=50,
            )
        except Exception as exc:
            queue_list.clear()
            with queue_list:
                ui.label(f"Error loading queue: {exc}").classes("text-red-500 text-sm")
            return

        queue_list.clear()
        with queue_list:
            if not tasks:
                with ui.card().classes("w-full bg-gray-50 border-0"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("inbox", color="gray", size="1.2rem")
                        with ui.column().classes("gap-0"):
                            ui.label("No tasks in the queue yet.").classes("text-gray-500 text-sm font-medium")
                            ui.label(
                                "Click '+ Run & Queue Task' to run the agent on a task and add it here for review."
                            ).classes("text-gray-400 text-xs")
                return
            for t in tasks:
                _task_card(t, agent_id, user_id, refresh_queue)

    ui.timer(0.05, refresh_queue, once=True)
    status_sel.on("update:model-value", lambda _: refresh_queue())


def _task_card(task: dict, agent_id: str, user_id: int, on_done) -> None:
    status = task.get("status", "pending")
    colour = _STATUS_COLOUR.get(status, "gray")
    conf   = task.get("confidence_score", 0.0)
    conf_colour = "green" if conf >= 0.75 else ("orange" if conf >= 0.50 else "red")
    created = (task.get("created_at") or "")[:16]

    with ui.card().classes("w-full hover:shadow-md transition-all"):
        with ui.row().classes("w-full items-start justify-between gap-2"):
            with ui.column().classes("flex-1 gap-1 min-w-0"):
                ui.label(task["user_input"][:120]).classes("font-medium text-sm")
                resp_preview = (task.get("agent_response") or "")[:100]
                if resp_preview:
                    ui.label(f"Response: {resp_preview}…").classes("text-xs text-gray-500")
                with ui.row().classes("gap-2 items-center"):
                    ui.chip(status, color=colour).props("dense outline")
                    ui.chip(
                        f"Confidence {conf*100:.0f}%", color=conf_colour
                    ).props("dense outline")
                    if task.get("tools_invoked"):
                        ui.chip(
                            f"{len(task['tools_invoked'])} tools", color="cyan"
                        ).props("dense outline")
                    ui.label(created).classes("text-xs text-gray-400")

            with ui.row().classes("gap-1 flex-shrink-0 items-start"):
                if status in ("pending", "escalated"):
                    ui.button(
                        "Review", icon="rate_review",
                        on_click=lambda t=task: _open_review_dialog(t, user_id, on_done),
                    ).props("dense").classes("bg-indigo-600 text-white text-xs")

                async def _confirm_delete(t=task):
                    with ui.dialog() as _dlg, ui.card().classes("p-4"):
                        ui.label("Delete this task?").classes("font-semibold mb-1")
                        ui.label(
                            f'"{t["user_input"][:80]}"'
                        ).classes("text-sm text-gray-500 mb-3")
                        with ui.row().classes("gap-2 justify-end"):
                            ui.button("Cancel", on_click=_dlg.close).props("flat dense")
                            async def _do_delete(dlg=_dlg):
                                await training_service.delete_task(t["task_id"])
                                dlg.close()
                                ui.notify("Task deleted", type="warning")
                                await on_done()
                            ui.button(
                                "Delete", icon="delete", on_click=_do_delete,
                            ).props("dense").classes("bg-red-600 text-white")
                    _dlg.open()

                ui.button(
                    icon="delete",
                    on_click=_confirm_delete,
                ).props("flat round dense size=sm").classes("text-red-400").tooltip("Delete task")


async def _run_queue_dialog(
    agent_id: str, user_id: int, on_done
) -> None:
    sessions = await training_service.list_sessions(agent_id, status="active")
    sess_opts = {"": "None (no session)"}
    for s in sessions:
        sess_opts[s["session_id"]] = s["name"]

    with ui.dialog() as dlg, ui.card().classes("w-[520px]"):
        ui.label("Run Task & Add to Queue").classes("font-bold text-lg mb-1")
        ui.label(
            "The agent will run this task and the response will be queued for your review."
        ).classes("text-xs text-gray-500 mb-3")

        task_inp = ui.textarea(
            "User Input / Task",
            placeholder="e.g. Generate a crash report for test FT-234",
        ).classes("w-full").props("outlined rows=3")

        sess_sel = ui.select(
            options=sess_opts, value="", label="Assign to Session",
        ).classes("w-full").props("outlined dense")

        status_lbl = ui.label("").classes("text-xs text-indigo-600 mt-2")

        async def submit():
            task_text = task_inp.value.strip()
            if not task_text:
                ui.notify("Task input is required", type="warning")
                return
            status_lbl.text = "Running agent…"
            try:
                result = await training_service.run_and_queue(
                    agent_id, task_text, user_id,
                    session_id_training=sess_sel.value or "",
                )
                if "error" in result:
                    status_lbl.text = f"Error: {result['error']}"
                else:
                    ui.notify("Task queued for review", type="positive")
                    dlg.close()
                    await on_done()
            except Exception as e:
                status_lbl.text = f"Error: {e}"

        with ui.row().classes("gap-2 justify-end mt-3"):
            ui.button("Cancel", on_click=dlg.close).props("flat dense")
            ui.button("Run & Queue", icon="play_arrow", on_click=submit).classes(
                "bg-indigo-600 text-white"
            ).props("dense")
    dlg.open()


async def _open_review_dialog(task: dict, user_id: int, on_done) -> None:
    reasoning = task.get("reasoning_trace") or []
    tools     = task.get("tools_invoked") or []
    sources   = task.get("sources_used") or []
    conf      = task.get("confidence_score", 0.0)
    conf_colour = "green" if conf >= 0.75 else ("orange" if conf >= 0.50 else "red")

    with ui.dialog() as dlg, ui.card().classes("w-[640px] max-h-screen overflow-y-auto"):
        ui.label("Review Agent Response").classes("font-bold text-lg mb-1")

        # User input
        with ui.card().classes("w-full bg-blue-50 border-0 mb-2"):
            with ui.row().classes("items-center gap-2 mb-1"):
                ui.icon("person", color="blue", size="1rem")
                ui.label("User Input").classes("font-semibold text-sm")
            ui.label(task["user_input"]).classes("text-sm whitespace-pre-wrap")

        # Agent response + confidence
        with ui.card().classes("w-full bg-gray-50 border-0 mb-2"):
            with ui.row().classes("items-center justify-between mb-1"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("smart_toy", color="indigo", size="1rem")
                    ui.label("Agent Response").classes("font-semibold text-sm")
                ui.chip(
                    f"Confidence {conf*100:.0f}%", color=conf_colour
                ).props("dense outline")
            ui.label(
                task.get("agent_response") or "(no response)"
            ).classes("text-sm whitespace-pre-wrap max-h-48 overflow-y-auto font-mono")

        # Reasoning trace
        if reasoning:
            with ui.expansion(f"Reasoning Trace ({len(reasoning)} steps)", icon="account_tree").classes("w-full mb-2"):
                for step in reasoning[:15]:
                    ui.label(str(step)[:200]).classes(
                        "text-xs font-mono text-gray-600 border-l-2 border-blue-200 pl-2 py-0.5"
                    )

        # Tools invoked
        if tools:
            with ui.row().classes("gap-2 flex-wrap mb-2"):
                ui.label("Tools:").classes("text-xs text-gray-500")
                for t in tools:
                    ui.chip(str(t)[:40], color="cyan").props("dense outline")

        ui.separator().classes("my-2")
        ui.label("Your Decision").classes("font-semibold text-sm mb-2")

        # Decision buttons
        decision_state = {"v": ""}
        decision_btns: dict[str, ui.button] = {}

        def _set_decision(d: str) -> None:
            decision_state["v"] = d
            for k, b in decision_btns.items():
                b.classes(
                    replace="bg-indigo-600 text-white text-xs"
                    if k == d else "bg-gray-100 text-gray-700 text-xs"
                )
            correct_row.set_visibility(d in ("reject", "edit_approve"))
            category_row.set_visibility(d in ("reject", "edit_approve", "guide"))

        with ui.row().classes("gap-2 flex-wrap mb-2"):
            for d, lbl, icon in [
                ("approve",      "✓ Approve",         "check_circle"),
                ("reject",       "✗ Reject",          "cancel"),
                ("edit_approve", "✎ Edit & Approve",  "edit"),
                ("regenerate",   "↺ Regenerate",      "refresh"),
                ("guide",        "💡 Provide Guidance","lightbulb"),
                ("escalate",     "↑ Escalate",        "upload"),
            ]:
                btn = ui.button(
                    lbl, icon=icon,
                    on_click=lambda d_=d: _set_decision(d_),
                ).props("dense").classes("bg-gray-100 text-gray-700 text-xs")
                decision_btns[d] = btn

        # Failure category (shown for reject/edit/guide)
        category_row = ui.row().classes("w-full gap-2 items-center")
        category_row.set_visibility(False)
        with category_row:
            cat_sel = ui.select(
                options={c: c.replace("_", " ").title() if c else "— No Category —"
                         for c in _FAILURE_CATEGORIES},
                value="", label="Failure Category",
            ).classes("flex-1").props("outlined dense")

        # Correct response (shown for reject/edit)
        correct_row = ui.column().classes("w-full gap-1")
        correct_row.set_visibility(False)
        with correct_row:
            correct_inp = ui.textarea(
                "Correct Response (your correction)",
                placeholder="Enter the correct response here…",
            ).classes("w-full").props("outlined rows=3")

        # Comments
        comments_inp = ui.textarea(
            "Reviewer Comments (optional)",
            placeholder="Additional notes or guidance for the learning engine…",
        ).classes("w-full mt-1").props("outlined rows=2")

        async def submit_review() -> None:
            decision = decision_state["v"]
            if not decision:
                ui.notify("Please select a decision", type="warning")
                return
            try:
                await training_service.submit_feedback(
                    task_id=task["task_id"],
                    reviewer_id=user_id,
                    decision=decision,
                    correct_response=correct_inp.value.strip() if correct_row.visible else "",
                    comments=comments_inp.value.strip(),
                    failure_category=cat_sel.value if category_row.visible else "",
                )
                ui.notify(
                    f"Feedback submitted ({decision.replace('_', ' ')})",
                    type="positive",
                )
                dlg.close()
                # Schedule refresh on the next event-loop tick so the dialog
                # teardown completes before the queue rebuilds its DOM.
                ui.timer(0.15, on_done, once=True)
            except Exception as e:
                ui.notify(f"Error: {e}", type="negative")

        with ui.row().classes("gap-2 justify-end mt-3"):
            ui.button("Cancel", on_click=dlg.close).props("flat dense")
            ui.button("Submit Review", icon="send", on_click=submit_review).classes(
                "bg-indigo-600 text-white"
            ).props("dense")

    dlg.open()


# ── Learning sub-panel ──────────────────────────────────────────────────

def _build_learning(agent_id: str, user_id: int) -> None:
    _help("Learning Records", [
        "This tab shows patterns and rules the agent has extracted from approved/rejected training examples.",
        "Each learning record represents something the agent now 'knows' based on human feedback.",
        "Review these records to verify the agent learned the right lessons — delete incorrect ones.",
        "Learning records feed directly into the agent's future responses via the Knowledge base.",
    ], tips=[
        "Records are generated automatically after you approve or reject tasks in the Review Queue.",
        "If a record looks wrong, delete it — the agent will re-learn from subsequent feedback.",
    ])
    records_col = ui.column().classes("w-full gap-2")
    overlay_col = ui.column().classes("w-full gap-2 mt-4")

    async def refresh_learning() -> None:
        try:
            records = await training_service.get_learning_records(agent_id)
            overlay = await training_service.get_active_overlay(agent_id)
        except Exception as exc:
            records_col.clear()
            with records_col:
                ui.label(f"Error loading learning records: {exc}").classes("text-red-500 text-sm")
            return

        records_col.clear()
        with records_col:
            with ui.row().classes("w-full items-center justify-between mb-1"):
                ui.label(f"Learning Records ({len(records)})").classes("font-semibold text-sm")
                ui.button(
                    "Refresh", icon="refresh",
                    on_click=refresh_learning,
                ).props("flat dense").classes("text-xs text-gray-500")

            if not records:
                ui.label(
                    "No learning records yet. Submit feedback to generate rules."
                ).classes("text-gray-400 text-xs")
            for r in records:
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-start justify-between gap-2"):
                        with ui.column().classes("flex-1 gap-1"):
                            ui.label(r.get("generalized_rule") or r.get("problem_pattern", "")).classes(
                                "font-medium text-sm"
                            )
                            if r.get("problem_pattern"):
                                ui.label(r["problem_pattern"][:100]).classes("text-xs text-gray-500")
                            with ui.row().classes("gap-2"):
                                if r.get("confidence_impact", 0) < 0:
                                    ui.chip("correction", color="red").props("dense outline")
                                ui.label(
                                    f"Applied: {r.get('application_count', 0)}x"
                                ).classes("text-xs text-gray-400")
                                ui.label((r.get("created_at") or "")[:10]).classes("text-xs text-gray-400")
                        rid = r["record_id"]
                        ui.button(
                            icon="delete",
                            on_click=lambda r_=rid: _del_record(r_, refresh_learning),
                        ).props("flat dense").classes("text-red-400 text-xs")

        overlay_col.clear()
        with overlay_col:
            ui.label("Active Prompt Overlay").classes("font-semibold text-sm mb-1")
            if not overlay:
                ui.label("No overlay yet — auto-generated as feedback is submitted.").classes(
                    "text-gray-400 text-xs"
                )
            else:
                rules = overlay.get("rules") or []
                examples = overlay.get("few_shot_examples") or []
                with ui.card().classes("w-full bg-indigo-50"):
                    with ui.row().classes("items-center gap-2 mb-2"):
                        ui.icon("layers", color="indigo", size="1rem")
                        ui.label(
                            f"v{overlay.get('version', 1)} — {len(rules)} rules,"
                            f" {len(examples)} examples"
                        ).classes("font-semibold text-sm")
                    if rules:
                        ui.label("Learned Rules:").classes("text-xs font-semibold text-gray-600 mb-1")
                        for rule in rules[:20]:
                            ui.label(f"• {rule}").classes(
                                "text-xs text-gray-700 border-l-2 border-indigo-300 pl-2"
                            )
                    if examples:
                        with ui.expansion(
                            f"Few-Shot Examples ({len(examples)})", icon="format_list_numbered"
                        ).classes("w-full mt-2"):
                            for ex in examples[:10]:
                                if isinstance(ex, dict):
                                    ui.label(
                                        f"Q: {str(ex.get('input',''))[:80]}"
                                    ).classes("text-xs font-mono text-blue-700")
                                    ui.label(
                                        f"A: {str(ex.get('output',''))[:80]}"
                                    ).classes("text-xs font-mono text-green-700 mb-1")

    ui.timer(0.05, refresh_learning, once=True)


async def _del_record(record_id: str, on_done) -> None:
    await training_service.delete_learning_record(record_id)
    ui.notify("Record deleted", type="warning")
    await on_done()


# ── Knowledge sub-panel ─────────────────────────────────────────────────

def _build_knowledge(agent_id: str, user_id: int) -> None:
    _help("Knowledge Base", [
        "Add domain facts, policies, and best practices that the agent should always know.",
        "Click '+ Add Knowledge' and choose a type: 'correction' for fixing wrong answers, 'policy' for rules, 'example' for good response patterns.",
        "The agent injects relevant knowledge entries into its context on every run.",
        "Use 'tool_guidance' type to teach the agent when and how to use specific tools.",
    ], tips=[
        "Knowledge base items are prioritised by type — 'policy' and 'correction' carry the most weight.",
        "Keep entries concise (under 200 words) — long entries reduce retrieval precision.",
        "Use 'best_practice' entries to codify proven workflows discovered during training.",
    ])
    type_sel = ui.select(
        options={
            "all": "All Types",
            **{t: t.replace("_", " ").title() for t in _KNOWLEDGE_TYPES},
        },
        value="all", label="Filter by Type",
    ).classes("w-44").props("outlined dense")

    kb_col = ui.column().classes("w-full gap-2 mt-2")

    async def refresh_kb() -> None:
        items = await training_service.get_knowledge(
            agent_id,
            knowledge_type=type_sel.value if type_sel.value != "all" else None,
        )
        kb_col.clear()
        with kb_col:
            if not items:
                ui.label("No knowledge items yet.").classes("text-gray-400 text-xs")
                return
            for item in items:
                ktype = item.get("knowledge_type", "correction")
                colour = _KNOWLEDGE_COLOUR.get(ktype, "gray")
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-start justify-between gap-2"):
                        with ui.column().classes("flex-1 gap-1 min-w-0"):
                            with ui.row().classes("items-center gap-2"):
                                ui.chip(
                                    ktype.replace("_", " ").title(), color=colour
                                ).props("dense outline")
                                ui.label(item["title"]).classes("font-semibold text-sm")
                            ui.label(
                                (item.get("content") or "")[:200]
                            ).classes("text-xs text-gray-600 whitespace-pre-wrap")
                            ui.label(
                                f"Created: {(item.get('created_at') or '')[:10]}"
                                f"  Uses: {item.get('usage_count', 0)}"
                            ).classes("text-xs text-gray-400")
                        with ui.column().classes("gap-1 flex-shrink-0"):
                            kid = item["knowledge_id"]
                            ui.button(
                                icon="edit",
                                on_click=lambda i=item: _edit_knowledge_dialog(i, refresh_kb),
                            ).props("flat dense").tooltip("Edit")
                            ui.button(
                                icon="delete",
                                on_click=lambda k_=kid: _del_knowledge(k_, refresh_kb),
                            ).props("flat dense").classes("text-red-400")

    with ui.row().classes("w-full items-center gap-2"):
        type_sel.on("update:model-value", lambda _: refresh_kb())
        ui.button(
            "Refresh", icon="refresh",
            on_click=refresh_kb,
        ).props("flat dense").classes("text-xs text-gray-500")
        ui.button(
            "+ Add Knowledge", icon="add",
            on_click=lambda: _add_knowledge_dialog(agent_id, user_id, refresh_kb),
        ).props("dense").classes("bg-indigo-600 text-white text-xs ml-auto")

    ui.timer(0.05, refresh_kb, once=True)


async def _add_knowledge_dialog(agent_id: str, user_id: int, on_done) -> None:
    with ui.dialog() as dlg, ui.card().classes("w-[560px]"):
        ui.label("Add Knowledge Item").classes("font-bold text-lg mb-2")
        ktype_sel = ui.select(
            options={t: t.replace("_", " ").title() for t in _KNOWLEDGE_TYPES},
            value="best_practice", label="Knowledge Type",
        ).classes("w-full").props("outlined dense")
        title_inp = ui.input("Title").classes("w-full").props("outlined dense")
        content_inp = ui.textarea(
            "Content", placeholder="Describe the rule, example, or policy…"
        ).classes("w-full").props("outlined rows=5")

        async def save():
            t = title_inp.value.strip()
            c = content_inp.value.strip()
            if not t or not c:
                ui.notify("Title and content required", type="warning")
                return
            await training_service.add_knowledge(
                agent_id, ktype_sel.value, t, c, user_id
            )
            ui.notify("Knowledge item added", type="positive")
            dlg.close()
            await on_done()

        with ui.row().classes("gap-2 justify-end mt-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat dense")
            ui.button("Save", on_click=save).classes("bg-indigo-600 text-white").props("dense")
    dlg.open()


async def _edit_knowledge_dialog(item: dict, on_done) -> None:
    with ui.dialog() as dlg, ui.card().classes("w-[560px]"):
        ui.label("Edit Knowledge Item").classes("font-bold text-lg mb-2")
        title_inp = ui.input("Title", value=item["title"]).classes("w-full").props("outlined dense")
        content_inp = ui.textarea(
            "Content", value=item.get("content", "")
        ).classes("w-full").props("outlined rows=6")

        async def save():
            await training_service.update_knowledge(
                item["knowledge_id"], title_inp.value.strip(), content_inp.value.strip()
            )
            ui.notify("Updated", type="positive")
            dlg.close()
            await on_done()

        with ui.row().classes("gap-2 justify-end mt-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat dense")
            ui.button("Save", on_click=save).classes("bg-indigo-600 text-white").props("dense")
    dlg.open()


async def _del_knowledge(knowledge_id: str, on_done) -> None:
    await training_service.delete_knowledge(knowledge_id)
    ui.notify("Deleted", type="warning")
    await on_done()


# ── Evaluation sub-panel ────────────────────────────────────────────────

def _build_evaluation(agent_id: str, user_id: int) -> None:
    _help("Evaluation", [
        "Create an evaluation dataset: a set of questions with known correct answers.",
        "Click '+ Add Question' to add test cases — include edge cases and common failure modes.",
        "Click 'Run Evaluation' to have the agent answer all questions automatically.",
        "Review the scores: Accuracy, F1, Precision, Recall — these measure how well the agent performs.",
        "Run evaluations before and after major training sessions to measure improvement.",
    ], tips=[
        "Aim for at least 20 diverse test questions for meaningful evaluation results.",
        "Include questions the agent historically got wrong — these reveal weak spots.",
        "Compare evaluation results across training sessions in the History section.",
    ])
    datasets_col   = ui.column().classes("w-full gap-2")
    questions_col  = ui.column().classes("w-full gap-2 mt-3")
    results_col    = ui.column().classes("w-full gap-2 mt-3")

    selected_dataset: dict[str, str | None] = {"v": None}

    async def refresh_datasets() -> None:
        datasets = await training_service.get_eval_datasets(agent_id)
        datasets_col.clear()
        with datasets_col:
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(f"Evaluation Datasets ({len(datasets)})").classes("font-semibold text-sm")
                ui.button(
                    "+ New Dataset", icon="add",
                    on_click=lambda: _new_dataset_dialog(agent_id, user_id, refresh_datasets),
                ).props("dense").classes("bg-indigo-600 text-white text-xs")

            if not datasets:
                ui.label("No datasets yet. Create one to start benchmarking.").classes("text-gray-400 text-xs")
            for ds in datasets:
                is_sel = selected_dataset["v"] == ds["dataset_id"]
                with ui.card().classes(
                    f"w-full cursor-pointer {'border-indigo-400 border-2' if is_sel else ''}"
                ).on("click", lambda d=ds: select_dataset(d)):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.column().classes("gap-0"):
                            ui.label(ds["name"]).classes("font-semibold text-sm")
                            if ds.get("description"):
                                ui.label(ds["description"][:60]).classes("text-xs text-gray-500")
                            ui.label(
                                f"{ds.get('total_questions', 0)} questions"
                            ).classes("text-xs text-gray-400")
                        with ui.row().classes("gap-1"):
                            did = ds["dataset_id"]
                            ui.button(
                                "Run", icon="play_arrow",
                                on_click=lambda d_=did: run_benchmark(d_),
                            ).props("dense").classes("bg-green-600 text-white text-xs")
                            ui.button(
                                icon="delete",
                                on_click=lambda d_=did: del_dataset(d_),
                            ).props("flat dense").classes("text-red-400 text-xs")

    async def select_dataset(ds: dict) -> None:
        selected_dataset["v"] = ds["dataset_id"]
        await refresh_datasets()
        await refresh_questions()
        await refresh_results()

    async def refresh_questions() -> None:
        did = selected_dataset["v"]
        questions_col.clear()
        if not did:
            return
        questions = await training_service.get_eval_questions(did)
        with questions_col:
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(f"Questions ({len(questions)})").classes("font-semibold text-sm")
                ui.button(
                    "+ Add Question", icon="add",
                    on_click=lambda: _add_question_dialog(did, agent_id, refresh_questions),
                ).props("dense").classes("bg-indigo-600 text-white text-xs")

            for q in questions:
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-start justify-between gap-2"):
                        with ui.column().classes("flex-1 gap-1 min-w-0"):
                            with ui.row().classes("gap-2 items-center"):
                                diff = q.get("difficulty_level", "medium")
                                ui.chip(diff, color=_DIFFICULTY_COLOUR.get(diff, "gray")).props("dense outline")
                                if q.get("failure_type"):
                                    ui.chip(q["failure_type"].replace("_", " "), color="red").props("dense outline")
                            ui.label(f"Q: {q['input'][:120]}").classes("text-xs font-mono text-blue-700")
                            ui.label(f"A: {q['expected_output'][:120]}").classes("text-xs font-mono text-green-700")
                        qid = q["question_id"]
                        ui.button(
                            icon="delete",
                            on_click=lambda q_=qid: del_question(q_),
                        ).props("flat dense").classes("text-red-400 text-xs")

    async def refresh_results() -> None:
        did = selected_dataset["v"]
        results_col.clear()
        if not did:
            return
        results = await training_service.get_eval_results(agent_id, did, limit=5)
        with results_col:
            ui.label(f"Recent Benchmark Runs ({len(results)})").classes("font-semibold text-sm mb-1")
            if not results:
                ui.label("No benchmarks run yet.").classes("text-gray-400 text-xs")
            for r in results:
                acc = r.get("accuracy_score", 0.0)
                acc_colour = "green" if acc >= 0.8 else ("orange" if acc >= 0.5 else "red")
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.column().classes("gap-0"):
                            ui.label(
                                f"{r.get('passed',0)}/{r.get('total_questions',0)} passed"
                                f" — {acc*100:.0f}% accuracy"
                            ).classes(f"font-semibold text-{acc_colour}-700 text-sm")
                            ui.label(
                                f"Run: {(r.get('run_at') or '')[:16]}"
                            ).classes("text-xs text-gray-400")
                        ui.chip(
                            f"{acc*100:.0f}%", color=acc_colour
                        ).props("dense")

                    # Expandable detail
                    details = r.get("run_details") or []
                    if details:
                        with ui.expansion(f"Details ({len(details)} questions)", icon="list").classes("w-full"):
                            for d in details[:20]:
                                icon = "check_circle" if d.get("passed") else "cancel"
                                colour = "green" if d.get("passed") else "red"
                                ui.label(
                                    f"[{d.get('score',0)*100:.0f}%] {d.get('input','')[:80]}"
                                ).classes(f"text-xs text-{colour}-700")

    async def run_benchmark(dataset_id: str) -> None:
        ui.notify("Running benchmark…", type="info")
        try:
            result = await training_service.run_benchmark(dataset_id, agent_id, user_id)
            if "error" in result:
                ui.notify(result["error"], type="negative")
            else:
                ui.notify(
                    f"Benchmark complete: {result['passed']}/{result['total']}"
                    f" passed ({result['accuracy']*100:.0f}%)",
                    type="positive",
                )
                await refresh_results()
        except Exception as e:
            ui.notify(f"Error: {e}", type="negative")

    async def del_dataset(dataset_id: str) -> None:
        await training_service.delete_eval_dataset(dataset_id)
        if selected_dataset["v"] == dataset_id:
            selected_dataset["v"] = None
        ui.notify("Dataset deleted", type="warning")
        await refresh_datasets()
        questions_col.clear()
        results_col.clear()

    async def del_question(question_id: str) -> None:
        await training_service.delete_eval_question(question_id)
        ui.notify("Question deleted", type="warning")
        await refresh_questions()

    ui.timer(0.05, refresh_datasets, once=True)


async def _new_dataset_dialog(agent_id: str, user_id: int, on_done) -> None:
    with ui.dialog() as dlg, ui.card().classes("w-96"):
        ui.label("New Evaluation Dataset").classes("font-bold text-lg mb-2")
        name_inp = ui.input("Dataset Name", placeholder="e.g. v1 Benchmark").classes("w-full").props("outlined dense")
        desc_inp = ui.textarea("Description (optional)").classes("w-full").props("outlined rows=2")

        async def create():
            n = name_inp.value.strip()
            if not n:
                ui.notify("Name required", type="warning")
                return
            await training_service.create_eval_dataset(agent_id, n, desc_inp.value.strip(), user_id)
            ui.notify("Dataset created", type="positive")
            dlg.close()
            await on_done()

        with ui.row().classes("gap-2 justify-end mt-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat dense")
            ui.button("Create", on_click=create).classes("bg-indigo-600 text-white").props("dense")
    dlg.open()


async def _add_question_dialog(dataset_id: str, agent_id: str, on_done) -> None:
    with ui.dialog() as dlg, ui.card().classes("w-[560px]"):
        ui.label("Add Evaluation Question").classes("font-bold text-lg mb-2")
        input_inp = ui.textarea(
            "Input / Task", placeholder="e.g. Generate crash report for FT-123"
        ).classes("w-full").props("outlined rows=3")
        expected_inp = ui.textarea(
            "Expected Output / Keywords",
            placeholder="e.g. HIC15 value, peak acceleration, injury assessment…",
        ).classes("w-full").props("outlined rows=3")
        with ui.row().classes("gap-2"):
            diff_sel = ui.select(
                options={"easy": "Easy", "medium": "Medium", "hard": "Hard"},
                value="medium", label="Difficulty",
            ).classes("flex-1").props("outlined dense")
            ft_sel = ui.select(
                options={c: c.replace("_", " ").title() if c else "— None —"
                         for c in _FAILURE_CATEGORIES},
                value="", label="Failure Type (optional)",
            ).classes("flex-1").props("outlined dense")

        async def add():
            inp = input_inp.value.strip()
            exp = expected_inp.value.strip()
            if not inp or not exp:
                ui.notify("Input and expected output required", type="warning")
                return
            await training_service.add_eval_question(
                dataset_id, agent_id, inp, exp,
                difficulty=diff_sel.value,
                failure_type=ft_sel.value,
            )
            ui.notify("Question added", type="positive")
            dlg.close()
            await on_done()

        with ui.row().classes("gap-2 justify-end mt-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat dense")
            ui.button("Add", on_click=add).classes("bg-indigo-600 text-white").props("dense")
    dlg.open()


# ── Deployment sub-panel ────────────────────────────────────────────────

def _build_deployment(agent_id: str, user_id: int) -> None:
    _help("Deployment", [
        "Check the Readiness score — the agent must reach 'Ready for Pilot' (≥ 60%) before deploying.",
        "Review the readiness breakdown: each component shows what is pulling the score down.",
        "Click 'Create Version' to snapshot the current trained state as a deployable version.",
        "Use 'Promote to Production' to make a version the active one used in live chat.",
        "If a deployed version causes problems, use 'Rollback' to restore the previous version.",
    ], tips=[
        "Always run an Evaluation before creating a deployment version.",
        "Keep at least 2 versions in history so you can roll back quickly if needed.",
        "'Enterprise Ready' (≥ 90%) is the target for mission-critical agents.",
    ])
    readiness_col  = ui.column().classes("w-full gap-2")
    versions_col   = ui.column().classes("w-full gap-2 mt-4")
    approvals_col  = ui.column().classes("w-full gap-2 mt-4")

    async def refresh_deployment() -> None:
        stats     = await training_service.get_stats(agent_id)
        versions  = await training_service.get_versions(agent_id)
        approvals = await training_service.get_deployment_approvals(agent_id)

        # Readiness
        readiness_col.clear()
        with readiness_col:
            ui.label("Deployment Readiness").classes("font-semibold text-sm mb-2")
            composite = stats.get("composite_score", 0.0)
            readiness = stats.get("deployment_readiness", "Not Ready")
            _readiness_bar(composite, readiness)
            comps = stats.get("readiness_components", {})
            with ui.card().classes("w-full bg-gray-50 mt-2"):
                with ui.row().classes("w-full gap-4 flex-wrap text-xs"):
                    for label, key, weight in [
                        ("Accuracy",           "accuracy",           40),
                        ("Approval Rate",       "approval_rate",       20),
                        ("Knowledge Coverage",  "knowledge_coverage",  15),
                        ("Tool Reliability",    "tool_reliability",    15),
                        ("Regression Score",    "regression_score",    10),
                    ]:
                        val = comps.get(key, 0.0)
                        with ui.column().classes("gap-0 min-w-36"):
                            with ui.row().classes("items-center justify-between w-32"):
                                ui.label(label).classes("text-gray-600")
                                ui.label(f"{val*100:.0f}%").classes("font-semibold")
                            with ui.element("div").classes("w-32 h-1.5 rounded bg-gray-200"):
                                bar_col = "green" if val >= 0.8 else ("orange" if val >= 0.5 else "red")
                                ui.element("div").classes(
                                    f"h-1.5 rounded bg-{bar_col}-500"
                                ).style(f"width:{int(val*100)}%")
                            ui.label(f"Weight {weight}%").classes("text-gray-400")

        # Versions
        versions_col.clear()
        with versions_col:
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(f"Version History ({len(versions)})").classes("font-semibold text-sm")
                ui.button(
                    "Create Version Snapshot", icon="save",
                    on_click=lambda: create_version(refresh_deployment),
                ).props("dense").classes("bg-indigo-600 text-white text-xs")

            if not versions:
                ui.label("No versions yet. Create a snapshot after training.").classes(
                    "text-gray-400 text-xs"
                )
            for v in versions[:10]:
                readiness_v = v.get("deployment_readiness", "Not Ready")
                colour_v = _READINESS_COLOUR.get(readiness_v, "gray")
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-center justify-between gap-2"):
                        with ui.column().classes("gap-0"):
                            ui.label(
                                f"v{v.get('version_number', '?')}  —  {readiness_v}"
                            ).classes(f"font-semibold text-{colour_v}-700 text-sm")
                            ui.label(
                                f"Accuracy: {v.get('eval_score',0)*100:.0f}%  "
                                f"Approval: {v.get('approval_rate',0)*100:.0f}%  "
                                f"Created: {(v.get('created_at') or '')[:10]}"
                            ).classes("text-xs text-gray-500")
                        with ui.row().classes("gap-1 items-center"):
                            if v.get("is_deployed"):
                                ui.chip("Deployed", color="green").props("dense")
                            else:
                                vid = v["version_id"]
                                ui.button(
                                    "Request Deploy", icon="upload",
                                    on_click=lambda v_=vid: request_deployment_dialog(v_, refresh_deployment),
                                ).props("dense").classes("bg-green-600 text-white text-xs")

        # Approvals
        approvals_col.clear()
        with approvals_col:
            ui.label(f"Deployment Requests ({len(approvals)})").classes("font-semibold text-sm mb-1")
            if not approvals:
                ui.label("No deployment requests yet.").classes("text-gray-400 text-xs")
            for ap in approvals[:10]:
                status = ap.get("status", "pending")
                colour = {"pending": "orange", "approved": "green", "rejected": "red"}.get(status, "gray")
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-center justify-between gap-2"):
                        with ui.column().classes("gap-0"):
                            ui.label(
                                f"→ {ap.get('target_env','pilot').upper()}"
                                f"  Score: {ap.get('deployment_score',0)*100:.0f}%"
                                f"  Requested: {(ap.get('requested_at') or '')[:10]}"
                            ).classes("font-semibold text-sm")
                            if ap.get("reviewer_notes"):
                                ui.label(ap["reviewer_notes"][:80]).classes("text-xs text-gray-500")
                        with ui.row().classes("gap-1 items-center"):
                            ui.chip(status, color=colour).props("dense outline")
                            if status == "pending":
                                apid = ap["approval_id"]
                                ui.button(
                                    "Approve", icon="check",
                                    on_click=lambda a_=apid: process_approval(a_, "approved", refresh_deployment),
                                ).props("dense").classes("bg-green-600 text-white text-xs")
                                ui.button(
                                    "Reject", icon="close",
                                    on_click=lambda a_=apid: process_approval(a_, "rejected", refresh_deployment),
                                ).props("dense").classes("bg-red-100 text-red-700 text-xs")

    async def create_version(on_done) -> None:
        result = await training_service.create_version(agent_id, user_id)
        ui.notify(
            f"Version v{result['version_number']} created — {result['readiness']}",
            type="positive",
        )
        await on_done()

    async def request_deployment_dialog(version_id: str, on_done) -> None:
        with ui.dialog() as dlg, ui.card().classes("w-80"):
            ui.label("Request Deployment").classes("font-bold text-lg mb-2")
            env_sel = ui.select(
                options={"pilot": "Pilot", "production": "Production"},
                value="pilot", label="Target Environment",
            ).classes("w-full").props("outlined dense")

            async def submit() -> None:
                result = await training_service.request_deployment(
                    agent_id, version_id, env_sel.value, user_id
                )
                ui.notify("Deployment request submitted", type="positive")
                dlg.close()
                await on_done()

            with ui.row().classes("gap-2 justify-end mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat dense")
                ui.button("Submit", on_click=submit).classes("bg-indigo-600 text-white").props("dense")
        dlg.open()

    async def process_approval(approval_id: str, decision: str, on_done) -> None:
        await training_service.process_deployment_approval(
            approval_id, decision, user_id
        )
        ui.notify(
            f"Deployment {decision}", type="positive" if decision == "approved" else "warning"
        )
        await on_done()

    ui.timer(0.05, refresh_deployment, once=True)
    ui.button(
        "Refresh", icon="refresh",
        on_click=refresh_deployment,
    ).props("flat dense").classes("text-xs text-gray-500 mt-1")
