"""Context & Memory Management Dashboard — 10-tab production panel.

Tabs:
    Token Dashboard · Memory Versions · Compaction Engine · Memory Diff ·
    Memory Explorer · Importance Scoring · Context Optimizer · Forecasting ·
    Analytics · Export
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
# ── Shared helpers ────────────────────────────────────────────────────────────

def _pct_color(pct: float) -> str:
    if pct >= 90:
        return "#ef4444"
    if pct >= 70:
        return "#f59e0b"
    if pct >= 50:
        return "#3b82f6"
    return "#10b981"


def _bar(pct: float, color: str | None = None, label: str = "") -> None:
    color = color or _pct_color(pct)
    with ui.element("div").style("width:100%;margin:4px 0;"):
        if label:
            with ui.row().classes("justify-between items-center mb-1"):
                ui.label(label).style("font-size:.75rem;color:#94a3b8;")
                ui.label(f"{pct:.1f}%").style(f"font-size:.75rem;color:{color};font-weight:600;")
        with ui.element("div").style(
            "height:6px;background:#1e293b;border-radius:4px;overflow:hidden;"
        ):
            ui.element("div").style(
                f"width:{min(100,pct):.1f}%;height:100%;border-radius:4px;"
                f"background:linear-gradient(90deg,{color}88,{color});"
                "transition:width 1s cubic-bezier(.23,1,.32,1);"
            )


def _stat(label: str, value: str, icon: str, color: str = "#3b82f6") -> None:
    with ui.element("div").style(
        f"background:#0f1624;border:1px solid #1e293b;border-radius:12px;"
        f"padding:16px;display:flex;align-items:center;gap:12px;"
        f"min-width:160px;flex:1;"
    ):
        ui.icon(icon, size="1.6rem").style(f"color:{color};flex-shrink:0;")
        with ui.column().style("gap:0;"):
            ui.label(value).style(f"font-size:1.4rem;font-weight:700;color:{color};")
            ui.label(label).style("font-size:.72rem;color:#64748b;")


# ══════════════════════════════════════════════════════════════════════════════
# Tab 1: Token Dashboard
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_token_dashboard(session_id: str, user_id: int):
    from memory.context_manager import context_manager

<<<<<<< HEAD
    _help("Context & Memory Management", [
        "This dashboard shows how much of the LLM's context window is used and by what.",
        "Token Dashboard: see the breakdown of tokens — if total exceeds 80% of the window, compaction is needed.",
        "Compaction Engine: automatically reduces context size by summarising old conversation turns.",
        "Memory Versions: browse past memory snapshots — restore a snapshot if the agent 'forgot' something important.",
        "Snapshots tab: manually save a named snapshot before a major change so you can roll back.",
    ], tips=[
        "High token usage slows down responses and increases cost — run compaction proactively.",
        "The Forecasting tab predicts when the context will fill up based on current message velocity.",
    ])

=======
>>>>>>> origin/main
    container = ui.column().classes("w-full gap-4")

    async def load():
        bd = await context_manager.get_context_breakdown(session_id, user_id)
        container.clear()
        with container:
            pct      = bd["context_utilization_pct"]
            model    = bd["model_name"] or "unknown"
            max_ctx  = bd["max_context_tokens"]
            used     = bd["tokens_used"]
            remaining = bd["tokens_remaining"]
            bk       = bd["breakdown"]
            color    = _pct_color(pct)

            # Header stats
            with ui.row().classes("gap-3 flex-wrap w-full"):
                _stat("Model", model[:24], "smart_toy",   "#8b5cf6")
                _stat("Max Context", f"{max_ctx:,}", "open_in_full", "#3b82f6")
                _stat("Tokens Used",  f"{used:,}",  "data_usage",   color)
                _stat("Remaining",    f"{remaining:,}", "battery_charging_full", "#10b981")
                _stat("Utilization",  f"{pct:.1f}%", "pie_chart",  color)

            # Main utilisation gauge
            with ui.card().style(
                "background:#0f1624;border:1px solid #1e293b;"
                "border-radius:14px;padding:20px;width:100%;"
            ):
                ui.label("Context Window Utilisation").style(
                    "font-size:1rem;font-weight:600;color:#e2e8f0;margin-bottom:12px;"
                )
                _bar(pct, color=color)
                with ui.row().classes("gap-2 mt-2"):
                    ui.badge(f"Used {used:,} / {max_ctx:,} tokens").props(
                        f"color={'red' if pct>85 else 'orange' if pct>70 else 'blue'} rounded"
                    )
                    ui.badge(f"Messages: {bd['message_count']}").props("color=grey rounded")

            # Category breakdown
            categories = [
                ("System Prompt",     bk["system_prompt_tokens"],      "#8b5cf6", "settings"),
                ("User Messages",     bk["user_messages_tokens"],       "#3b82f6", "person"),
                ("Assistant Messages",bk["assistant_messages_tokens"],  "#06b6d4", "smart_toy"),
                ("Tool Calls",        bk["tool_calls_tokens"],          "#f59e0b", "build"),
                ("Memory Injection",  bk["memory_tokens"],              "#10b981", "psychology"),
                ("RAG Context",       bk["rag_tokens"],                 "#ec4899", "hub"),
                ("MCP Context",       bk["mcp_tokens"],                 "#a78bfa", "electrical_services"),
            ]
            with ui.card().style(
                "background:#0f1624;border:1px solid #1e293b;"
                "border-radius:14px;padding:20px;width:100%;"
            ):
                ui.label("Context Breakdown by Category").style(
                    "font-size:1rem;font-weight:600;color:#e2e8f0;margin-bottom:16px;"
                )
                for cat_label, tok, col, icon in categories:
                    cat_pct = (tok / max(1, used)) * 100
                    with ui.row().classes("items-center gap-3 mb-2"):
                        ui.icon(icon, size="1.1rem").style(f"color:{col};width:20px;")
                        with ui.column().style("flex:1;gap:2px;"):
                            with ui.row().classes("justify-between items-center"):
                                ui.label(cat_label).style("font-size:.8rem;color:#94a3b8;")
                                ui.label(f"{tok:,} tokens  ({cat_pct:.1f}%)").style(
                                    f"font-size:.78rem;color:{col};font-weight:600;"
                                )
                            _bar(cat_pct, color=col)

            # Context window visualiser (block diagram)
            with ui.card().style(
                "background:#0f1624;border:1px solid #1e293b;"
                "border-radius:14px;padding:20px;width:100%;"
            ):
                ui.label("Context Window Visualiser").style(
                    "font-size:1rem;font-weight:600;color:#e2e8f0;margin-bottom:12px;"
                )
                vis_blocks = [
                    ("System",    bk["system_prompt_tokens"],      "#7c3aed"),
                    ("User",      bk["user_messages_tokens"],       "#1d4ed8"),
                    ("Assistant", bk["assistant_messages_tokens"],  "#0e7490"),
                    ("Tools",     bk["tool_calls_tokens"],          "#b45309"),
                    ("Memory",    bk["memory_tokens"],              "#047857"),
                    ("RAG",       bk["rag_tokens"],                 "#9d174d"),
                    ("MCP",       bk["mcp_tokens"],                 "#6d28d9"),
                    ("FREE",      remaining,                         "#1e293b"),
                ]
                with ui.row().style("width:100%;height:40px;border-radius:8px;overflow:hidden;gap:1px;"):
                    for blk_label, blk_tok, blk_color in vis_blocks:
                        blk_pct = blk_tok / max(1, max_ctx) * 100
                        if blk_pct < 0.5:
                            continue
                        ui.element("div").style(
                            f"flex:{blk_pct:.2f};background:{blk_color};"
                            "height:100%;min-width:4px;"
                        ).tooltip(f"{blk_label}: {blk_tok:,} tokens ({blk_pct:.1f}%)")

                # Legend
                with ui.row().classes("flex-wrap gap-3 mt-2"):
                    for blk_label, _, blk_color in vis_blocks:
                        with ui.row().classes("items-center gap-1"):
                            ui.element("div").style(
                                f"width:10px;height:10px;background:{blk_color};"
                                "border-radius:2px;"
                            )
                            ui.label(blk_label).style("font-size:.7rem;color:#64748b;")

    await load()

    async def auto_snapshot():
        from memory.context_manager import context_manager as cm
        sid = await cm.save_snapshot(session_id, user_id)
        ui.notify(f"Snapshot saved: {sid[:8]}…", type="positive")

    with ui.row().classes("gap-2 mt-2"):
        ui.button("Refresh", icon="refresh", on_click=load).props("flat dense").style("color:#3b82f6;")
        ui.button("Save Snapshot", icon="camera", on_click=auto_snapshot).props("flat dense").style("color:#8b5cf6;")


# ══════════════════════════════════════════════════════════════════════════════
# Tab 2: Memory Versions
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_versions(session_id: str, user_id: int):
    from memory.compaction_engine import compaction_engine

    container = ui.column().classes("w-full gap-3")

    async def load():
        versions = await compaction_engine.list_all_versions(user_id, limit=100)
        container.clear()
        with container:
            if not versions:
                ui.label("No memory versions yet. Use the Compaction Engine tab to create one.").style(
                    "color:#64748b;font-size:.9rem;"
                )
                return

            # Group by session
            by_session: dict[str, list] = {}
            for v in versions:
                sid = v.get("session_id", "unknown")
                by_session.setdefault(sid, []).append(v)

            for sid_key, vers in by_session.items():
                with ui.expansion(
                    f"Session: {sid_key[:16]}…  ({len(vers)} versions)",
                    icon="account_tree"
                ).classes("w-full").style(
                    "background:#0f1624;border:1px solid #1e293b;border-radius:10px;margin-bottom:8px;"
                ):
                    cols = [
                        {"name": "label",    "label": "Label",       "field": "label",            "sortable": True},
                        {"name": "strategy", "label": "Strategy",    "field": "strategy",         "sortable": True},
                        {"name": "msg",      "label": "Messages",    "field": "message_count",    "sortable": True},
                        {"name": "raw",      "label": "Raw Tokens",  "field": "token_count_raw",  "sortable": True},
                        {"name": "compact",  "label": "Compact",     "field": "token_count_compact","sortable": True},
                        {"name": "ratio",    "label": "Ratio",       "field": "compression_ratio","sortable": True},
                        {"name": "ts",       "label": "Created",     "field": "created_at",       "sortable": True},
                        {"name": "actions",  "label": "",            "field": "version_id"},
                    ]
                    rows = []
                    for v in vers:
                        rows.append({
                            "version_id":         v["version_id"],
                            "label":              v["label"],
                            "strategy":           v["strategy"],
                            "message_count":      v["message_count"],
                            "token_count_raw":    v.get("token_count_raw", 0),
                            "token_count_compact": v.get("token_count_compact", 0),
                            "compression_ratio":  f"{v.get('compression_ratio', 1.0):.3f}",
                            "created_at":         v["created_at"][:19],
                        })

                    with ui.table(
                        columns=cols, rows=rows, row_key="version_id",
                        pagination={"rowsPerPage": 10}
                    ).classes("w-full text-sm") as tbl:
                        tbl.add_slot("body-cell-actions", """
                            <q-td :props="props">
                                <q-btn flat dense icon="preview" color="blue" size="sm"
                                    @click="$emit('view', props.row.version_id)" />
                                <q-btn flat dense icon="restore" color="green" size="sm"
                                    @click="$emit('restore', props.row.version_id)" />
                                <q-btn flat dense icon="delete" color="red" size="sm"
                                    @click="$emit('delete', props.row.version_id)" />
                            </q-td>
                        """)
                        tbl.on("view",    lambda e: asyncio.ensure_future(_view_version(e.args)))
                        tbl.on("restore", lambda e: asyncio.ensure_future(_restore_version(e.args, session_id, user_id)))
                        tbl.on("delete",  lambda e: asyncio.ensure_future(_delete_version(e.args, user_id, load)))

    async def _view_version(vid: str):
        ver = await compaction_engine.get_version(vid)
        if not ver:
            ui.notify("Version not found", type="negative")
            return
        with ui.dialog() as dlg, ui.card().style(
            "min-width:700px;max-width:900px;background:#0f1624;border:1px solid #1e293b;"
        ):
            ui.label(f"Version: {ver['label']}").style(
                "font-size:1.1rem;font-weight:600;color:#e2e8f0;margin-bottom:8px;"
            )
            with ui.row().classes("gap-2 mb-3"):
                ui.badge(ver["strategy"]).props("color=blue rounded")
                ui.badge(f"{ver['message_count']} messages").props("color=grey rounded")
                ui.badge(f"Ratio: {ver['compression_ratio']:.3f}").props("color=purple rounded")
            ui.label("Compressed Content:").style("font-size:.8rem;color:#64748b;margin-bottom:4px;")
            ui.textarea(value=ver["compressed_text"]).props("outlined readonly rows=16").classes("w-full").style(
                "font-family:monospace;font-size:.8rem;background:#070c18;color:#e2e8f0;"
            )
            ui.button("Close", on_click=dlg.close).props("flat dense").style("color:#64748b;margin-top:8px;")
        dlg.open()

    async def _restore_version(vid: str, sid: str, uid: int):
        result = await compaction_engine.restore_version(vid, sid, uid)
        if result.get("ok"):
            ui.notify(f"Restored: {result.get('strategy')} version", type="positive")
        else:
            ui.notify(result.get("error", "Restore failed"), type="negative")

    async def _delete_version(vid: str, uid: int, reload_fn):
        await compaction_engine.delete_version(vid, uid)
        ui.notify("Version deleted", type="positive")
        await reload_fn()

    with ui.row().classes("items-center gap-2 mb-3"):
        ui.label("Memory Version Tree").style("font-size:1rem;font-weight:600;color:#e2e8f0;")
        ui.button(icon="refresh", on_click=load).props("flat round dense").style("color:#3b82f6;")

    await load()


# ══════════════════════════════════════════════════════════════════════════════
# Tab 3: Compaction Engine
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_compaction(session_id: str, user_id: int):
    from memory.compaction_engine import compaction_engine
    from memory.memory_service import memory_service

    result_area = ui.column().classes("w-full gap-3")

    # Strategy selector
    strategy_sel = ui.select(
        label="Compaction Strategy",
        options={
            "abstractive":     "1. Abstractive Summary",
            "hierarchical":    "2. Hierarchical Compression",
            "fact_extraction": "3. Fact Extraction",
            "task_based":      "4. Task-Based Compression",
        },
        value="abstractive",
    ).props("outlined dense").classes("w-full max-w-sm").style(
        "background:#0f1624;color:#e2e8f0;"
    )

    # Thread selector (optional)
    thread_inp = ui.input(
        label="Thread ID (optional — blank = current session)",
        placeholder="Leave blank for entire session",
    ).props("outlined dense clearable").classes("w-full max-w-sm").style(
        "background:#0f1624;color:#e2e8f0;"
    )

    # Memory selection toggle
    memory_mode = ui.toggle(
        {"raw": "Use Raw", "compact": "Use Compact", "hybrid": "Hybrid"},
        value="raw"
    ).style("margin:8px 0;")

    async def run_compaction():
        strategy = strategy_sel.value
        thread   = thread_inp.value.strip() or ""

        ui.notify("Running compaction…", timeout=3000)
        msgs = await memory_service.get_conversations(user_id, limit=200, search="")
        if not msgs:
            ui.notify("No conversation history to compact.", type="warning")
            return

        # Map role field
        messages = [{"role": m["role"], "content": m["content"]} for m in msgs]

        fn_map = {
            "abstractive":     compaction_engine.compact_abstractive,
            "hierarchical":    compaction_engine.compact_hierarchical,
            "fact_extraction": compaction_engine.compact_fact_extraction,
            "task_based":      compaction_engine.compact_task_based,
        }
        fn = fn_map.get(strategy, compaction_engine.compact_abstractive)
        ver = await fn(messages, session_id, user_id, thread)

        result_area.clear()
        with result_area:
            with ui.card().style(
                "background:#0f1624;border:1px solid #10b981;"
                "border-radius:14px;padding:20px;width:100%;"
            ):
                ui.label("Compaction Complete").style(
                    "font-size:1rem;font-weight:600;color:#10b981;margin-bottom:12px;"
                )
                with ui.row().classes("gap-2 mb-3"):
                    ui.badge(ver["strategy"]).props("color=blue rounded")
                    ui.badge(f"Raw: {ver['token_count_raw']:,} tokens").props("color=orange rounded")
                    ui.badge(f"Compact: {ver['token_count_compact']:,} tokens").props("color=green rounded")
                    ui.badge(f"Ratio: {ver['compression_ratio']:.3f}").props("color=purple rounded")
                    ui.badge(f"Saved: {100*(1-ver['compression_ratio']):.1f}%").props("color=positive rounded")

                ui.label("Compressed Content:").style("font-size:.8rem;color:#64748b;margin-bottom:4px;")
                compact_view = ui.textarea(value="Loading…").props(
                    "outlined readonly rows=14"
                ).classes("w-full").style(
                    "font-family:monospace;font-size:.8rem;background:#070c18;color:#e2e8f0;"
                )
                # Fetch full text
                full = await compaction_engine.get_version(ver["version_id"])
                compact_view.value = full["compressed_text"] if full else ""

        ui.notify(
            f"Version {ver['version_id'][:8]}… created. "
            f"Saved {100*(1-ver['compression_ratio']):.0f}% tokens.",
            type="positive",
            timeout=6000,
        )

    async def create_raw_snapshot():
        msgs = await memory_service.get_conversations(user_id, limit=200, search="")
        messages = [{"role": m["role"], "content": m["content"]} for m in msgs]
        ver = await compaction_engine.create_raw_version(messages, session_id, user_id)
        ui.notify(f"Raw snapshot created: {ver['version_id'][:8]}…", type="positive")

    with ui.card().style(
        "background:#0f1624;border:1px solid #1e293b;border-radius:14px;padding:20px;width:100%;"
    ):
        ui.label("Compaction Engine").style(
            "font-size:1rem;font-weight:600;color:#e2e8f0;margin-bottom:16px;"
        )
        ui.label("Select a strategy and run compaction on the current session memory.").style(
            "font-size:.8rem;color:#64748b;margin-bottom:16px;"
        )

        strategy_sel
        thread_inp
        memory_mode

        # Strategy descriptions
        with ui.expansion("Strategy Guide", icon="info").classes("w-full mt-2").style(
            "border:1px solid #1e293b;border-radius:8px;"
        ):
            strategies_info = [
                ("Abstractive", "Executive summary + key decisions + open tasks. Best for high-level overviews."),
                ("Hierarchical", "Three-pass: chunk summaries → meta-summary → knowledge notes. Deep compression."),
                ("Fact Extraction", "Extracts entities, facts, and relationships as structured JSON."),
                ("Task-Based", "Preserves requirements/decisions/constraints. Strips all chit-chat."),
            ]
            for name, desc in strategies_info:
                with ui.row().classes("gap-2 items-start py-2"):
                    ui.badge(name).props("color=blue rounded")
                    ui.label(desc).style("font-size:.8rem;color:#94a3b8;")

        with ui.row().classes("gap-3 mt-4"):
            ui.button(
                "Run Compaction", icon="compress",
                on_click=run_compaction
            ).style(
                "background:linear-gradient(135deg,#1d4ed8,#7c3aed);"
                "color:white;border-radius:8px;font-weight:600;padding:8px 20px;"
            ).props("no-caps")
            ui.button(
                "Raw Snapshot", icon="camera_alt",
                on_click=create_raw_snapshot
            ).props("flat dense no-caps").style("color:#64748b;")

    result_area


# ══════════════════════════════════════════════════════════════════════════════
# Tab 4: Memory Diff
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_diff(user_id: int):
    from memory.compaction_engine import compaction_engine

    versions = await compaction_engine.list_all_versions(user_id, limit=50)
    ver_opts  = {v["version_id"]: f"{v['label']} ({v['strategy']}, {v['created_at'][:10]})" for v in versions}

    if len(ver_opts) < 2:
        ui.label("Need at least 2 versions to compare. Use the Compaction Engine to create versions.").style(
            "color:#64748b;"
        )
        return

    sel_a = ui.select(label="Version A", options=ver_opts,
                       value=list(ver_opts.keys())[0]).props("outlined dense").classes("w-full max-w-sm").style(
        "background:#0f1624;color:#e2e8f0;"
    )
    sel_b = ui.select(label="Version B", options=ver_opts,
                       value=list(ver_opts.keys())[min(1, len(ver_opts)-1)]).props("outlined dense").classes("w-full max-w-sm").style(
        "background:#0f1624;color:#e2e8f0;"
    )

    diff_area = ui.column().classes("w-full gap-3")

    async def run_diff():
        diff = await compaction_engine.diff_versions(sel_a.value, sel_b.value)
        if "error" in diff:
            ui.notify(diff["error"], type="negative")
            return

        diff_area.clear()
        with diff_area:
            # Summary badges
            with ui.row().classes("gap-2 mb-3"):
                delta = diff.get("token_delta", 0)
                ui.badge(f"Token delta: {'+' if delta>=0 else ''}{delta}").props(
                    f"color={'red' if delta>0 else 'green'} rounded"
                )
                imp = diff.get("compression_improvement", 0)
                ui.badge(f"Improvement: {imp:.1f}%").props(
                    f"color={'green' if imp>0 else 'orange'} rounded"
                )

            # Side-by-side text
            with ui.row().classes("gap-3 w-full"):
                with ui.card().style(
                    "flex:1;background:#0f1624;border:1px solid #1e293b;border-radius:12px;padding:16px;"
                ):
                    va = diff["version_a"]
                    ui.label(f"A: {va['label']}").style(
                        "font-size:.85rem;font-weight:600;color:#60a5fa;margin-bottom:8px;"
                    )
                    ui.label(f"{va['token_count']} tokens · {va['strategy']}").style(
                        "font-size:.72rem;color:#64748b;margin-bottom:8px;"
                    )
                    ui.textarea(value=diff["text_a"]).props("readonly rows=16 outlined").classes("w-full").style(
                        "font-size:.78rem;font-family:monospace;background:#070c18;color:#e2e8f0;"
                    )

                with ui.card().style(
                    "flex:1;background:#0f1624;border:1px solid #1e293b;border-radius:12px;padding:16px;"
                ):
                    vb = diff["version_b"]
                    ui.label(f"B: {vb['label']}").style(
                        "font-size:.85rem;font-weight:600;color:#a78bfa;margin-bottom:8px;"
                    )
                    ui.label(f"{vb['token_count']} tokens · {vb['strategy']}").style(
                        "font-size:.72rem;color:#64748b;margin-bottom:8px;"
                    )
                    ui.textarea(value=diff["text_b"]).props("readonly rows=16 outlined").classes("w-full").style(
                        "font-size:.78rem;font-family:monospace;background:#070c18;color:#e2e8f0;"
                    )

            # Diff annotations
            with ui.card().style(
                "background:#0f1624;border:1px solid #1e293b;border-radius:12px;padding:16px;width:100%;"
            ):
                ui.label("Diff Analysis").style(
                    "font-size:.9rem;font-weight:600;color:#e2e8f0;margin-bottom:12px;"
                )
                if diff.get("removed"):
                    ui.label("Removed / Summarised Information:").style("font-size:.78rem;color:#ef4444;font-weight:600;")
                    for line in diff["removed"][:10]:
                        ui.label(f"- {line[:120]}").style("font-size:.75rem;color:#ef444488;margin-left:12px;")
                if diff.get("added"):
                    ui.label("Added / Synthesised Information:").style("font-size:.78rem;color:#10b981;font-weight:600;margin-top:8px;")
                    for line in diff["added"][:10]:
                        ui.label(f"+ {line[:120]}").style("font-size:.75rem;color:#10b98188;margin-left:12px;")
                if diff.get("preserved"):
                    ui.label(f"Preserved lines: {len(diff['preserved'])}").style(
                        "font-size:.78rem;color:#64748b;margin-top:8px;"
                    )

    with ui.row().classes("gap-3 items-end mb-4"):
        sel_a
        sel_b
        ui.button("Compare", icon="compare", on_click=run_diff).style(
            "background:linear-gradient(135deg,#1d4ed8,#7c3aed);color:white;"
            "border-radius:8px;padding:8px 20px;font-weight:600;"
        ).props("no-caps")

    diff_area


# ══════════════════════════════════════════════════════════════════════════════
# Tab 5: Memory Explorer
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_explorer(user_id: int):
    from memory.compaction_engine import compaction_engine

    search_inp  = ui.input("Search across all memory…").props("outlined dense clearable").classes("w-full").style(
        "background:#0f1624;color:#e2e8f0;"
    )
    type_filter = ui.select(
        label="Memory Types",
        options=["conversation", "semantic", "episodic", "version"],
        multiple=True,
        value=["conversation", "semantic", "episodic", "version"],
    ).props("outlined dense use-chips").classes("w-full max-w-sm").style(
        "background:#0f1624;color:#e2e8f0;"
    )

    result_area = ui.column().classes("w-full gap-2")

    async def search():
        q = search_inp.value.strip()
        if not q:
            ui.notify("Enter a search query", type="warning")
            return
        types = type_filter.value if isinstance(type_filter.value, list) else [type_filter.value]
        results = await compaction_engine.search_all_memory(q, user_id, types=types)
        result_area.clear()
        with result_area:
            if not results:
                ui.label("No results found.").style("color:#64748b;")
                return
            ui.label(f"{len(results)} result(s) found:").style(
                "font-size:.85rem;color:#64748b;margin-bottom:4px;"
            )
            type_colors = {
                "conversation": "#3b82f6",
                "semantic":     "#8b5cf6",
                "episodic":     "#10b981",
                "version":      "#f59e0b",
            }
            for r in results:
                color = type_colors.get(r.get("memory_type", ""), "#64748b")
                with ui.card().style(
                    f"background:#0f1624;border:1px solid {color}22;"
                    "border-left:3px solid {color};border-radius:10px;padding:12px;width:100%;"
                ).style(f"border-left-color:{color};"):
                    with ui.row().classes("items-center gap-2 mb-1"):
                        ui.badge(r.get("memory_type", "?")).props(f"rounded").style(
                            f"background:{color}22;color:{color};font-size:.68rem;"
                        )
                        ui.label(r.get("role", "")).style("font-size:.72rem;color:#64748b;")
                        ui.label(r.get("created_at", "")[:19]).style("font-size:.7rem;color:#475569;")
                    ui.label((r.get("preview") or "")[:300]).style("font-size:.8rem;color:#94a3b8;")

    search_inp.on("keyup.enter", lambda: asyncio.ensure_future(search()))

    with ui.row().classes("gap-2 mb-4"):
        ui.button("Search", icon="search", on_click=search).style(
            "background:#1d4ed8;color:white;border-radius:8px;padding:6px 16px;"
        ).props("no-caps dense")
        type_filter

    result_area


# ══════════════════════════════════════════════════════════════════════════════
# Tab 6: Importance Scoring
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_importance(session_id: str, user_id: int):
    from memory.compaction_engine import compaction_engine
    from memory.memory_service import memory_service

    result_area = ui.column().classes("w-full gap-3")

    async def score_and_load():
        ui.notify("Scoring messages…", timeout=3000)
        msgs = await memory_service.get_conversations(user_id, limit=100, search="")
        messages = [{"role": m["role"], "content": m["content"]} for m in msgs]
        scored = await compaction_engine.score_messages(messages, session_id, user_id)

        result_area.clear()
        with result_area:
            level_colors = {
                "critical":   "#ef4444",
                "high":       "#f59e0b",
                "medium":     "#3b82f6",
                "low":        "#64748b",
                "disposable": "#374151",
            }
            # Summary badges
            by_level: dict[str, int] = {}
            for s in scored:
                lv = s.get("importance_level", "medium")
                by_level[lv] = by_level.get(lv, 0) + 1
            with ui.row().classes("gap-2 mb-3"):
                for lv, cnt in by_level.items():
                    color = level_colors.get(lv, "#64748b")
                    ui.badge(f"{lv}: {cnt}").props("rounded").style(
                        f"background:{color}22;color:{color};"
                    )

            cols = [
                {"name": "role",      "label": "Role",     "field": "role"},
                {"name": "preview",   "label": "Content",  "field": "preview"},
                {"name": "score",     "label": "Score",    "field": "importance_score", "sortable": True},
                {"name": "level",     "label": "Level",    "field": "importance_level", "sortable": True},
                {"name": "priority",  "label": "Priority", "field": "compression_priority"},
                {"name": "retention", "label": "Retention","field": "retention_policy"},
            ]
            rows = [
                {
                    "role":                 s["role"],
                    "preview":              s["content"][:80],
                    "importance_score":     f"{s['importance_score']:.2f}",
                    "importance_level":     s["importance_level"],
                    "compression_priority": s["compression_priority"],
                    "retention_policy":     s["retention_policy"],
                }
                for s in scored
            ]
            ui.table(
                columns=cols, rows=rows, row_key="preview",
                pagination={"rowsPerPage": 20}
            ).classes("w-full text-sm").style("background:#0f1624;")

    with ui.row().classes("gap-2 mb-4"):
        ui.button("Score Messages", icon="analytics", on_click=score_and_load).style(
            "background:linear-gradient(135deg,#1d4ed8,#7c3aed);"
            "color:white;border-radius:8px;padding:8px 20px;font-weight:600;"
        ).props("no-caps")

    ui.label(
        "Importance scoring analyses each conversation message to determine its value "
        "for compression decisions. Critical messages are never removed; disposable ones are dropped first."
    ).style("font-size:.8rem;color:#64748b;margin-bottom:8px;")

    result_area


# ══════════════════════════════════════════════════════════════════════════════
# Tab 7: Context Optimizer
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_optimizer(session_id: str, user_id: int):
    from memory.context_manager import context_manager

    result_area = ui.column().classes("w-full gap-3")

    async def analyze():
        plan = await context_manager.get_optimisation_plan(session_id, user_id)
        result_area.clear()
        with result_area:
            pct    = plan["utilization_pct"]
            action = plan["recommended_action"]
            color  = _pct_color(pct)

            action_labels = {
                "no_action":        ("All Good",   "#10b981", "check_circle"),
                "archive":          ("Archive",    "#3b82f6", "archive"),
                "summarize":        ("Summarize",  "#f59e0b", "summarize"),
                "compress":         ("Compress",   "#f59e0b", "compress"),
                "switch_to_compact":("Use Compact","#ef4444", "memory"),
            }
            lbl, acol, aicon = action_labels.get(action, ("Analyse", "#64748b", "info"))

            with ui.card().style(
                f"background:#0f1624;border:2px solid {acol}44;"
                "border-radius:14px;padding:20px;width:100%;"
            ):
                with ui.row().classes("items-center gap-3 mb-4"):
                    ui.icon(aicon, size="2rem").style(f"color:{acol};")
                    with ui.column().style("gap:2px;"):
                        ui.label("Context Optimisation Plan").style(
                            "font-size:1rem;font-weight:600;color:#e2e8f0;"
                        )
                        ui.label(f"Recommended action: {lbl}").style(f"font-size:.85rem;color:{acol};font-weight:600;")

                with ui.row().classes("gap-3 flex-wrap mb-4"):
                    _stat("Context Used", f"{plan['current_tokens']:,}", "data_usage", color)
                    _stat("Available",    f"{plan['available_tokens']:,}", "battery_charging_full", "#10b981")
                    _stat("Utilization",  f"{pct:.1f}%", "pie_chart", color)

                _bar(pct, color=color, label="Context Utilization")

                ui.label("Action Plan:").style(
                    "font-size:.85rem;font-weight:600;color:#e2e8f0;margin-top:16px;margin-bottom:8px;"
                )
                for act in plan.get("actions", []):
                    p_icons = {1: "🚨", 2: "⚠️", 3: "📋", 4: "💾", 5: "✅"}
                    emoji = p_icons.get(act["priority"], "•")
                    with ui.card().style(
                        "background:#111827;border:1px solid #1e293b;"
                        "border-radius:8px;padding:12px;margin-bottom:6px;"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.label(emoji).style("font-size:1.1rem;")
                            with ui.column().style("gap:2px;"):
                                ui.label(act["action"].replace("_", " ").title()).style(
                                    "font-size:.85rem;font-weight:600;color:#e2e8f0;"
                                )
                                ui.label(act["description"]).style("font-size:.78rem;color:#64748b;")

            # Category breakdown
            bk = plan.get("breakdown", {})
            with ui.card().style(
                "background:#0f1624;border:1px solid #1e293b;border-radius:14px;padding:20px;width:100%;"
            ):
                ui.label("Token Breakdown").style("font-size:.9rem;font-weight:600;color:#e2e8f0;margin-bottom:12px;")
                total = plan["current_tokens"] or 1
                for cat_key, cat_label, col in [
                    ("system_prompt_tokens",      "System Prompt",   "#8b5cf6"),
                    ("user_messages_tokens",       "User Messages",   "#3b82f6"),
                    ("assistant_messages_tokens",  "Assistant Msgs",  "#06b6d4"),
                    ("tool_calls_tokens",          "Tool Calls",      "#f59e0b"),
                    ("memory_tokens",              "Memory",          "#10b981"),
                    ("rag_tokens",                 "RAG",             "#ec4899"),
                    ("mcp_tokens",                 "MCP",             "#a78bfa"),
                ]:
                    tok = bk.get(cat_key, 0)
                    _bar(tok/total*100, color=col, label=f"{cat_label}: {tok:,}")

    with ui.row().classes("gap-2 mb-4"):
        ui.button("Analyze Now", icon="search", on_click=analyze).style(
            "background:linear-gradient(135deg,#1d4ed8,#7c3aed);"
            "color:white;border-radius:8px;padding:8px 20px;font-weight:600;"
        ).props("no-caps")

    ui.label(
        "The Context Optimizer evaluates the current token utilisation and recommends the best "
        "action to take before the next LLM call."
    ).style("font-size:.8rem;color:#64748b;margin-bottom:8px;")

    result_area


# ══════════════════════════════════════════════════════════════════════════════
# Tab 8: Forecasting
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_forecasting(session_id: str, user_id: int):
    from memory.context_manager import context_manager

    result_area = ui.column().classes("w-full gap-3")

    async def load():
        fc = await context_manager.get_token_forecast(session_id, user_id)
        result_area.clear()
        with result_area:
            pct    = fc["utilization_pct"]
            status = fc["status"]
            color  = _pct_color(pct)
            status_colors = {
                "healthy":  "#10b981",
                "moderate": "#3b82f6",
                "warning":  "#f59e0b",
                "critical": "#ef4444",
            }
            sc = status_colors.get(status, "#64748b")

            with ui.card().style(
                f"background:#0f1624;border:2px solid {sc}44;"
                "border-radius:14px;padding:20px;width:100%;"
            ):
                with ui.row().classes("items-center gap-3 mb-4"):
                    ui.icon("timeline", size="2rem").style(f"color:{sc};")
                    with ui.column().style("gap:2px;"):
                        ui.label("Token Exhaustion Forecast").style(
                            "font-size:1rem;font-weight:600;color:#e2e8f0;"
                        )
                        ui.label(f"Status: {status.title()}").style(f"font-size:.85rem;color:{sc};font-weight:600;")

                with ui.row().classes("gap-3 flex-wrap"):
                    _stat("Messages Remaining", str(fc["messages_remaining"]), "chat", sc)
                    _stat("Avg Tokens/Exchange", f"{int(fc['avg_tokens_per_exchange']):,}", "swap_horiz", "#3b82f6")
                    _stat("Tokens Left", f"{fc['tokens_remaining']:,}", "battery_charging_full", "#10b981")
                    _stat("Context Used", f"{pct:.1f}%", "pie_chart", color)

                ui.label(f"Estimated remaining interactions: {fc['context_exhaustion_eta']}").style(
                    f"font-size:1rem;font-weight:700;color:{sc};"
                    "margin-top:16px;margin-bottom:12px;"
                )

                _bar(pct, color=color, label="Context Used")

                # Status guidance
                guidance = {
                    "healthy":  "Context is healthy. You can continue without any action.",
                    "moderate": "Consider creating a compaction checkpoint to preserve headroom.",
                    "warning":  "Approaching limit — run compaction soon to avoid disruption.",
                    "critical": "Context critically full! Switch to compact memory immediately.",
                }
                with ui.card().style(
                    f"background:{sc}11;border:1px solid {sc}44;"
                    "border-radius:10px;padding:12px;margin-top:12px;"
                ):
                    ui.label(guidance.get(status, "")).style(f"font-size:.85rem;color:{sc};")

                # Forecast action
                action = fc.get("recommended_action", "no_action")
                if action != "no_action":
                    ui.label(f"Recommended: {action.replace('_', ' ').title()}").style(
                        "font-size:.85rem;font-weight:600;color:#f59e0b;margin-top:8px;"
                    )

    with ui.row().classes("gap-2 mb-4"):
        ui.button("Refresh Forecast", icon="refresh", on_click=load).style(
            "background:#1d4ed8;color:white;border-radius:8px;padding:8px 16px;"
        ).props("no-caps")

    await load()


# ══════════════════════════════════════════════════════════════════════════════
# Tab 9: Analytics
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_analytics(user_id: int):
    from memory.context_manager import context_manager

    data = await context_manager.get_memory_analytics(user_id, days=30)
    overview = await context_manager.get_platform_context_overview()

    # Platform overview
    with ui.row().classes("gap-3 flex-wrap w-full mb-4"):
        _stat("Snapshots (24h)", str(int(overview.get("total_snapshots") or 0)),          "camera", "#3b82f6")
        _stat("Avg Utilization", f"{overview.get('avg_utilization') or 0:.1f}%",           "pie_chart", "#8b5cf6")
        _stat("Peak Utilization", f"{overview.get('peak_utilization') or 0:.1f}%",         "trending_up", "#ef4444")
        _stat("Active Versions",  str(int(overview.get("total_versions") or 0)),           "account_tree", "#10b981")
        _stat("Avg Compression",  f"{overview.get('avg_compression_ratio') or 1.0:.3f}",  "compress", "#f59e0b")

    # Daily message growth chart
    daily = data.get("daily_growth", [])
    if daily:
        with ui.card().style(
            "background:#0f1624;border:1px solid #1e293b;border-radius:14px;padding:20px;width:100%;"
        ):
            ui.label("Memory Growth (last 30 days)").style(
                "font-size:.9rem;font-weight:600;color:#e2e8f0;margin-bottom:12px;"
            )
            chart_data = {
                "chart":  {"type": "area", "backgroundColor": "transparent"},
                "title":  {"text": ""},
                "xAxis":  {"categories": [r["day"] for r in daily],
                           "labels": {"style": {"color": "#64748b", "fontSize": "10px"}}},
                "yAxis":  {"title": {"text": "Messages", "style": {"color": "#64748b"}},
                           "gridLineColor": "#1e293b",
                           "labels": {"style": {"color": "#64748b"}}},
                "series": [
                    {"name": "Messages", "data": [r["messages"] for r in daily],
                     "color": "#3b82f6", "fillOpacity": 0.15},
                    {"name": "Est. Tokens (÷100)", "data": [int((r.get("est_tokens") or 0)/100) for r in daily],
                     "color": "#8b5cf6", "fillOpacity": 0.1},
                ],
                "credits": {"enabled": False},
                "legend":  {"itemStyle": {"color": "#94a3b8"}},
            }
            ui.highchart(chart_data).classes("w-full").style("height:240px;")

    # By-role token distribution
    by_role = data.get("by_role", [])
    if by_role:
        with ui.card().style(
            "background:#0f1624;border:1px solid #1e293b;border-radius:14px;padding:20px;width:100%;"
        ):
            ui.label("Token Distribution by Role").style(
                "font-size:.9rem;font-weight:600;color:#e2e8f0;margin-bottom:12px;"
            )
            role_colors = {"user": "#3b82f6", "assistant": "#8b5cf6", "system": "#f59e0b"}
            for r in by_role:
                role = r.get("role", "")
                col  = role_colors.get(role, "#64748b")
                toks = r.get("est_tokens") or 0
                cnt  = r.get("cnt") or 0
                with ui.row().classes("items-center gap-2 mb-1"):
                    ui.badge(role).props("rounded").style(f"background:{col}22;color:{col};min-width:80px;text-align:center;")
                    ui.label(f"{cnt:,} messages · {toks:,} est. tokens").style("font-size:.8rem;color:#94a3b8;")

    # Strategy compression stats
    by_strategy = data.get("by_strategy", [])
    if by_strategy:
        with ui.card().style(
            "background:#0f1624;border:1px solid #1e293b;border-radius:14px;padding:20px;width:100%;"
        ):
            ui.label("Compaction Strategy Effectiveness").style(
                "font-size:.9rem;font-weight:600;color:#e2e8f0;margin-bottom:12px;"
            )
            for s in by_strategy:
                strat = s.get("strategy", "?")
                ratio = s.get("avg_ratio") or 1.0
                cnt   = s.get("cnt") or 0
                improvement = max(0, (1 - ratio) * 100)
                with ui.row().classes("items-center gap-2 mb-2"):
                    ui.badge(strat).props("color=blue rounded")
                    ui.label(f"{cnt} versions · avg ratio {ratio:.3f} · saves {improvement:.0f}%").style(
                        "font-size:.8rem;color:#94a3b8;"
                    )
                    _bar(improvement, color="#10b981")


# ══════════════════════════════════════════════════════════════════════════════
# Tab 10: Export
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_export(user_id: int):
    export_types_sel = ui.select(
        label="What to Export",
        options={
            "raw":        "Raw Conversation History",
            "versions":   "Memory Versions",
            "semantic":   "Semantic Memory (Facts)",
            "importance": "Importance Scores",
            "audit":      "Compaction Audit",
        },
        multiple=True,
        value=["raw", "versions"],
    ).props("outlined dense use-chips").classes("w-full max-w-lg").style(
        "background:#0f1624;color:#e2e8f0;"
    )

    fmt_sel = ui.select(
        label="Format",
        options={"json": "JSON", "csv": "CSV", "markdown": "Markdown"},
        value="json",
    ).props("outlined dense").classes("w-full max-w-xs").style(
        "background:#0f1624;color:#e2e8f0;"
    )

    async def do_export():
        from memory.compaction_engine import compaction_engine
        types = export_types_sel.value
        if not types:
            ui.notify("Select at least one export type", type="warning")
            return
        types_list = types if isinstance(types, list) else [types]
        fmt   = fmt_sel.value or "json"
        ui.notify("Generating export…", timeout=3000)
        content, filename = await compaction_engine.export_memory(user_id, types_list, fmt)
        # Offer download via data URI
        import base64
        b64 = base64.b64encode(content).decode()
        mime = {"json": "application/json", "csv": "text/csv", "markdown": "text/plain"}.get(fmt, "application/json")
        ui.run_javascript(f"""
            const a = document.createElement('a');
            a.href = 'data:{mime};base64,{b64}';
            a.download = '{filename}';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        """)
        ui.notify(f"Export ready: {filename}", type="positive", timeout=6000)

    with ui.card().style(
        "background:#0f1624;border:1px solid #1e293b;border-radius:14px;padding:24px;width:100%;"
    ):
        ui.label("Export Memory Data").style(
            "font-size:1rem;font-weight:600;color:#e2e8f0;margin-bottom:16px;"
        )
        ui.label(
            "Export any combination of memory types in JSON, CSV, or Markdown format. "
            "The file is generated client-side and downloaded immediately."
        ).style("font-size:.8rem;color:#64748b;margin-bottom:20px;")

        export_types_sel
        fmt_sel

        export_formats_info = [
            ("JSON",     "Structured data, machine-readable, full fidelity."),
            ("CSV",      "Tabular, compatible with Excel / Google Sheets."),
            ("Markdown", "Human-readable report format."),
        ]
        with ui.row().classes("gap-3 mt-4 flex-wrap"):
            for fmt_name, fmt_desc in export_formats_info:
                with ui.card().style(
                    "background:#111827;border:1px solid #1e293b;border-radius:8px;padding:12px;min-width:160px;"
                ):
                    ui.label(fmt_name).style("font-size:.85rem;font-weight:600;color:#e2e8f0;")
                    ui.label(fmt_desc).style("font-size:.72rem;color:#64748b;")

        ui.button(
            "Download Export", icon="download", on_click=do_export
        ).style(
            "background:linear-gradient(135deg,#1d4ed8,#7c3aed);"
            "color:white;border-radius:8px;padding:10px 24px;"
            "font-weight:600;margin-top:20px;"
        ).props("no-caps")


# ══════════════════════════════════════════════════════════════════════════════
# Compaction audit sub-tab (integrated in Overview)
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_compaction_audit(user_id: int):
    from memory.compaction_engine import compaction_engine

    container = ui.column().classes("w-full")

    async def load():
        logs = await compaction_engine.get_compaction_audit(user_id, limit=100)
        container.clear()
        with container:
            if not logs:
                ui.label("No compaction audit events yet.").style("color:#64748b;")
                return
            cols = [
                {"name": "ts",      "label": "Time",      "field": "created_at",  "sortable": True},
                {"name": "action",  "label": "Action",    "field": "action"},
                {"name": "version", "label": "Version ID","field": "version_id"},
                {"name": "session", "label": "Session",   "field": "session_id"},
            ]
            rows = [
                {
                    "created_at": l["created_at"][:19],
                    "action":     l["action"],
                    "version_id": l.get("version_id", "")[:12] + "…" if l.get("version_id") else "",
                    "session_id": l.get("session_id", "")[:12] + "…" if l.get("session_id") else "",
                }
                for l in logs
            ]
            ui.table(
                columns=cols, rows=rows, row_key="ts",
                pagination={"rowsPerPage": 20}
            ).classes("w-full text-sm").style("background:#0f1624;")

    with ui.row().classes("items-center gap-2 mb-2"):
        ui.label("Compaction Audit Log").style("font-size:.9rem;font-weight:600;color:#e2e8f0;")
        ui.button(icon="refresh", on_click=load).props("flat round dense").style("color:#3b82f6;")

    await load()


# ══════════════════════════════════════════════════════════════════════════════
# Context Snapshots sub-tab
# ══════════════════════════════════════════════════════════════════════════════

async def _tab_snapshots(session_id: str, user_id: int):
    from memory.context_manager import context_manager

    container = ui.column().classes("w-full gap-3")

    async def load():
        history = await context_manager.get_snapshot_history(user_id, hours=48)
        container.clear()
        with container:
            if not history:
                ui.label("No snapshots yet. Click 'Save Snapshot' on the Token Dashboard tab.").style(
                    "color:#64748b;"
                )
                return

            # Mini chart
            if len(history) >= 2:
                chart_rows = list(reversed(history[-50:]))
                chart_data = {
                    "chart":  {"type": "spline", "backgroundColor": "transparent"},
                    "title":  {"text": ""},
                    "xAxis":  {"categories": [r["created_at"][11:16] for r in chart_rows],
                               "labels": {"style": {"color": "#64748b", "fontSize": "9px"}}},
                    "yAxis":  {"title": {"text": "Utilization %", "style": {"color": "#64748b"}},
                               "max": 100, "gridLineColor": "#1e293b",
                               "labels": {"style": {"color": "#64748b"}}},
                    "series": [{"name": "Utilization %",
                                "data": [r.get("utilization_pct") or 0 for r in chart_rows],
                                "color": "#3b82f6"}],
                    "credits": {"enabled": False},
                }
                with ui.card().style(
                    "background:#0f1624;border:1px solid #1e293b;border-radius:12px;padding:16px;width:100%;"
                ):
                    ui.label("Utilization History").style("font-size:.85rem;font-weight:600;color:#e2e8f0;margin-bottom:8px;")
                    ui.highchart(chart_data).classes("w-full").style("height:180px;")

            # Table
            cols = [
                {"name": "ts",      "label": "Time",          "field": "created_at",    "sortable": True},
                {"name": "model",   "label": "Model",         "field": "model_name"},
                {"name": "session", "label": "Session",       "field": "session_id"},
                {"name": "used",    "label": "Tokens Used",   "field": "tokens_used",   "sortable": True},
                {"name": "pct",     "label": "Utilization %", "field": "utilization_pct","sortable": True},
            ]
            rows = [
                {
                    "created_at":     r["created_at"][:19],
                    "model_name":     r.get("model_name", "?")[:24],
                    "session_id":     r.get("session_id", "")[:12] + "…" if r.get("session_id") else "",
                    "tokens_used":    r.get("tokens_used") or 0,
                    "utilization_pct": f"{r.get('utilization_pct') or 0:.1f}%",
                }
                for r in history
            ]
            ui.table(
                columns=cols, rows=rows, row_key="created_at",
                pagination={"rowsPerPage": 20}
            ).classes("w-full text-sm").style("background:#0f1624;")

    with ui.row().classes("items-center gap-2 mb-2"):
        ui.button(icon="refresh", on_click=load).props("flat round dense").style("color:#3b82f6;")

    await load()


# ══════════════════════════════════════════════════════════════════════════════
# Main page
# ══════════════════════════════════════════════════════════════════════════════

@ui.page("/context-memory")
async def context_memory_page():
<<<<<<< HEAD
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("context-memory"):
        return

=======
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
>>>>>>> origin/main
    nav_bar("context-memory")

    user_id    = app.storage.user.get("user_id", 1)
    session_id = app.storage.user.get("session_id", "")

    with ui.column().classes("w-full p-4 gap-2"):
        with ui.row().classes("items-center gap-3 mb-1"):
            ui.icon("memory", size="1.8rem").style("color:#3b82f6;")
            with ui.column().style("gap:0;"):
                ui.label("Context & Memory Management").style(
                    "font-size:1.5rem;font-weight:700;"
                    "background:linear-gradient(135deg,#60a5fa,#a78bfa,#22d3ee);"
                    "-webkit-background-clip:text;-webkit-text-fill-color:transparent;"
                    "background-clip:text;"
                )
                ui.label(
                    "Token management · Context window · Memory versioning · Compaction · Analytics"
                ).style("font-size:.8rem;color:#64748b;")

        with ui.tabs().classes("w-full") as tabs:
            t_tokens    = ui.tab("tokens",     label="Token Dashboard",    icon="data_usage")
            t_versions  = ui.tab("versions",   label="Memory Versions",    icon="account_tree")
            t_compact   = ui.tab("compact",    label="Compaction Engine",  icon="compress")
            t_diff      = ui.tab("diff",       label="Memory Diff",        icon="compare")
            t_explorer  = ui.tab("explorer",   label="Memory Explorer",    icon="search")
            t_importance= ui.tab("importance", label="Importance",         icon="star")
            t_optimizer = ui.tab("optimizer",  label="Context Optimizer",  icon="auto_fix_high")
            t_forecast  = ui.tab("forecast",   label="Forecasting",        icon="timeline")
            t_analytics = ui.tab("analytics",  label="Analytics",          icon="bar_chart")
            t_export    = ui.tab("export",     label="Export",             icon="download")
            t_audit     = ui.tab("audit",      label="Audit",              icon="fact_check")
            t_snapshots = ui.tab("snapshots",  label="Snapshots",          icon="camera")

        with ui.tab_panels(tabs, value=t_tokens).classes("w-full mt-2"):
            with ui.tab_panel(t_tokens):
                await _tab_token_dashboard(session_id, user_id)
            with ui.tab_panel(t_versions):
                await _tab_versions(session_id, user_id)
            with ui.tab_panel(t_compact):
                await _tab_compaction(session_id, user_id)
            with ui.tab_panel(t_diff):
                await _tab_diff(user_id)
            with ui.tab_panel(t_explorer):
                await _tab_explorer(user_id)
            with ui.tab_panel(t_importance):
                await _tab_importance(session_id, user_id)
            with ui.tab_panel(t_optimizer):
                await _tab_optimizer(session_id, user_id)
            with ui.tab_panel(t_forecast):
                await _tab_forecasting(session_id, user_id)
            with ui.tab_panel(t_analytics):
                await _tab_analytics(user_id)
            with ui.tab_panel(t_export):
                await _tab_export(user_id)
            with ui.tab_panel(t_audit):
                await _tab_compaction_audit(user_id)
            with ui.tab_panel(t_snapshots):
                await _tab_snapshots(session_id, user_id)
