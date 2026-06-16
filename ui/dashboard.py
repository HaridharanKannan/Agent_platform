"""Dashboard page — animated, feature-rich dark-mode overview."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from nicegui import ui, app

from models.ollama_client import ollama_client
from sessions.session_manager import session_manager
from audit.audit_logger import audit_logger
from database.init_db import get_connection


<<<<<<< HEAD
# Panels visible per role.  super_admin and admin see everything.
# viewer sees only chat + console; other roles get intermediate access.
_ROLE_PANELS: dict[str, set[str]] = {
    "super_admin": {
        "dashboard","chat","workflows","agents","mcp","memory",
        "context-memory","rag","monitoring","audit","admin",
    },
    "admin": {
        "dashboard","chat","workflows","agents","mcp","memory",
        "context-memory","rag","monitoring","audit","admin",
    },
    "developer": {
        "dashboard","chat","workflows","agents","mcp","memory",
        "context-memory","rag","monitoring","admin",
    },
    "operator": {
        "dashboard","chat","mcp","monitoring","admin",
    },
    "viewer": {"chat","admin"},
}

_ALL_PANELS = {
    "dashboard","chat","workflows","agents","mcp","memory",
    "context-memory","rag","monitoring","audit","admin",
}


def get_visible_panels(role: str) -> set[str]:
    """Return the set of panel IDs visible to *role* (in-memory defaults)."""
    return _ROLE_PANELS.get(role, {"chat", "admin"})


=======
>>>>>>> origin/main
def require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


<<<<<<< HEAD
def require_panel(panel_id: str) -> bool:
    """Redirect to /chat if the current user's role cannot see *panel_id*."""
    if not require_auth():
        return False
    role = app.storage.user.get("role", "viewer")
    if panel_id not in get_visible_panels(role):
        ui.navigate.to("/chat")
        return False
    return True


def nav_bar(current: str = "dashboard"):
    role      = app.storage.user.get("role", "viewer")
    is_admin  = role in ("admin", "super_admin")
    visible   = get_visible_panels(role)
=======
def nav_bar(current: str = "dashboard"):
    role     = app.storage.user.get("role", "viewer")
    is_admin = role in ("admin", "super_admin")
>>>>>>> origin/main

    # ── Global dark theme + animations (injected once per page) ──────────
    ui.add_head_html("""<style>
    /* ── AI Agent Platform — Dark Theme + Animations ─── */
    :root{
      --bg0:#070c18;--bg1:#0d1117;--bg2:#111827;--bg3:#1a2035;--bg4:#1e293b;
      --border:#243044;--t1:#e2e8f0;--t2:#94a3b8;--t3:#475569;
      --blue:#3b82f6;--blue-l:#60a5fa;--purple:#8b5cf6;--cyan:#06b6d4;
      --green:#10b981;--orange:#f59e0b;--red:#ef4444;
    }
    body,html{background:var(--bg0)!important;color:var(--t1)!important;}
    .nicegui-content,.q-page{background:transparent!important;}
    *{scrollbar-width:thin;scrollbar-color:#243044 #0d1117;}
    ::-webkit-scrollbar{width:5px;height:5px;}
    ::-webkit-scrollbar-track{background:#0d1117;}
    ::-webkit-scrollbar-thumb{background:#243044;border-radius:3px;}
    ::-webkit-scrollbar-thumb:hover{background:#3b82f6;}
    .q-card{background:#0f1624!important;color:#e2e8f0!important;border:1px solid #1e293b!important;border-radius:12px!important;}
    .q-field__control{background:#131d2e!important;border-radius:8px!important;}
    .q-field__native,.q-field__input{color:#e2e8f0!important;}
    .q-field__label{color:#94a3b8!important;}
    .q-field--outlined .q-field__control:before{border-color:#243044!important;}
    .q-field--focused .q-field__control:before{border-color:#3b82f6!important;border-width:2px!important;}
    .q-field--focused .q-field__label{color:#60a5fa!important;}
    .q-menu{background:#131d2e!important;border:1px solid #243044!important;box-shadow:0 12px 40px rgba(0,0,0,.7)!important;border-radius:10px!important;}
    .q-item{color:#e2e8f0!important;}
    .q-item:hover,.q-item--active{background:#1e2d47!important;}
    .q-virtual-scroll__content{background:#131d2e!important;}
    .q-table{background:#0d1117!important;border-radius:10px!important;overflow:hidden!important;}
    .q-table thead th{background:#111827!important;color:#94a3b8!important;font-size:.7rem!important;text-transform:uppercase!important;letter-spacing:.06em!important;border-color:#1e293b!important;}
    .q-table tbody td{color:#e2e8f0!important;border-color:#1a2035!important;}
    .q-table tbody tr:hover td{background:#1a2035!important;}
    .q-tabs{background:transparent!important;border-bottom:1px solid #1e293b!important;}
    .q-tab{color:#94a3b8!important;font-size:.72rem!important;text-transform:uppercase!important;letter-spacing:.06em!important;}
    .q-tab--active{color:#60a5fa!important;}
    .q-tabs__slider{background:linear-gradient(90deg,#3b82f6,#8b5cf6)!important;height:2px!important;}
    .q-tab-panel,.q-tab-panels{background:transparent!important;}
    .q-dialog__inner>div{background:#0f1624!important;border:1px solid #243044!important;box-shadow:0 30px 60px rgba(0,0,0,.8)!important;border-radius:14px!important;}
    .q-splitter__separator{background:#1e293b!important;}
    .q-splitter__separator-area:hover{background:#3b82f6!important;opacity:.6;}
    .q-scrollarea__thumb{background:#243044!important;border-radius:3px!important;}
    .q-expansion-item{border:1px solid #1e293b!important;border-radius:10px!important;margin-bottom:6px!important;}
    .q-expansion-item__container{background:#0f1624!important;}
    .q-expansion-item__toggle-icon{color:#94a3b8!important;}
    .q-tooltip{background:#1a2035!important;color:#e2e8f0!important;border:1px solid #243044!important;font-size:.75rem!important;border-radius:6px!important;}
    .q-notification{background:#1a2035!important;color:#e2e8f0!important;border-radius:10px!important;border-left:3px solid #3b82f6!important;}
    .q-btn--flat:hover{background:rgba(255,255,255,.07)!important;}
    .q-toggle__track{background:#243044!important;}
    .q-separator{background:#1e293b!important;}
    .q-header{border-bottom:1px solid rgba(59,130,246,.15)!important;}
    .q-chip{border-radius:6px!important;font-size:.7rem!important;}
    .q-badge{font-weight:600!important;letter-spacing:.03em!important;}
    /* Nav */
    .nav-active{background:rgba(59,130,246,.18)!important;border:1px solid rgba(59,130,246,.35)!important;border-radius:7px!important;color:#60a5fa!important;box-shadow:0 0 12px rgba(59,130,246,.2)!important;}
    .grad-text{background:linear-gradient(135deg,#60a5fa 0%,#a78bfa 50%,#22d3ee 100%);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}
    .panel-dark{background:#0d1117!important;}
    .card-dark{background:#0f1624!important;border:1px solid #1e293b!important;border-radius:12px!important;}
    .sidebar-dark{background:#070c18!important;border-right:1px solid #1e293b!important;}
    .bubble-agent{background:#111827!important;border:1px solid #1e293b!important;border-radius:16px 16px 16px 4px!important;}
    .status-strip{background:#070c18!important;border-top:1px solid #1e293b!important;}
    .composer-bar{background:#0a0e1a!important;border-top:1px solid #1e293b!important;}
    .tab-bar{background:#070c18!important;border-bottom:1px solid #1e293b!important;}
    .right-panel{background:#070c18!important;border-left:1px solid #1e293b!important;}

    /* ── Animations ──────────────────────────────────────── */
    @keyframes fadeInUp{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:translateY(0)}}
    @keyframes fadeInLeft{from{opacity:0;transform:translateX(-20px)}to{opacity:1;transform:translateX(0)}}
    @keyframes fadeInRight{from{opacity:0;transform:translateX(20px)}to{opacity:1;transform:translateX(0)}}
    @keyframes zoomIn{from{opacity:0;transform:scale(.85)}to{opacity:1;transform:scale(1)}}
    @keyframes pulseRing{0%{box-shadow:0 0 0 0 rgba(59,130,246,.5)}70%{box-shadow:0 0 0 10px rgba(59,130,246,0)}100%{box-shadow:0 0 0 0 rgba(59,130,246,0)}}
    @keyframes pulseGreen{0%{box-shadow:0 0 0 0 rgba(16,185,129,.5)}70%{box-shadow:0 0 0 8px rgba(16,185,129,0)}100%{box-shadow:0 0 0 0 rgba(16,185,129,0)}}
    @keyframes shimmer{0%{background-position:-200% 0}100%{background-position:200% 0}}
    @keyframes spin{to{transform:rotate(360deg)}}
    @keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
    @keyframes gradShift{0%{background-position:0% 50%}50%{background-position:100% 50%}100%{background-position:0% 50%}}
    @keyframes dotBounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}
    @keyframes borderGlow{0%,100%{border-color:rgba(59,130,246,.2)}50%{border-color:rgba(99,102,241,.7)}}
    @keyframes scanline{from{top:-10%}to{top:110%}}
    @keyframes ticker{0%{transform:translateY(0)}100%{transform:translateY(-50%)}}
    @keyframes countUp{from{opacity:0;transform:scale(.6) translateY(8px)}to{opacity:1;transform:scale(1) translateY(0)}}

    /* Utility animation classes */
    .anim-fade-up{animation:fadeInUp .55s cubic-bezier(.23,1,.32,1) both}
    .anim-fade-left{animation:fadeInLeft .5s cubic-bezier(.23,1,.32,1) both}
    .anim-fade-right{animation:fadeInRight .5s cubic-bezier(.23,1,.32,1) both}
    .anim-zoom{animation:zoomIn .45s cubic-bezier(.23,1,.32,1) both}
    .anim-float{animation:float 3s ease-in-out infinite}
    .anim-spin{animation:spin 1s linear infinite}
    .anim-spin-slow{animation:spin 4s linear infinite}
    .anim-count{animation:countUp .6s cubic-bezier(.23,1,.32,1) both}

    /* Staggered children */
    .stagger>*:nth-child(1){animation:fadeInUp .55s .00s cubic-bezier(.23,1,.32,1) both}
    .stagger>*:nth-child(2){animation:fadeInUp .55s .08s cubic-bezier(.23,1,.32,1) both}
    .stagger>*:nth-child(3){animation:fadeInUp .55s .16s cubic-bezier(.23,1,.32,1) both}
    .stagger>*:nth-child(4){animation:fadeInUp .55s .24s cubic-bezier(.23,1,.32,1) both}
    .stagger>*:nth-child(5){animation:fadeInUp .55s .32s cubic-bezier(.23,1,.32,1) both}
    .stagger>*:nth-child(6){animation:fadeInUp .55s .40s cubic-bezier(.23,1,.32,1) both}

    /* Card hover lift */
    .card-lift{transition:transform .2s ease,box-shadow .2s ease;cursor:default;}
    .card-lift:hover{transform:translateY(-4px);box-shadow:0 16px 48px rgba(0,0,0,.5)!important;}

    /* Gradient animated border on hover */
    .grad-border-hover{border:1px solid #1e293b!important;transition:border-color .3s;}
    .grad-border-hover:hover{border-color:#3b82f6!important;box-shadow:0 0 20px rgba(59,130,246,.15)!important;}

    /* Pulse status dot */
    .dot-online{width:8px;height:8px;border-radius:50%;background:#10b981;display:inline-block;animation:pulseGreen 2s infinite;}
    .dot-offline{width:8px;height:8px;border-radius:50%;background:#ef4444;display:inline-block;}
    .dot-busy{width:8px;height:8px;border-radius:50%;background:#f59e0b;display:inline-block;animation:pulseRing 1.5s infinite;}

    /* Progress bar */
    .prog-track{height:5px;background:#1e293b;border-radius:3px;overflow:hidden;}
    .prog-fill{height:100%;border-radius:3px;transition:width 1s cubic-bezier(.23,1,.32,1);}
    .prog-fill-blue{background:linear-gradient(90deg,#1d4ed8,#3b82f6);}
    .prog-fill-purple{background:linear-gradient(90deg,#6d28d9,#8b5cf6);}
    .prog-fill-green{background:linear-gradient(90deg,#047857,#10b981);}
    .prog-fill-orange{background:linear-gradient(90deg,#b45309,#f59e0b);}
    .prog-fill-red{background:linear-gradient(90deg,#b91c1c,#ef4444);}
    .prog-shimmer{
      background:linear-gradient(90deg,#1d4ed8 0%,#3b82f6 40%,#8b5cf6 60%,#1d4ed8 100%);
      background-size:200% 100%;animation:shimmer 2s infinite linear;
    }

    /* Typing dots */
    .typing-dot{width:5px;height:5px;border-radius:50%;background:#3b82f6;display:inline-block;margin:0 2px;animation:dotBounce 1.4s infinite ease-in-out both;}
    .typing-dot:nth-child(1){animation-delay:-.32s}
    .typing-dot:nth-child(2){animation-delay:-.16s}

    /* Hero gradient animated bg */
    .hero-bg{
      background:linear-gradient(135deg,#0a0e1a 0%,#0f1635 30%,#0a1628 60%,#070c18 100%);
      background-size:300% 300%;animation:gradShift 12s ease infinite;
      position:relative;overflow:hidden;
    }
    .hero-bg::before{
      content:'';position:absolute;inset:0;
      background:radial-gradient(ellipse at 20% 50%,rgba(59,130,246,.06) 0%,transparent 60%),
                 radial-gradient(ellipse at 80% 20%,rgba(139,92,246,.06) 0%,transparent 60%);
      pointer-events:none;
    }

    /* Activity ticker */
    .ticker-wrap{overflow:hidden;height:100%;position:relative;}
    .ticker-list{display:flex;flex-direction:column;gap:6px;}

    /* Scanline overlay (subtle retro effect on hero) */
    .scanline{pointer-events:none;position:absolute;left:0;right:0;height:2px;
              background:rgba(255,255,255,.015);animation:scanline 6s linear infinite;z-index:0;}

    /* MCP server status row */
    .mcp-row{display:flex;align-items:center;gap:10px;padding:8px 12px;border-radius:8px;
             border:1px solid #1e293b;margin-bottom:6px;transition:background .2s;}
    .mcp-row:hover{background:#111827;}

    /* Metric gauge circle */
    .gauge-ring{transform:rotate(-90deg);transform-origin:center;}

    /* Neon glow utilities */
    .glow-blue{box-shadow:0 0 20px rgba(59,130,246,.3);}
    .glow-purple{box-shadow:0 0 20px rgba(139,92,246,.3);}
    .glow-green{box-shadow:0 0 20px rgba(16,185,129,.3);}
    .glow-cyan{box-shadow:0 0 20px rgba(6,182,212,.3);}

    /* Recent chat item */
    .chat-item{padding:9px 12px;border-radius:9px;border:1px solid #1e293b;
               cursor:pointer;transition:all .18s;}
    .chat-item:hover{border-color:#3b82f6;background:#111827;transform:translateX(3px);}

    /* Stat value animation target */
    .stat-val{animation:countUp .7s cubic-bezier(.23,1,.32,1) both;}
    </style>""")

<<<<<<< HEAD
    def _vis(panel_id: str) -> bool:
        return panel_id in visible

    pages = [
        ("dashboard",      "Dashboard",  "dashboard",            _vis("dashboard")),
        ("chat",           "Chat",       "chat",                 _vis("chat")),
        ("workflows",      "Workflows",  "account_tree",         _vis("workflows")),
        ("agents",         "Agents",     "smart_toy",            _vis("agents")),
        ("mcp",            "MCP",        "electrical_services",  _vis("mcp")),
        ("memory",         "Memory",     "psychology",           _vis("memory")),
        ("context-memory", "Context",    "token",                _vis("context-memory")),
        ("rag",            "RAG Studio", "hub",                  _vis("rag")),
        ("monitoring",     "Monitor",    "monitor_heart",        _vis("monitoring")),
        ("audit",          "Audit",      "fact_check",           _vis("audit") and is_admin),
        ("admin",          "Console",    "admin_panel_settings", _vis("admin")),
=======
    pages = [
        ("dashboard",   "Dashboard",  "dashboard",            True),
        ("chat",        "Chat",       "chat",                 True),
        ("workflows",   "Workflows",  "account_tree",         True),
        ("agents",      "Agents",     "smart_toy",            True),
        ("mcp",         "MCP",        "electrical_services",  True),
        ("memory",         "Memory",     "psychology",           True),
        ("context-memory", "Context",  "token",                True),
        ("rag",            "RAG Studio","hub",                 True),
        ("monitoring",  "Monitor",    "monitor_heart",        True),
        ("documents",   "Documents",  "description",          True),
        ("audit",       "Audit",      "fact_check",           is_admin),
        ("admin",       "Console",    "admin_panel_settings", True),
>>>>>>> origin/main
    ]

    with ui.header().style(
        "background:linear-gradient(135deg,#070c18 0%,#0d1220 50%,#070c18 100%);"
        "border-bottom:1px solid rgba(59,130,246,.15);"
        "padding:0 1.25rem;min-height:52px;"
    ).classes("text-white flex items-center gap-3 shadow-lg"):

        with ui.row().classes("items-center gap-2 mr-4"):
            ui.element("div").style(
                "width:32px;height:32px;border-radius:9px;"
                "background:linear-gradient(135deg,#3b82f6,#8b5cf6);"
                "display:flex;align-items:center;justify-content:center;"
                "box-shadow:0 0 16px rgba(99,102,241,.4);flex-shrink:0;"
            )
            ui.label("AI Agent Platform").style(
                "font-size:1rem;font-weight:700;"
                "background:linear-gradient(135deg,#60a5fa,#a78bfa,#22d3ee);"
                "-webkit-background-clip:text;-webkit-text-fill-color:transparent;"
                "background-clip:text;letter-spacing:-0.02em;"
            )

        with ui.row().classes("items-center gap-1 flex-1 flex-wrap"):
            for page_id, label, icon, visible in pages:
                if not visible:
                    continue
                is_active = page_id == current
                target = (
<<<<<<< HEAD
=======
                    "/workflow-studio-editor" if page_id == "workflows" else
>>>>>>> origin/main
                    "/admin" if page_id == "admin" else f"/{page_id}"
                )
                btn = ui.button(label, icon=icon,
                                on_click=lambda t=target: ui.navigate.to(t),
                                ).props("flat dense no-caps").style(
                    "font-size:.72rem;font-weight:500;padding:5px 10px;border-radius:7px;"
                    "letter-spacing:.01em;transition:all .2s;"
                )
                if is_active:
                    btn.classes("nav-active")
                else:
                    btn.style("color:#94a3b8;")

        username   = app.storage.user.get("username", "?")
        role_label = role.replace("_", " ").title()
        _rc = {"super_admin":"#ef4444","admin":"#f59e0b","developer":"#3b82f6",
               "analyst":"#8b5cf6","operator":"#10b981","viewer":"#94a3b8"}.get(role,"#94a3b8")
        with ui.element("div").style(
            f"display:flex;align-items:center;gap:8px;padding:5px 12px;"
            f"background:#111827;border:1px solid #1e293b;border-radius:20px;"
            f"cursor:pointer;margin-left:8px;transition:border-color .2s;"
        ).on("click", lambda: ui.navigate.to("/admin")):
            ui.element("div").style(
                f"width:24px;height:24px;border-radius:50%;flex-shrink:0;"
                f"background:linear-gradient(135deg,{_rc},{_rc}88);"
                f"display:flex;align-items:center;justify-content:center;"
                f"font-size:.72rem;font-weight:700;color:white;"
            ).text = username[0].upper()
            with ui.column().style("gap:0;line-height:1.1;"):
                ui.label(username).style("font-size:.75rem;font-weight:600;color:#e2e8f0;")
                ui.label(role_label).style(f"font-size:.62rem;color:{_rc};font-weight:500;")

        async def logout():
            sid = app.storage.user.get("session_id")
            if sid:
                await session_manager.terminate_session(sid)
            app.storage.user.clear()
            ui.navigate.to("/login")

        ui.button(icon="logout", on_click=logout).props("flat dense round").style(
            "color:#475569;margin-left:4px;"
        ).tooltip("Logout")


# ── Dashboard data helpers ────────────────────────────────────────────

async def _get_today_stats() -> dict:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    async with get_connection() as db:
        cur = await db.execute(
            "SELECT COUNT(*) FROM chat_history WHERE created_at >= ?", (today,)
        )
        msgs_today = (await cur.fetchone())[0]

        cur = await db.execute(
            "SELECT COUNT(DISTINCT thread_id) FROM chat_history WHERE created_at >= ?", (today,)
        )
        threads_today = (await cur.fetchone())[0]

        cur = await db.execute(
            "SELECT COUNT(*) FROM audit_log WHERE timestamp >= ? AND action_type LIKE '%agent%'",
            (today,)
        )
        agent_runs = (await cur.fetchone())[0]

        cur = await db.execute(
            "SELECT COUNT(*) FROM audit_log WHERE timestamp >= ?", (today,)
        )
        audit_today = (await cur.fetchone())[0]

        cur = await db.execute("SELECT COUNT(*) FROM users WHERE is_active=1")
        total_users = (await cur.fetchone())[0]

        cur = await db.execute(
            "SELECT COUNT(*) FROM workflow_runs WHERE started_at >= ?", (today,)
        )
        workflow_runs = (await cur.fetchone())[0]

        cur = await db.execute(
            "SELECT COUNT(*) FROM mcp_servers WHERE is_active=1"
        )
        mcp_count = (await cur.fetchone())[0]

        cur = await db.execute(
            """SELECT ch.thread_id,
                      (SELECT content FROM chat_history
                       WHERE thread_id=ch.thread_id AND role='user'
                       ORDER BY created_at LIMIT 1) AS title,
                      MAX(ch.created_at) AS last_msg
               FROM chat_history ch
               GROUP BY ch.thread_id
               ORDER BY last_msg DESC LIMIT 5"""
        )
        recent_chats = [dict(r) for r in await cur.fetchall()]

        cur = await db.execute(
            """SELECT action_type, result, timestamp, username
               FROM audit_log ORDER BY timestamp DESC LIMIT 12"""
        )
        recent_logs = [dict(r) for r in await cur.fetchall()]

        cur = await db.execute(
            "SELECT name, transport, is_active FROM mcp_servers ORDER BY name LIMIT 8"
        )
        mcp_servers = [dict(r) for r in await cur.fetchall()]

    return {
        "msgs_today": msgs_today,
        "threads_today": threads_today,
        "agent_runs": agent_runs,
        "audit_today": audit_today,
        "total_users": total_users,
        "workflow_runs": workflow_runs,
        "mcp_count": mcp_count,
        "recent_chats": recent_chats,
        "recent_logs": recent_logs,
        "mcp_servers": mcp_servers,
    }


def _gauge_svg(pct: float, color: str, size: int = 64) -> str:
    r = 26
    circ = 2 * 3.14159 * r
    fill = circ * min(pct / 100, 1)
    empty = circ - fill
    return f"""
    <svg width="{size}" height="{size}" viewBox="0 0 60 60">
      <circle cx="30" cy="30" r="{r}" fill="none" stroke="#1e293b" stroke-width="5"/>
      <circle cx="30" cy="30" r="{r}" fill="none" stroke="{color}" stroke-width="5"
              stroke-dasharray="{fill:.1f} {empty:.1f}" stroke-linecap="round"
              transform="rotate(-90 30 30)"
              style="transition:stroke-dasharray 1s cubic-bezier(.23,1,.32,1)"/>
      <text x="30" y="35" text-anchor="middle" fill="{color}"
            font-size="12" font-weight="700" font-family="monospace">{pct:.0f}%</text>
    </svg>"""


@ui.page("/dashboard")
@ui.page("/")
async def dashboard_page():
    if not require_auth():
        return

    nav_bar("dashboard")

    # Responsive masonry grid — cards auto-fill available columns, no gaps
    ui.add_head_html("""<style>
    .dash-grid{
      display:grid;
      grid-template-columns:repeat(auto-fill,minmax(300px,1fr));
      grid-auto-flow:row dense;
      gap:16px;
      padding:0 24px;
      align-items:start;
    }
    .dash-grid .card-dark{animation:fadeInUp .5s cubic-bezier(.23,1,.32,1) both;}
    .dash-grid .card-activity{grid-row:span 2;}
    @media(max-width:660px){
      .dash-grid{grid-template-columns:1fr!important;}
      .dash-grid [style*="grid-column:span"]{grid-column:span 1!important;}
      .dash-grid .card-activity{grid-row:span 1!important;}
    }

    /* ── Crash simulation hero animation ─────────────────────────────── */

    /* Movement: rapid deceleration then settle */
    @keyframes cr-move-l{
      0%   {transform:translateX(-900px)}
      30%  {transform:translateX(0px)}
      37%  {transform:translateX(-16px)}
      44%  {transform:translateX(-11px)}
      100% {transform:translateX(-11px)}
    }
    @keyframes cr-move-r{
      0%   {transform:translateX(900px)}
      30%  {transform:translateX(0px)}
      37%  {transform:translateX(16px)}
      44%  {transform:translateX(11px)}
      100% {transform:translateX(11px)}
    }
    /* Crumple: compress from front, anchored at contact point */
    @keyframes cr-crumple-l{
      0%,29%  {transform:scaleX(1) translateY(0)}
      33%     {transform:scaleX(.58) translateY(-4px)}
      39%     {transform:scaleX(.64) translateY(-2px)}
      100%    {transform:scaleX(.62) translateY(-1px)}
    }
    @keyframes cr-crumple-r{
      0%,29%  {transform:scaleX(1) translateY(0)}
      33%     {transform:scaleX(.58) translateY(-4px)}
      39%     {transform:scaleX(.64) translateY(-2px)}
      100%    {transform:scaleX(.62) translateY(-1px)}
    }
    @keyframes cr-flash{
      0%,29%  {opacity:0;transform:scale(.05)}
      33%     {opacity:1;transform:scale(2.2)}
      42%     {opacity:.35;transform:scale(1.4)}
      52%,100%{opacity:0;transform:scale(.3)}
    }
    @keyframes cr-wave{
      0%,31%  {opacity:0;transform:scale(0)}
      34%     {opacity:.8;transform:scale(.06)}
      100%    {opacity:0;transform:scale(5.5)}
    }
    @keyframes cr-debris{
      0%,31%  {opacity:0;transform:translate(0,0) rotate(0deg) scale(1)}
      34%     {opacity:1;transform:translate(0,0) rotate(0deg) scale(1)}
      100%    {opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--rot)) scale(.3)}
    }
    @keyframes cr-data{
      0%,38%  {opacity:0;transform:translateY(10px)}
      44%     {opacity:1;transform:translateY(0)}
      82%     {opacity:.7;transform:translateY(-8px)}
      100%    {opacity:0;transform:translateY(-20px)}
    }
    @keyframes cr-stress{
      0%,31%  {opacity:0;transform:scale(.05)}
      36%     {opacity:.3;transform:scale(1)}
      68%     {opacity:.18;transform:scale(1.08)}
      100%    {opacity:0;transform:scale(1.15)}
    }
    @keyframes cr-mesh{
      0%,28%  {opacity:.05}
      32%     {opacity:.2}
      48%     {opacity:.09}
      100%    {opacity:.05}
    }
    @keyframes cr-sparks{
      0%,30%  {opacity:0}
      33%     {opacity:1}
      48%,100%{opacity:0}
    }

    .cr-scene{
      position:absolute;inset:0;pointer-events:none;overflow:hidden;
      display:flex;align-items:center;justify-content:center;z-index:0;
    }
    .cr-mesh{
      position:absolute;inset:0;
      background-image:
        linear-gradient(rgba(59,130,246,.1) 1px,transparent 1px),
        linear-gradient(90deg,rgba(59,130,246,.1) 1px,transparent 1px);
      background-size:28px 28px;
      animation:cr-mesh 8s ease-in-out infinite;
    }
    /* Left car container — moves right to center (front = right edge of SVG) */
    .cr-cont-l{
      position:absolute;left:calc(50% - 110px);top:50%;margin-top:-28px;
      animation:cr-move-l 8s cubic-bezier(.1,0,.05,1) infinite;
    }
    /* Right car container — moves left to center (front = left edge of SVG) */
    .cr-cont-r{
      position:absolute;left:calc(50%);top:50%;margin-top:-28px;
      animation:cr-move-r 8s cubic-bezier(.1,0,.05,1) infinite;
    }
    /* SVG crumple: transform-origin anchors front at the meeting point */
    .cr-svg-l{
      display:block;
      transform-origin:right center;
      animation:cr-crumple-l 8s ease-in-out infinite;
      filter:drop-shadow(0 4px 14px rgba(0,0,0,.65));
    }
    .cr-svg-r{
      display:block;
      transform-origin:left center;
      animation:cr-crumple-r 8s ease-in-out infinite;
      filter:drop-shadow(0 4px 14px rgba(0,0,0,.65));
    }
    .cr-flash{
      position:absolute;width:100px;height:100px;border-radius:50%;
      background:radial-gradient(circle,#fff 0%,#fde68a 20%,#f59e0b 50%,#ef4444 78%,transparent 100%);
      animation:cr-flash 8s ease-out infinite;
    }
    .cr-wave{position:absolute;width:80px;height:80px;border-radius:50%;
             border:2px solid rgba(251,191,36,.75);animation:cr-wave 8s linear infinite;}
    .cr-wave2{position:absolute;width:80px;height:80px;border-radius:50%;
              border:1.5px solid rgba(239,68,68,.55);animation:cr-wave 8s .22s linear infinite;}
    .cr-wave3{position:absolute;width:80px;height:80px;border-radius:50%;
              border:1px solid rgba(147,197,253,.4);animation:cr-wave 8s .44s linear infinite;}
    .cr-stress{
      position:absolute;width:220px;height:110px;border-radius:50%;
      background:radial-gradient(ellipse,
        rgba(239,68,68,.38) 0%,rgba(251,191,36,.26) 32%,
        rgba(16,185,129,.15) 62%,rgba(59,130,246,.07) 84%,transparent 100%);
      animation:cr-stress 8s ease-out infinite;
    }
    .cr-sparks{position:absolute;font-size:1.6rem;animation:cr-sparks 8s ease-out infinite;}
    .cr-db{position:absolute;font-size:1rem;animation:cr-debris 8s ease-out infinite;}
    .cr-val{
      position:absolute;font-size:.58rem;font-family:monospace;font-weight:700;
      padding:2px 7px;border-radius:4px;letter-spacing:.02em;
      background:rgba(10,15,26,.85);border:1px solid rgba(59,130,246,.35);
      color:#93c5fd;white-space:nowrap;animation:cr-data 8s ease-out infinite;
    }
    </style>""")

    username = app.storage.user.get("username", "?")
    role     = app.storage.user.get("role", "viewer")
    user_id  = app.storage.user.get("user_id", 0)

    # Gather data in parallel
    session_count, ollama_ok, log_count, stats, models = await asyncio.gather(
        session_manager.count_active_sessions(),
        ollama_client.is_available(),
        audit_logger.count_logs(),
        _get_today_stats(),
        ollama_client.list_models(),
    )

    try:
        import psutil
        cpu_pct  = psutil.cpu_percent(interval=0.1)
        mem      = psutil.virtual_memory()
        mem_pct  = mem.percent
        disk     = psutil.disk_usage("/")
        disk_pct = disk.percent
        has_sys  = True
    except Exception:
        cpu_pct = mem_pct = disk_pct = 0
        has_sys = False

    # GPU data from monitoring collector (non-blocking, already collected)
    try:
        from monitoring.collector import metrics_collector
        hw_snap = metrics_collector.get_current()
        gpus = hw_snap.get("gpu", [])
    except Exception:
        gpus = []

    # Current hour greeting
    hour = datetime.now().hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
    _now = datetime.now()
    time_str = _now.strftime("%A, %B ") + str(_now.day) + _now.strftime(" · %H:%M")

    with ui.column().classes("w-full gap-5 p-0"):

        # ═══════════════════════════════════════════════════════════════
        # HERO BANNER
        # ═══════════════════════════════════════════════════════════════
        with ui.element("div").classes("w-full hero-bg px-8 py-7").style(
            "border-bottom:1px solid #1e293b;"
        ):
            ui.element("div").classes("scanline")

            # ── Crash simulation background animation ────────────────────
            ui.html("""
<div class="cr-scene">
  <div class="cr-mesh"></div>
  <div class="cr-stress"></div>

  <!-- BLUE CAR: faces right, front bumper at SVG right edge (x≈94).
       Container anchors so front meets center. Crumple: transform-origin right. -->
  <div class="cr-cont-l">
    <svg class="cr-svg-l" width="110" height="56" viewBox="0 0 110 56" xmlns="http://www.w3.org/2000/svg">
      <ellipse cx="55" cy="53" rx="48" ry="4" fill="rgba(0,0,0,.45)"/>
      <!-- body lower -->
      <rect x="6" y="28" width="92" height="18" rx="5" fill="#1e3a8a"/>
      <!-- cabin roof -->
      <path d="M26,28 L35,11 L76,11 L85,28Z" fill="#1d4ed8"/>
      <!-- roof highlight -->
      <path d="M37,11 L74,11 L74,14 L37,14Z" fill="#2563eb" opacity=".5"/>
      <!-- side glass -->
      <rect x="37" y="12" width="36" height="15" rx="1" fill="#bfdbfe" opacity=".55"/>
      <!-- front windshield -->
      <path d="M73,27 L83,13 L85,13 L85,27Z" fill="#93c5fd" opacity=".6"/>
      <!-- rear windshield -->
      <path d="M27,27 L35,13 L37,13 L30,27Z" fill="#93c5fd" opacity=".6"/>
      <!-- hood slope -->
      <path d="M85,28 L100,28 L98,36 L84,36Z" fill="#172554"/>
      <!-- front bumper face -->
      <rect x="98" y="30" width="8" height="13" rx="2" fill="#0f172a"/>
      <!-- headlight upper -->
      <rect x="99" y="30" width="6" height="5" rx="1" fill="#fef9c3"/>
      <!-- DRL strip -->
      <rect x="99" y="28.5" width="6" height="1.8" rx=".5" fill="rgba(255,255,200,.9)"/>
      <!-- lower fog light -->
      <rect x="96" y="40" width="6" height="2.5" rx="1" fill="#fed7aa" opacity=".6"/>
      <!-- grille lines -->
      <line x1="99" y1="37" x2="103" y2="37" stroke="#1e3a8a" stroke-width="1.2"/>
      <line x1="99" y1="39.5" x2="103" y2="39.5" stroke="#1e3a8a" stroke-width="1.2"/>
      <!-- rear end -->
      <rect x="6" y="31" width="6" height="12" rx="2" fill="#0f172a"/>
      <!-- tail lights -->
      <rect x="6" y="32" width="5" height="5" rx="1" fill="#fca5a5"/>
      <rect x="6" y="38.5" width="4" height="3" rx="1" fill="#fca5a5" opacity=".5"/>
      <!-- front wheel -->
      <circle cx="82" cy="45" r="9" fill="#111827"/>
      <circle cx="82" cy="45" r="6" fill="#1f2937"/>
      <circle cx="82" cy="45" r="2.8" fill="#374151"/>
      <line x1="82" y1="38" x2="82" y2="52" stroke="#4b5563" stroke-width="1.3"/>
      <line x1="75" y1="45" x2="89" y2="45" stroke="#4b5563" stroke-width="1.3"/>
      <!-- rear wheel -->
      <circle cx="24" cy="45" r="9" fill="#111827"/>
      <circle cx="24" cy="45" r="6" fill="#1f2937"/>
      <circle cx="24" cy="45" r="2.8" fill="#374151"/>
      <line x1="24" y1="38" x2="24" y2="52" stroke="#4b5563" stroke-width="1.3"/>
      <line x1="17" y1="45" x2="31" y2="45" stroke="#4b5563" stroke-width="1.3"/>
      <!-- door crease -->
      <path d="M32,36 Q55,33 78,36" stroke="#1e40af" stroke-width="1.5" fill="none" opacity=".55"/>
      <!-- door handle -->
      <rect x="48" y="35" width="8" height="2" rx="1" fill="#3b82f6" opacity=".6"/>
    </svg>
  </div>

  <!-- RED CAR: faces left, front bumper at SVG left edge (x≈4).
       Container anchors so front meets center. Crumple: transform-origin left. -->
  <div class="cr-cont-r">
    <svg class="cr-svg-r" width="110" height="56" viewBox="0 0 110 56" xmlns="http://www.w3.org/2000/svg">
      <ellipse cx="55" cy="53" rx="48" ry="4" fill="rgba(0,0,0,.45)"/>
      <!-- body lower -->
      <rect x="12" y="28" width="92" height="18" rx="5" fill="#7f1d1d"/>
      <!-- cabin roof -->
      <path d="M25,28 L34,11 L75,11 L84,28Z" fill="#991b1b"/>
      <!-- roof highlight -->
      <path d="M36,11 L73,11 L73,14 L36,14Z" fill="#b91c1c" opacity=".5"/>
      <!-- side glass -->
      <rect x="37" y="12" width="36" height="15" rx="1" fill="#fecaca" opacity=".45"/>
      <!-- front windshield (left side) -->
      <path d="M25,27 L25,13 L27,13 L37,27Z" fill="#fca5a5" opacity=".55"/>
      <!-- rear windshield (right side) -->
      <path d="M73,27 L73,13 L75,13 L83,27Z" fill="#fca5a5" opacity=".55"/>
      <!-- hood slope (left side) -->
      <path d="M10,28 L25,28 L26,36 L12,36Z" fill="#450a0a"/>
      <!-- front bumper face (left side) -->
      <rect x="4" y="30" width="8" height="13" rx="2" fill="#1a0505"/>
      <!-- headlight upper (left) -->
      <rect x="5" y="30" width="6" height="5" rx="1" fill="#fef9c3"/>
      <!-- DRL strip (left) -->
      <rect x="5" y="28.5" width="6" height="1.8" rx=".5" fill="rgba(255,255,200,.9)"/>
      <!-- lower fog light (left) -->
      <rect x="8" y="40" width="6" height="2.5" rx="1" fill="#fed7aa" opacity=".6"/>
      <!-- grille lines (left) -->
      <line x1="7" y1="37" x2="11" y2="37" stroke="#7f1d1d" stroke-width="1.2"/>
      <line x1="7" y1="39.5" x2="11" y2="39.5" stroke="#7f1d1d" stroke-width="1.2"/>
      <!-- rear end (right side) -->
      <rect x="98" y="31" width="6" height="12" rx="2" fill="#1a0505"/>
      <!-- tail lights (right) -->
      <rect x="99" y="32" width="5" height="5" rx="1" fill="#fca5a5"/>
      <rect x="100" y="38.5" width="4" height="3" rx="1" fill="#fca5a5" opacity=".5"/>
      <!-- front wheel (left side) -->
      <circle cx="28" cy="45" r="9" fill="#111827"/>
      <circle cx="28" cy="45" r="6" fill="#1f2937"/>
      <circle cx="28" cy="45" r="2.8" fill="#374151"/>
      <line x1="28" y1="38" x2="28" y2="52" stroke="#4b5563" stroke-width="1.3"/>
      <line x1="21" y1="45" x2="35" y2="45" stroke="#4b5563" stroke-width="1.3"/>
      <!-- rear wheel (right side) -->
      <circle cx="86" cy="45" r="9" fill="#111827"/>
      <circle cx="86" cy="45" r="6" fill="#1f2937"/>
      <circle cx="86" cy="45" r="2.8" fill="#374151"/>
      <line x1="86" y1="38" x2="86" y2="52" stroke="#4b5563" stroke-width="1.3"/>
      <line x1="79" y1="45" x2="93" y2="45" stroke="#4b5563" stroke-width="1.3"/>
      <!-- door crease -->
      <path d="M32,36 Q55,33 78,36" stroke="#b91c1c" stroke-width="1.5" fill="none" opacity=".55"/>
      <!-- door handle -->
      <rect x="48" y="35" width="8" height="2" rx="1" fill="#ef4444" opacity=".6"/>
    </svg>
  </div>

  <!-- Impact effects (centered) -->
  <div class="cr-flash"></div>
  <div class="cr-wave"></div>
  <div class="cr-wave2"></div>
  <div class="cr-wave3"></div>
  <span class="cr-sparks">💥</span>

  <!-- Debris: engineering parts fly in all directions -->
  <span class="cr-db" style="--dx:-80px;--dy:-55px;--rot:-210deg">🔩</span>
  <span class="cr-db" style="--dx:75px;--dy:-60px;--rot:175deg">⚙️</span>
  <span class="cr-db" style="--dx:-55px;--dy:50px;--rot:295deg">🔧</span>
  <span class="cr-db" style="--dx:65px;--dy:45px;--rot:-135deg">⚡</span>
  <span class="cr-db" style="--dx:-30px;--dy:-70px;--rot:80deg;animation-delay:.08s">🪝</span>
  <span class="cr-db" style="--dx:45px;--dy:-65px;--rot:-60deg;animation-delay:.12s">💨</span>

  <!-- CAE data readouts appear after impact -->
  <span class="cr-val" style="left:10%;top:18%;animation-delay:.45s">ΔKE = 24.7 kJ</span>
  <span class="cr-val" style="left:63%;top:16%;animation-delay:.65s">σ_max = 847 MPa</span>
  <span class="cr-val" style="left:7%;top:66%;animation-delay:.55s">v_impact = 56.3 km/h</span>
  <span class="cr-val" style="left:60%;top:68%;animation-delay:.85s">F_peak = 182 kN</span>
  <span class="cr-val" style="left:36%;top:8%;animation-delay:1.0s">t = 0.042 s</span>
  <span class="cr-val" style="left:36%;top:82%;animation-delay:1.2s">E_abs = 18.3 kJ</span>
</div>
""")

            with ui.row().classes("w-full items-center justify-between flex-wrap gap-4").style(
                "position:relative;z-index:1;"
            ):
                with ui.column().classes("gap-1 anim-fade-left"):
                    ui.label(f"{greeting}, {username.title()} 👋").style(
                        "font-size:1.6rem;font-weight:800;color:#f1f5f9;"
                        "letter-spacing:-.03em;line-height:1.1;"
                    )
                    ui.label(time_str).style("font-size:.82rem;color:#475569;font-weight:500;")

                with ui.row().classes("items-center gap-3 anim-fade-right"):
                    # Live indicator
                    with ui.element("div").style(
                        "display:flex;align-items:center;gap:8px;padding:6px 14px;"
                        "background:#0f1624;border:1px solid #1e293b;border-radius:20px;"
                    ):
                        ui.element("span").classes("dot-online")
                        ui.label("Platform Online").style("font-size:.72rem;color:#34d399;font-weight:600;")

                    ui.button("New Chat", icon="add_comment",
                              on_click=lambda: ui.navigate.to("/chat")).style(
                        "background:linear-gradient(135deg,#2563eb,#4f46e5);"
                        "color:white;border-radius:9px;font-weight:600;font-size:.8rem;"
                        "padding:6px 16px;box-shadow:0 4px 16px rgba(79,70,229,.4);"
                    ).props("no-caps")

                    ui.button("Console", icon="admin_panel_settings",
                              on_click=lambda: ui.navigate.to("/admin")).style(
                        "background:#111827;border:1px solid #1e293b;"
                        "color:#94a3b8;border-radius:9px;font-weight:500;font-size:.8rem;"
                        "padding:6px 16px;"
                    ).props("no-caps flat")

        # ═══════════════════════════════════════════════════════════════
        # STAT CARDS
        # ═══════════════════════════════════════════════════════════════
        with ui.element("div").style(
            "display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));"
            "gap:12px;padding:0 24px;"
        ).classes("w-full stagger"):
            _stat_card("Active Sessions", str(session_count), "people",
                       "#1e3a5f", "#60a5fa", "#1d4ed8",
                       sub=f"+{stats['threads_today']} today")
            _stat_card("Messages Today", str(stats['msgs_today']), "chat",
                       "#1a1a4e", "#a78bfa", "#6d28d9",
                       sub=f"{stats['agent_runs']} agent runs")
            _stat_card("Workflow Runs", str(stats['workflow_runs']), "account_tree",
                       "#0f2e2e", "#22d3ee", "#0e7490",
                       sub="today")
            _stat_card("Total Users", str(stats['total_users']), "group",
                       "#1a2e1a", "#34d399", "#047857",
                       sub=f"{stats['mcp_count']} MCP servers")
            _stat_card("Audit Events", str(log_count), "fact_check",
                       "#2d1a1a", "#f87171", "#b91c1c",
                       sub=f"{stats['audit_today']} today")
            _stat_card("LLM Status",
                       "Online" if ollama_ok else "Offline",
                       "memory",
                       "#1a2e1a" if ollama_ok else "#2d1a1a",
                       "#34d399" if ollama_ok else "#f87171",
                       "#047857" if ollama_ok else "#b91c1c",
                       sub=f"{len(models)} models" if ollama_ok else "Start ollama serve")

        # ═══════════════════════════════════════════════════════════════
        # ACTIVE OPERATIONS — live tiles for background tasks
        # ═══════════════════════════════════════════════════════════════
        # Use a stable outer wrapper + inner container so the slot-stack
        # push/pop on each timer tick never touches the sibling stat-cards
        # or main grid rows.
        with ui.element("div").classes("w-full px-6"):
            ops_inner = ui.column().classes("w-full gap-0")
            with ops_inner:
                _render_active_ops(user_id)

        async def _refresh_ops() -> None:
            try:
                ops_inner.clear()
                with ops_inner:
                    _render_active_ops(user_id)
            except RuntimeError:
                pass

        ui.timer(3.0, _refresh_ops)

        # ═══════════════════════════════════════════════════════════════
        # MAIN GRID — responsive masonry: cards auto-fill available space
        # ═══════════════════════════════════════════════════════════════
        with ui.element("div").classes("w-full dash-grid"):

            # display:contents makes the grouping divs transparent to the grid
            # so every card-dark inside becomes a direct grid item
            with ui.element("div").style("display:contents;"):

                # System Health
                with ui.element("div").classes("card-dark card-lift grad-border-hover p-5"):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("monitor_heart", size="1.2rem").style("color:#60a5fa;")
                        ui.label("System Health").style(
                            "font-size:.9rem;font-weight:700;color:#e2e8f0;"
                        )
                        if not has_sys:
                            ui.label("(install psutil for live data)").style(
                                "font-size:.65rem;color:#475569;margin-left:auto;"
                            )
                        ui.button("Full Monitor", icon="open_in_new",
                                  on_click=lambda: ui.navigate.to("/monitoring")).style(
                            "color:#60a5fa;font-size:.62rem;margin-left:auto;"
                        ).props("flat dense no-caps")

                    with ui.row().classes("w-full justify-around items-center"):
                        for label, pct, col in [
                            ("CPU",  cpu_pct,  "#60a5fa"),
                            ("RAM",  mem_pct,  "#a78bfa"),
                            ("DISK", disk_pct, "#34d399"),
                        ]:
                            with ui.column().classes("items-center gap-1"):
                                ui.html(_gauge_svg(pct, col, 72))
                                ui.label(label).style(
                                    f"font-size:.62rem;font-weight:700;color:{col};"
                                    "letter-spacing:.1em;"
                                )

                    # GPU widget — shown only when GPUs are detected
                    if gpus:
                        ui.separator().style("margin:12px 0;background:#1e293b;")
                        with ui.row().classes("items-center gap-2 mb-2"):
                            ui.icon("memory", size="1rem").style("color:#8b5cf6;")
                            ui.label("GPU").style("font-size:.75rem;font-weight:700;color:#e2e8f0;")

                        for g in gpus[:2]:
                            vram_pct = g.get("vram_percent", 0)
                            util_pct = g.get("gpu_utilization_percent", 0)
                            temp     = g.get("temperature_celsius", 0)
                            vc = "#ef4444" if vram_pct >= 90 else "#f59e0b" if vram_pct >= 75 else "#8b5cf6"
                            with ui.column().classes("w-full gap-1 mb-2"):
                                ui.label(g.get("gpu_name", "GPU")[:24]).style(
                                    "font-size:.65rem;color:#94a3b8;"
                                )
                                with ui.row().classes("w-full items-center gap-2"):
                                    ui.label("VRAM").style("font-size:.6rem;color:#475569;width:36px;")
                                    with ui.element("div").style(
                                        "flex:1;height:5px;background:#1e293b;border-radius:3px;overflow:hidden;"
                                    ):
                                        ui.element("div").style(
                                            f"width:{vram_pct:.1f}%;height:100%;"
                                            f"background:{vc};border-radius:3px;"
                                            "transition:width .8s;"
                                        )
                                    ui.label(f"{vram_pct:.0f}%").style(
                                        f"font-size:.6rem;font-weight:700;color:{vc};width:30px;text-align:right;"
                                    )
                                with ui.row().classes("w-full items-center gap-2"):
                                    ui.label("UTIL").style("font-size:.6rem;color:#475569;width:36px;")
                                    with ui.element("div").style(
                                        "flex:1;height:5px;background:#1e293b;border-radius:3px;overflow:hidden;"
                                    ):
                                        ui.element("div").style(
                                            f"width:{util_pct:.1f}%;height:100%;"
                                            "background:#3b82f6;border-radius:3px;"
                                        )
                                    ui.label(f"{util_pct:.0f}%").style(
                                        "font-size:.6rem;font-weight:700;color:#60a5fa;width:30px;text-align:right;"
                                    )
                                ui.label(f"{temp:.0f}°C  ·  {g.get('power_draw_watts',0):.0f}W  ·  "
                                         f"{g.get('vram_used_mb',0):.0f}/{g.get('vram_total_mb',0):.0f} MB").style(
                                    "font-size:.6rem;color:#475569;"
                                )

                # Ollama Models
                with ui.element("div").classes("card-dark card-lift grad-border-hover p-5"):
                    with ui.row().classes("items-center gap-2 mb-3"):
                        ui.icon("model_training", size="1.2rem").style("color:#a78bfa;")
                        ui.label("AI Models").style("font-size:.9rem;font-weight:700;color:#e2e8f0;")
                        if ollama_ok:
                            ui.element("span").classes("dot-online").style("margin-left:auto;")
                        else:
                            ui.element("span").classes("dot-offline").style("margin-left:auto;")

                    if ollama_ok and models:
                        with ui.column().classes("gap-2 w-full"):
                            for i, m in enumerate(models[:6]):
                                with ui.row().classes("w-full items-center gap-2"):
                                    ui.element("div").style(
                                        "width:6px;height:6px;border-radius:50%;"
                                        "background:#10b981;flex-shrink:0;"
                                    )
                                    ui.label(m).style(
                                        "font-size:.75rem;font-family:monospace;color:#94a3b8;flex:1;"
                                    )
                                    ui.element("div").style(
                                        "padding:1px 6px;border-radius:4px;"
                                        "background:#0d2a1a;border:1px solid #047857;"
                                        "font-size:.6rem;font-weight:600;color:#34d399;"
                                    ).text = "ready"
                    elif not ollama_ok:
                        with ui.row().classes("items-center gap-2 py-2"):
                            ui.icon("warning_amber", size="1rem").style("color:#f59e0b;")
                            ui.label("Run: ollama serve").style("font-size:.75rem;color:#f59e0b;")

                # Quick Actions — spans 2 columns on wide screens
                with ui.element("div").classes("card-dark p-5").style("grid-column:span 2;"):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("bolt", size="1.2rem").style("color:#fbbf24;")
                        ui.label("Quick Actions").style("font-size:.9rem;font-weight:700;color:#e2e8f0;")

                    _qa_actions = [
<<<<<<< HEAD
                        ("chat",           "New Chat",        "add_comment",    "#2563eb","#1d4ed8"),
                        ("documents",      "Upload Document", "upload_file",    "#059669","#047857"),
                        ("workflows",      "Workflows",       "account_tree",   "#7c3aed","#6d28d9"),
                        ("/agents",        "Agents",          "smart_toy",      "#0e7490","#0891b2"),
                        ("/monitoring",    "Monitoring",      "monitor_heart",  "#1e3a5f","#2563eb"),
                        ("/rag",           "RAG Studio",      "hub",            "#be185d","#db2777"),
                        ("/tool-registry", "Tool Registry",   "build_circle",   "#7f1d1d","#991b1b"),
=======
                        ("chat",        "New Chat",        "add_comment",       "#2563eb","#1d4ed8"),
                        ("documents",   "Upload Document", "upload_file",       "#059669","#047857"),
                        ("/workflows",  "Workflows",       "account_tree",      "#7c3aed","#6d28d9"),
                        ("/agents",     "Agents",          "smart_toy",         "#0e7490","#0891b2"),
                        ("/monitoring", "Monitoring",      "monitor_heart",     "#1e3a5f","#2563eb"),
                        ("/rag",        "RAG Studio",      "hub",               "#be185d","#db2777"),
>>>>>>> origin/main
                    ]
                    with ui.element("div").style(
                        "display:grid;grid-template-columns:1fr 1fr;gap:8px;"
                    ):
                        for target, label, icon, c1, c2 in _qa_actions:
                            url = f"/{target}" if not target.startswith("/") else target
                            with ui.element("div").style(
                                f"display:flex;align-items:center;gap:8px;padding:9px 12px;"
                                f"border-radius:9px;border:1px solid #1e293b;cursor:pointer;"
                                f"transition:all .18s;background:#0d1117;"
                            ).on("click", lambda u=url: ui.navigate.to(u)):
                                ui.element("div").style(
                                    f"width:28px;height:28px;border-radius:7px;flex-shrink:0;"
                                    f"background:linear-gradient(135deg,{c1},{c2});"
                                    f"display:flex;align-items:center;justify-content:center;"
                                    f"font-size:.8rem;"
                                )
                                ui.label(label).style(
                                    "font-size:.72rem;font-weight:500;color:#94a3b8;"
                                )

            with ui.element("div").style("display:contents;"):

                # MCP Server Status
                with ui.element("div").classes("card-dark card-lift grad-border-hover p-5"):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("electrical_services", size="1.2rem").style("color:#22d3ee;")
                        ui.label("MCP Servers").style("font-size:.9rem;font-weight:700;color:#e2e8f0;")
                        ui.label(f"{stats['mcp_count']} configured").style(
                            "font-size:.65rem;color:#475569;margin-left:auto;"
                        )

                    if stats["mcp_servers"]:
                        from mcp.registry import mcp_registry
                        connected = set(mcp_registry._clients.keys())
                        for srv in stats["mcp_servers"]:
                            is_conn = any(srv["name"] in k for k in connected) or len(connected) > 0
                            dot_cls = "dot-online" if srv["is_active"] else "dot-offline"
                            with ui.element("div").classes("mcp-row"):
                                ui.element("span").classes(dot_cls)
                                ui.label(srv["name"]).style(
                                    "font-size:.78rem;font-weight:600;color:#e2e8f0;flex:1;"
                                )
                                ui.element("div").style(
                                    f"padding:1px 8px;border-radius:4px;font-size:.62rem;font-weight:700;"
                                    f"background:{'#0d2a1a' if srv['is_active'] else '#2d1a1a'};"
                                    f"color:{'#34d399' if srv['is_active'] else '#f87171'};"
                                    f"border:1px solid {'#047857' if srv['is_active'] else '#b91c1c'};"
                                ).text = srv["transport"].upper()
                    else:
                        with ui.row().classes("items-center gap-2 py-3"):
                            ui.icon("info_outline", size="1rem").style("color:#475569;")
                            ui.label("No MCP servers configured").style("font-size:.78rem;color:#475569;")
                        ui.button("Configure MCP", icon="add",
                                  on_click=lambda: ui.navigate.to("/mcp")).style(
                            "background:#0f1624;border:1px solid #1e293b;color:#60a5fa;"
                            "border-radius:7px;font-size:.75rem;margin-top:4px;"
                        ).props("flat dense no-caps")

                # Recent Chats
                with ui.element("div").classes("card-dark card-lift grad-border-hover p-5"):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("history", size="1.2rem").style("color:#fb923c;")
                        ui.label("Recent Chats").style("font-size:.9rem;font-weight:700;color:#e2e8f0;")
                        ui.button("Open All", icon="open_in_new",
                                  on_click=lambda: ui.navigate.to("/chat")).style(
                            "color:#475569;font-size:.65rem;margin-left:auto;"
                        ).props("flat dense no-caps")

                    if stats["recent_chats"]:
                        with ui.column().classes("w-full gap-2"):
                            for rc in stats["recent_chats"]:
                                title = (rc.get("title") or "Untitled chat")[:38]
                                ts    = (rc.get("last_msg") or "")[:16]
                                with ui.element("div").classes("chat-item").on(
                                    "click", lambda: ui.navigate.to("/chat")
                                ):
                                    with ui.row().classes("items-center gap-2"):
                                        ui.icon("chat_bubble_outline", size="0.85rem").style(
                                            "color:#3b82f6;flex-shrink:0;"
                                        )
                                        ui.label(title).style(
                                            "font-size:.75rem;color:#e2e8f0;flex:1;"
                                            "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"
                                        )
                                        ui.label(ts[5:16] if len(ts) > 5 else ts).style(
                                            "font-size:.62rem;color:#475569;flex-shrink:0;"
                                        )
                    else:
                        ui.label("No conversations yet.").style(
                            "font-size:.78rem;color:#475569;padding:8px 0;"
                        )
                        ui.button("Start chatting", icon="chat",
                                  on_click=lambda: ui.navigate.to("/chat")).style(
                            "background:linear-gradient(135deg,#2563eb,#4f46e5);"
                            "color:white;border-radius:7px;font-size:.75rem;margin-top:4px;"
                        ).props("no-caps")

            with ui.element("div").style("display:contents;"):

                with ui.element("div").classes("card-dark card-lift card-activity p-5").style(
                    "max-height:660px;overflow:hidden;display:flex;flex-direction:column;"
                ):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("rss_feed", size="1.2rem").style("color:#34d399;")
                        ui.label("Live Activity").style("font-size:.9rem;font-weight:700;color:#e2e8f0;")
                        with ui.element("div").style(
                            "margin-left:auto;display:flex;align-items:center;gap:6px;"
                            "padding:2px 8px;border-radius:4px;"
                            "background:#0d2a1a;border:1px solid #047857;"
                        ):
                            ui.element("span").classes("dot-online").style("width:5px;height:5px;")
                            ui.label("LIVE").style(
                                "font-size:.6rem;font-weight:700;color:#34d399;letter-spacing:.1em;"
                            )

                    activity_col = ui.column().classes("w-full gap-1").style(
                        "overflow-y:auto;flex:1;"
                    )
                    with activity_col:
                        _render_activity(stats["recent_logs"])

                # Auto-refresh timer
                async def _refresh_activity():
                    try:
                        async with get_connection() as db:
                            cur = await db.execute(
                                "SELECT action_type,result,timestamp,username "
                                "FROM audit_log ORDER BY timestamp DESC LIMIT 12"
                            )
                            logs = [dict(r) for r in await cur.fetchall()]
                        activity_col.clear()
                        with activity_col:
                            _render_activity(logs)
                    except Exception:
                        pass

                ui.timer(30, _refresh_activity)

                # Usage breakdown — spans 2 columns to fill the grid bottom row
                with ui.element("div").classes("card-dark p-5").style("grid-column:span 2;"):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("bar_chart", size="1.2rem").style("color:#f472b6;")
                        ui.label("Today's Usage").style("font-size:.9rem;font-weight:700;color:#e2e8f0;")

                    _usage = [
                        ("Messages",   stats["msgs_today"],    100,  "#60a5fa","prog-fill-blue"),
                        ("Agent Runs", stats["agent_runs"],    50,   "#a78bfa","prog-fill-purple"),
                        ("Audit Logs", stats["audit_today"],   200,  "#34d399","prog-fill-green"),
                        ("Workflows",  stats["workflow_runs"], 20,   "#fb923c","prog-fill-orange"),
                    ]
                    with ui.column().classes("w-full gap-3"):
                        for label, val, cap, col, cls in _usage:
                            pct = min(int(val / max(cap, 1) * 100), 100)
                            with ui.column().classes("w-full gap-1"):
                                with ui.row().classes("w-full items-center"):
                                    ui.label(label).style("font-size:.72rem;color:#94a3b8;flex:1;")
                                    ui.label(str(val)).style(
                                        f"font-size:.72rem;font-weight:700;color:{col};"
                                    )
                                with ui.element("div").classes("prog-track w-full"):
                                    ui.element("div").classes(f"prog-fill {cls}").style(
                                        f"width:{pct}%;"
                                    )


def _render_active_ops(user_id: int) -> None:
    """Render live tiles for all recent background tasks (active + last 10 min)."""
    from tasks.task_manager import task_manager
    from datetime import datetime, timedelta

    tasks = task_manager.list_recent(user_id=user_id, limit=20)
    # Show only active tasks and those that finished in the last 10 minutes
    cutoff = datetime.utcnow() - timedelta(minutes=10)
    visible = [t for t in tasks if t.is_active or t.updated_at >= cutoff]
    if not visible:
        return  # nothing to show — section is empty/hidden

    _STATUS_STYLE = {
        "running":   ("color:#60a5fa;", "sync",        "animation:spin 1.2s linear infinite;"),
        "completed": ("color:#34d399;", "check_circle", ""),
        "failed":    ("color:#f87171;", "error",        ""),
        "cancelled": ("color:#94a3b8;", "cancel",       ""),
    }

    with ui.element("div").style("margin-bottom:16px;"):
        with ui.row().classes("items-center gap-2 mb-3"):
            ui.icon("bolt", size="1.1rem").style("color:#f59e0b;")
            ui.label("Active Operations").style(
                "font-size:.85rem;font-weight:700;color:#e2e8f0;"
            )
            active_count = sum(1 for t in visible if t.is_active)
            if active_count:
                ui.badge(str(active_count), color="blue").props("rounded")

        with ui.row().classes("w-full gap-3 flex-wrap"):
            for task in visible:
                st_color, st_icon, st_anim = _STATUS_STYLE.get(
                    task.status, ("color:#94a3b8;", "help", "")
                )
                prog_pct = int(task.progress * 100)
                meta     = task.meta

                with ui.element("div").style(
                    "background:#0f1624;border:1px solid #1e293b;border-radius:12px;"
                    "padding:14px 16px;min-width:260px;max-width:320px;flex:1;"
                ):
                    # Header row
                    with ui.row().classes("items-center gap-2 mb-2"):
                        ui.icon(task.icon, size="1.1rem").style("color:#60a5fa;")
                        ui.label(task.name).style(
                            "font-size:.8rem;font-weight:600;color:#e2e8f0;"
                            "flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
                        )
                        ui.icon(st_icon, size="1rem").style(f"{st_color}{st_anim}")

                    # Collection / folder meta
                    if meta.get("collection"):
                        ui.label(f"Collection: {meta['collection']}").style(
                            "font-size:.68rem;color:#60a5fa;margin-bottom:4px;"
                        )
                    if meta.get("folder"):
                        folder_disp = meta["folder"][-40:] if len(meta.get("folder","")) > 40 else meta.get("folder","")
                        ui.label(folder_disp).style(
                            "font-size:.65rem;color:#475569;"
                            "overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
                            "max-width:280px;display:block;margin-bottom:4px;"
                        )

                    # Progress bar
                    with ui.element("div").style(
                        "background:#1e293b;border-radius:4px;height:6px;margin:6px 0;"
                    ):
                        bar_color = {
                            "running":   "#3b82f6",
                            "completed": "#10b981",
                            "failed":    "#ef4444",
                        }.get(task.status, "#64748b")
                        ui.element("div").style(
                            f"background:{bar_color};border-radius:4px;height:6px;"
                            f"width:{prog_pct}%;transition:width .4s ease;"
                        )

                    # Stats row
                    with ui.row().classes("items-center justify-between"):
                        if task.total:
                            ui.label(f"{task.current} / {task.total}").style(
                                "font-size:.68rem;color:#94a3b8;"
                            )
                        else:
                            ui.label(f"{prog_pct}%").style("font-size:.68rem;color:#94a3b8;")

                        ui.label(f"⏱ {task.elapsed_label}").style(
                            "font-size:.68rem;color:#475569;"
                        )

                    # Status message
                    if task.message and task.is_active:
                        ui.label(task.message[:55] + ("…" if len(task.message) > 55 else "")).style(
                            "font-size:.65rem;color:#475569;margin-top:4px;"
                            "overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
                        )
                    elif task.status == "completed" and task.result:
                        r = task.result
                        summary = (
                            f"✓ {r.get('files', r.get('chunks', ''))} "
                            f"{'files' if 'files' in r else 'items'} · "
                            f"{r.get('chunks', '')} chunks"
                        ).strip(" ·")
                        ui.label(summary).style("font-size:.68rem;color:#34d399;margin-top:4px;")
                    elif task.status == "failed":
                        ui.label(f"✗ {(task.error or 'Error')[:55]}").style(
                            "font-size:.68rem;color:#f87171;margin-top:4px;"
                        )


def _render_activity(logs: list[dict]):
    if not logs:
        ui.label("No activity yet.").style("font-size:.72rem;color:#475569;font-style:italic;")
        return

    _result_colors = {
        "success": ("#34d399", "#0d2a1a", "#047857"),
        "ok":      ("#34d399", "#0d2a1a", "#047857"),
        "denied":  ("#fb923c", "#2d1f0a", "#b45309"),
        "error":   ("#f87171", "#2d1a1a", "#b91c1c"),
        "failure": ("#f87171", "#2d1a1a", "#b91c1c"),
    }
    _action_icons = {
        "auth":      "lock",
        "login":     "login",
        "logout":    "logout",
        "agent":     "smart_toy",
        "tool":      "build",
        "workflow":  "account_tree",
        "mcp":       "electrical_services",
        "user":      "person",
        "approval":  "approval",
        "session":   "devices",
        "ansa":      "precision_manufacturing",
    }

    for log in logs:
        action  = log.get("action_type", "event")
        result  = log.get("result", "success").lower()
        user    = log.get("username", "?") or "system"
        ts      = (log.get("timestamp") or "")
        ts_disp = ts[11:16] if len(ts) > 16 else ts[:16]

        rc, bg, border = _result_colors.get(result, ("#94a3b8", "#1a2035", "#243044"))

        icon_name = "event"
        for k, v in _action_icons.items():
            if k in action.lower():
                icon_name = v
                break

        with ui.element("div").style(
            f"display:flex;align-items:flex-start;gap:8px;padding:7px 10px;"
            f"border-radius:8px;border:1px solid {border};"
            f"background:{bg};margin-bottom:4px;"
        ):
            ui.icon(icon_name, size="0.85rem").style(f"color:{rc};flex-shrink:0;margin-top:2px;")
            with ui.column().style("gap:0;flex:1;min-width:0;"):
                ui.label(action.replace("_", " ").replace(".", " › ")).style(
                    "font-size:.72rem;color:#e2e8f0;font-weight:500;"
                    "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"
                )
                with ui.row().style("gap:6px;align-items:center;"):
                    ui.label(user).style("font-size:.65rem;color:#475569;")
                    ui.label("·").style("font-size:.65rem;color:#243044;")
                    ui.label(ts_disp).style("font-size:.65rem;color:#475569;font-family:monospace;")
            ui.element("div").style(
                f"padding:1px 6px;border-radius:4px;flex-shrink:0;"
                f"font-size:.6rem;font-weight:700;color:{rc};"
                f"background:{bg};border:1px solid {border};"
            ).text = result.upper()


def _stat_card(title: str, value: str, icon: str,
               bg_color: str, val_color: str, glow_color: str,
               sub: str = ""):
    # Works inside both flex-wrap rows and CSS grid containers
    with ui.element("div").style(
        f"padding:18px 20px;border-radius:14px;"
        f"background:linear-gradient(135deg,{bg_color}cc,{bg_color}88);"
        f"border:1px solid rgba(255,255,255,.06);"
        f"box-shadow:0 4px 24px rgba(0,0,0,.3);"
        f"transition:transform .2s,box-shadow .2s;cursor:default;"
    ).classes("card-lift"):
        with ui.row().classes("items-start gap-3"):
            ui.element("div").style(
                f"width:42px;height:42px;border-radius:11px;flex-shrink:0;"
                f"background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.1);"
                f"display:flex;align-items:center;justify-content:center;"
                f"box-shadow:0 0 14px {glow_color}44;font-size:1.3rem;color:{val_color};"
            )
            with ui.column().style("gap:2px;"):
                ui.label(value).style(
                    f"font-size:1.55rem;font-weight:800;color:{val_color};"
                    f"line-height:1;letter-spacing:-.02em;"
                ).classes("stat-val")
                ui.label(title).style(
                    "font-size:.72rem;font-weight:600;color:rgba(255,255,255,.45);"
                )
                if sub:
                    ui.label(sub).style(
                        "font-size:.62rem;color:rgba(255,255,255,.3);margin-top:1px;"
                    )
