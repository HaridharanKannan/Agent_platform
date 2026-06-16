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
<<<<<<< HEAD
from agents.cae_orchestrator import get_cae_state
=======
>>>>>>> origin/main
from memory.long_term import long_term_memory
from memory.working_memory import working_memory
from audit.audit_logger import audit_logger
from models.ollama_client import ollama_client
from database.init_db import get_connection


<<<<<<< HEAD
# ── Model context-window sizes (tokens) ──────────────────────────────────────
_MODEL_CTX: dict[str, int] = {
    # Qwen3 family
    "qwen3:0.6b": 32_768, "qwen3:1.7b": 32_768, "qwen3:4b": 32_768,
    "qwen3:8b":   32_768, "qwen3:14b": 32_768, "qwen3:30b": 32_768, "qwen3:32b": 32_768,
    # Qwen2.5 family
    "qwen2.5:7b": 131_072, "qwen2.5:14b": 131_072, "qwen2.5:32b": 131_072,
    # Llama 3.x family
    "llama3.1:8b": 131_072, "llama3.1:70b": 131_072,
    "llama3.2:1b": 131_072, "llama3.2:3b": 131_072, "llama3.3:70b": 131_072,
    # DeepSeek-R1 family
    "deepseek-r1:7b": 131_072, "deepseek-r1:8b": 131_072,
    "deepseek-r1:14b": 131_072, "deepseek-r1:32b": 131_072,
    # Mistral
    "mistral:7b": 32_768, "mistral-nemo": 128_000,
    # Phi
    "phi4:14b": 16_384, "phi3.5:3.8b": 128_000, "phi3:14b": 128_000,
    # Gemma
    "gemma2:9b": 8_192, "gemma2:27b": 8_192, "gemma3:4b": 131_072, "gemma3:12b": 131_072,
    # Code
    "codellama:13b": 16_384,
    # Base names (no version tag)
    "qwen3": 32_768, "llama3.1": 131_072, "llama3.2": 131_072,
    "deepseek-r1": 131_072, "mistral": 32_768, "gemma2": 8_192,
}
_DEFAULT_CTX_WIN = 32_768


def _parse_doc_text(path, suffix: str) -> str:
    """Extract plain text from a temp file. Called in a thread; never stores anything."""
    import pathlib
    p = pathlib.Path(path)
    s = suffix.lower()
    try:
        if s == ".pdf":
            try:
                import pypdf
                reader = pypdf.PdfReader(str(p))
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except ImportError:
                pass
            try:
                import pdfminer.high_level as _pm
                return _pm.extract_text(str(p))
            except ImportError:
                return p.read_text(errors="replace")
        if s == ".docx":
            import docx
            doc = docx.Document(str(p))
            return "\n".join(para.text for para in doc.paragraphs)
        if s == ".pptx":
            from pptx import Presentation
            prs = Presentation(str(p))
            lines = []
            for slide in prs.slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        lines.append(shape.text)
            return "\n".join(lines)
        if s in (".xlsx", ".xls"):
            import openpyxl
            wb = openpyxl.load_workbook(str(p), data_only=True)
            lines = []
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    lines.append("\t".join("" if v is None else str(v) for v in row))
            return "\n".join(lines)
        if s in (".json", ".ndjson"):
            import json as _j
            raw = p.read_text(encoding="utf-8", errors="replace")
            try:
                obj = _j.loads(raw)
                return _j.dumps(obj, indent=2, ensure_ascii=False)
            except Exception:
                return raw
        if s in (".html", ".htm"):
            raw = p.read_text(encoding="utf-8", errors="replace")
            try:
                from html.parser import HTMLParser
                class _Strip(HTMLParser):
                    def __init__(self):
                        super().__init__(); self._parts = []
                    def handle_data(self, d): self._parts.append(d)
                h = _Strip(); h.feed(raw)
                return " ".join(h._parts)
            except Exception:
                return raw
        # Plain text, code files, CSV, YAML, XML, Markdown, etc.
        return p.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        raise RuntimeError(f"Failed to parse {suffix}: {exc}") from exc


def _model_ctx_window(model: str) -> int:
    """Return the context-window token limit for an Ollama model name."""
    if not model:
        return _DEFAULT_CTX_WIN
    ml = model.lower().strip()
    if ml in _MODEL_CTX:
        return _MODEL_CTX[ml]
    base = ml.split(":")[0]
    for k, v in _MODEL_CTX.items():
        if k.split(":")[0] == base:
            return v
    return _DEFAULT_CTX_WIN


=======
>>>>>>> origin/main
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


<<<<<<< HEAD
_STATUS_STYLE = {
    "pending":    ("#374151", "#9ca3af", "pending",    "schedule"),
    "running":    ("#1e3a5f", "#3b82f6", "running…",   "play_circle"),
    "evaluating": ("#2d2200", "#fbbf24", "evaluating", "fact_check"),
    "done":       ("#0a2e1e", "#10b981", "done",       "check_circle"),
    "failed":     ("#2d0a0a", "#ef4444", "failed",     "error"),
    "replanning": ("#2d1a00", "#f97316", "replanning", "refresh"),
}
_AGENT_STYLE = {
    "ansa":     ("engineering",    "#0ea5e9"),
    "animator": ("movie_creation", "#a855f7"),
}


def _cae_plan_col_update(plan_col, cs: dict) -> None:
    """Re-render the CAE plan column from live execution state. Called by polling timer."""
    try:
        plan_col.clear()
        plan = cs.get("plan", [])
        overall = cs.get("status", "planning")
        goal = cs.get("goal", "")

        with plan_col:
            # Goal banner
            if goal:
                with ui.element("div").style(
                    "background:#0a1929;border-radius:6px;padding:5px 10px;margin-bottom:6px;"
                ):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("flag", size="0.75rem").style("color:#fbbf24;")
                        ui.label(goal[:150]).style("font-size:.71rem;color:#e2e8f0;font-weight:500;")

            # Still planning — no sub-tasks yet
            if not plan:
                with ui.row().classes("items-center gap-2 py-1"):
                    ui.spinner("dots", size="xs").style("color:#fbbf24;")
                    ui.label("Building execution plan…").style("font-size:.73rem;color:#94a3b8;font-style:italic;")
                return

            # Sub-task cards
            for i, st in enumerate(plan):
                status  = st.get("status", "pending")
                agent   = st.get("agent", "ansa")
                task_t  = st.get("task", "")[:110]
                result  = (st.get("result") or "")
                retries = st.get("retries", 0)
                ev      = st.get("evaluation", {}) or {}

                bg, col, badge_txt, ico = _STATUS_STYLE.get(status, _STATUS_STYLE["pending"])
                a_ico, a_col = _AGENT_STYLE.get(agent, ("smart_toy", "#64748b"))

                with ui.element("div").style(
                    f"background:{bg};border:1px solid {col}30;"
                    f"border-left:3px solid {col};"
                    f"border-radius:0 6px 6px 0;padding:6px 10px;margin-bottom:3px;"
                ):
                    with ui.row().classes("items-center gap-2 mb-0.5"):
                        # Agent icon chip
                        with ui.element("div").style(
                            f"width:20px;height:20px;border-radius:4px;flex-shrink:0;"
                            f"background:{a_col}20;border:1px solid {a_col}40;"
                            f"display:flex;align-items:center;justify-content:center;"
                        ):
                            ui.icon(a_ico, size="0.65rem").style(f"color:{a_col};")
                        ui.label(f"{agent.upper()} #{st.get('id', i+1)}").style(
                            f"font-size:.6rem;font-weight:700;color:{col};letter-spacing:.07em;"
                        )
                        # Status badge (right-aligned)
                        with ui.element("div").style(
                            f"margin-left:auto;background:{col}20;border:1px solid {col}40;"
                            f"border-radius:4px;padding:1px 6px;"
                            f"font-size:.58rem;font-weight:600;color:{col};"
                            f"display:flex;align-items:center;gap:3px;"
                        ):
                            if status == "running":
                                ui.spinner("dots", size="xs").style(f"color:{col};")
                            else:
                                ui.icon(ico, size="0.58rem").style(f"color:{col};")
                            ui.label(badge_txt.upper())
                        # Retry badge
                        if retries > 0:
                            ui.element("div").style(
                                "background:#f9731620;border:1px solid #f9731640;"
                                "border-radius:4px;padding:1px 5px;"
                                "font-size:.56rem;color:#f97316;"
                            ).text = f"↺ {retries}"

                    ui.label(task_t + ("…" if len(st.get("task","")) > 110 else "")).style(
                        "font-size:.68rem;color:#94a3b8;padding:1px 0;line-height:1.4;"
                    )

                    # Result preview
                    if result and status in ("done", "evaluating", "failed"):
                        preview = result[:130]
                        with ui.element("div").style(
                            "background:#0d1117;border-radius:4px;padding:3px 8px;margin-top:3px;"
                        ):
                            ui.label(preview + ("…" if len(result) > 130 else "")).style(
                                "font-size:.64rem;color:#64748b;font-style:italic;"
                            )

                    # Evaluation feedback
                    if ev and status in ("done", "failed"):
                        reason = (ev.get("reason") or "")[:90]
                        conf   = ev.get("confidence", 0.0)
                        ok     = ev.get("success", False)
                        if reason:
                            e_col = "#10b981" if ok else "#ef4444"
                            ui.label(f"{'✓' if ok else '✗'} {conf:.0%} — {reason}").style(
                                f"font-size:.62rem;color:{e_col};margin-top:2px;display:block;"
                            )

            # Overall completion banner
            if overall == "done":
                with ui.element("div").style(
                    "background:#0a2e1e;border:1px solid #10b98130;border-radius:6px;"
                    "padding:4px 10px;margin-top:4px;display:flex;align-items:center;gap:6px;"
                ):
                    ui.icon("check_circle", size="0.75rem").style("color:#10b981;")
                    ui.label("All sub-tasks complete").style("font-size:.68rem;color:#10b981;font-weight:600;")
            elif overall == "failed":
                with ui.element("div").style(
                    "background:#2d0a0a;border:1px solid #ef444430;border-radius:6px;"
                    "padding:4px 10px;margin-top:4px;display:flex;align-items:center;gap:6px;"
                ):
                    ui.icon("error", size="0.75rem").style("color:#ef4444;")
                    ui.label("Execution failed").style("font-size:.68rem;color:#ef4444;font-weight:600;")
    except Exception:
        pass


=======
>>>>>>> origin/main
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
<<<<<<< HEAD
        "":                 "Auto (smart routing)",
        "researcher":       "Researcher",
        "coder":            "Coder",
        "document_agent":   "Document Agent",
        "ansa_agent":       "ANSA Engineer",
        "animator_agent":   "Animator Agent",
        "cae_orchestrator": "⚙ CAE Expert (multi-agent)",
=======
        "":               "Auto (smart routing)",
        "researcher":     "Researcher",
        "coder":          "Coder",
        "document_agent": "Document Agent",
        "ansa_agent":     "ANSA Engineer",
>>>>>>> origin/main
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

<<<<<<< HEAD
    # ── Ephemeral document context (in-memory only, never stored) ─────────
    # Shared across all chat panels for the lifetime of this page visit.
    _doc_ctx: dict = {"text": "", "name": "", "chars": 0}
    _DOC_MAX_CHARS = 40_000   # ~30K tokens — hard truncation ceiling
    _DOC_WARN_CHARS = 20_000  # soft warning threshold
    # Each panel adds a () -> None refresh fn here; called whenever doc changes
    _doc_chip_refreshers: list = []

=======
>>>>>>> origin/main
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
<<<<<<< HEAD
        "animator_agent":     ("movie_creation",    "Animator running…",     "running"),
        "cae_orchestrator":   ("account_tree",      "CAE Orchestrating…",   "running"),
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
        "animator_agent":     ("movie_creation",   "Animation complete"),
        "cae_orchestrator":   ("account_tree",     "CAE complete"),
=======
>>>>>>> origin/main
        "response_formatter": ("format_align_left","Response ready"),
        "memory_save":        ("save",             "Memory saved"),
    }

<<<<<<< HEAD
    # ── CSS: VS Code–style animations (rich animated set) ────────────────────
    ui.add_head_html("""
<style>
/* ═══ Legacy bounce dots (compat) ═══ */
@keyframes _td_bounce{0%,80%,100%{transform:scale(.55);opacity:.35}40%{transform:scale(1);opacity:1}}
.thinking-dot{animation:_td_bounce 1.4s infinite ease-in-out}
.td1{animation-delay:.18s}.td2{animation-delay:.36s}

/* ═══ Wave thinking dots ═══ */
@keyframes _wave{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-9px)}}
.tw0{animation:_wave 1.2s .00s infinite ease-in-out}
.tw1{animation:_wave 1.2s .11s infinite ease-in-out}
.tw2{animation:_wave 1.2s .22s infinite ease-in-out}
.tw3{animation:_wave 1.2s .33s infinite ease-in-out}
.tw4{animation:_wave 1.2s .44s infinite ease-in-out}

/* ═══ Message entry ═══ */
@keyframes _msg_in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
.vsc-msg{animation:_msg_in .2s ease-out}

/* ═══ Approval ring ═══ */
@keyframes _appr_ring{0%,100%{box-shadow:0 0 0 0 rgba(251,191,36,.35)}60%{box-shadow:0 0 0 9px rgba(251,191,36,0)}}
.appr-card{animation:_appr_ring 2.2s infinite}

/* ═══ Active node pulse ═══ */
@keyframes _node_pulse{0%,100%{box-shadow:0 0 0 0 rgba(59,130,246,.5)}50%{box-shadow:0 0 0 5px rgba(59,130,246,0)}}
.node-running{border-color:rgba(59,130,246,.7)!important;animation:_node_pulse 1.8s ease-in-out infinite}

/* ═══ Node card slide-in ═══ */
@keyframes _stage_in{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:translateX(0)}}
.stage-in{animation:_stage_in .16s ease-out}

/* ═══ Done check pop ═══ */
@keyframes _check_pop{0%{transform:scale(0);opacity:0}60%{transform:scale(1.35)}100%{transform:scale(1);opacity:1}}
.check-pop{animation:_check_pop .22s ease-out forwards}

/* ═══ Tool card slide ═══ */
@keyframes _tool_in{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:translateX(0)}}
.tool-in{animation:_tool_in .15s ease-out}

/* ═══ Step node base ═══ */
.step-node{display:flex;align-items:center;gap:6px;padding:3px 8px 3px 7px;border-radius:5px;border:1px solid transparent;font-size:.7rem;transition:background .25s,border-color .25s}
.step-node-run{background:#0a1628;border-color:#1e3a8a;color:#93c5fd}
.step-node-done{background:#050f08;border-color:rgba(34,197,94,.18);color:#4ade80}
.step-node-error{background:#100505;border-color:rgba(239,68,68,.18);color:#f87171}

/* ═══ Tool node (indented) ═══ */
.tool-node{display:flex;align-items:center;gap:6px;padding:3px 8px 3px 16px;border-radius:0 5px 5px 0;border-left:2px solid #1e3a8a;font-size:.7rem;transition:background .25s,border-color .25s}
.tool-node-run{background:#090e1e;color:#60a5fa}
.tool-node-done{background:#060c06;border-left-color:rgba(34,197,94,.45);color:#4ade80}

/* ═══ Progress bar ═══ */
@keyframes _prog{0%{width:0%}20%{width:22%}55%{width:60%}80%{width:82%}100%{width:93%}}
.exec-prog{height:2px;background:linear-gradient(90deg,#1e3a5f,#3b82f6 55%,#8b5cf6);animation:_prog 14s ease-out forwards;border-radius:1px 1px 0 0}

/* ═══ Stream glow ═══ */
@keyframes _glow_in{from{opacity:0}to{opacity:1}}
.stream-glow{animation:_glow_in .2s ease-out}

/* ═══ Memory pill ═══ */
@keyframes _pill_in{from{opacity:0;transform:scale(.85)}to{opacity:1;transform:scale(1)}}
.mem-pill{display:inline-flex;align-items:center;gap:3px;background:#0a1628;border:1px solid #1e3a5f;border-radius:10px;padding:1px 7px;font-size:.62rem;color:#60a5fa;animation:_pill_in .15s ease-out}

/* ═══ Activity timeline ═══ */
.ev-row{position:relative;display:flex;align-items:flex-start;gap:8px;padding:3px 0 3px 20px}
.ev-row::before{content:'';position:absolute;left:5px;top:14px;bottom:-2px;width:1px;background:linear-gradient(to bottom,#1e293b60,transparent)}
.ev-row:last-child::before{display:none}
.ev-dot{position:absolute;left:0;top:5px;width:11px;height:11px;border-radius:50%;border:2px solid #070c18;flex-shrink:0}

/* ═══ Token badge ═══ */
@keyframes _tok_in{from{opacity:0;transform:translateY(-2px)}to{opacity:.85;transform:translateY(0)}}
.tok-badge{animation:_tok_in .12s ease-out}

/* ═══ Separator fade ═══ */
@keyframes _sep_in{from{opacity:0}to{opacity:1}}
.resp-sep{animation:_sep_in .2s ease-out}

/* ═══ VS Code-style thinking block ═══ */
.vsc-think{border-radius:4px;overflow:hidden;background:#0d1117;border:1px solid #30363d;margin:3px 0;}
.vsc-think-hdr{display:flex;align-items:center;gap:5px;padding:4px 10px 4px 7px;
  cursor:pointer;user-select:none;background:#0d1117;transition:background .12s;}
.vsc-think-hdr:hover{background:#161b22;}
.vsc-think-body{background:#070c14;padding:8px 12px;border-top:1px solid #21262d;}

/* ═══ Live stage latency badge ═══ */
.stage-lat{font-size:.58rem;font-family:monospace;color:#6b7280;margin-left:auto;padding-left:6px;}
.stage-lat-done{color:#4ade80;}
=======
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
>>>>>>> origin/main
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
<<<<<<< HEAD
                            on_click=lambda: _new_panel(),
=======
                            on_click=lambda: asyncio.ensure_future(_new_panel()),
>>>>>>> origin/main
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
<<<<<<< HEAD
                                    on_click=lambda: _new_panel(),
=======
                                    on_click=lambda: asyncio.ensure_future(_new_panel()),
>>>>>>> origin/main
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
<<<<<<< HEAD
                                tab_doc       = ui.tab("Document",  icon="upload_file")
=======
>>>>>>> origin/main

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

<<<<<<< HEAD
                                # DOCUMENT tab
                                with ui.tab_panel(tab_doc).classes("p-3 overflow-y-auto h-full flex flex-col gap-3"):
                                    ui.label("DOCUMENT CONTEXT").style(
                                        "font-size:.6rem;font-weight:700;color:#475569;letter-spacing:.1em;"
                                    )
                                    ui.label(
                                        "Upload any file — its text is injected into your messages so the agent can answer questions about it. "
                                        "Nothing is saved to disk or database."
                                    ).style("font-size:.68rem;color:#6b7280;line-height:1.4;")

                                    # Status card (built first so helpers below can reference labels)
                                    with ui.element("div").style(
                                        "background:#0f1624;border:1px solid #1e293b;"
                                        "border-radius:8px;padding:10px;min-height:48px;"
                                    ):
                                        doc_name_lbl = ui.label("No document loaded").style(
                                            "font-size:.75rem;color:#475569;font-style:italic;"
                                        )
                                        doc_size_lbl = ui.label("").style(
                                            "font-size:.65rem;color:#6b7280;margin-top:2px;"
                                        )

                                    # Preview (before upload widget so all labels exist)
                                    with ui.expansion("Preview (first 500 chars)", icon="preview").classes("w-full"):
                                        doc_preview_lbl = ui.label("—").style(
                                            "font-size:.68rem;font-family:monospace;color:#94a3b8;"
                                            "white-space:pre-wrap;word-break:break-word;"
                                        )

                                    def _refresh_doc_ui():
                                        """Update right-panel doc status labels from _doc_ctx."""
                                        if _doc_ctx["text"]:
                                            doc_name_lbl.text = f"\U0001f4c4 {_doc_ctx['name']}"
                                            doc_name_lbl.style(
                                                "font-size:.75rem;color:#60a5fa;"
                                                "font-style:normal;font-weight:600;"
                                            )
                                            chars = _doc_ctx["chars"]
                                            size_str = f"{chars:,} chars"
                                            if chars >= _DOC_MAX_CHARS:
                                                size_str += " (truncated to 40K)"
                                            doc_size_lbl.text = size_str
                                            doc_size_lbl.style(
                                                "font-size:.65rem;margin-top:2px;"
                                                f"color:{'#f59e0b' if chars > _DOC_WARN_CHARS else '#6b7280'};"
                                            )
                                            preview = _doc_ctx["text"][:500]
                                            doc_preview_lbl.text = (
                                                preview + "…" if len(_doc_ctx["text"]) > 500 else preview
                                            )
                                        else:
                                            doc_name_lbl.text = "No document loaded"
                                            doc_name_lbl.style(
                                                "font-size:.75rem;color:#475569;font-style:italic;"
                                            )
                                            doc_size_lbl.text = ""
                                            doc_preview_lbl.text = "—"
                                        # Refresh all composer chips too
                                        for _fn in _doc_chip_refreshers:
                                            try:
                                                _fn()
                                            except Exception:
                                                pass

                                    ui.label(
                                        "Supported: PDF, DOCX, PPTX, XLSX, TXT, MD, CSV, JSON, HTML, PY, JS …"
                                    ).style("font-size:.63rem;color:#6b7280;")

                                    async def _handle_doc_upload(e):
                                        import tempfile as _tf, pathlib as _pl
                                        suffix = _pl.Path(e.name).suffix.lower()
                                        try:
                                            with _tf.NamedTemporaryFile(
                                                suffix=suffix, delete=False
                                            ) as tmp:
                                                tmp.write(e.content.read())
                                                tmp_path = _pl.Path(tmp.name)
                                            try:
                                                text = await asyncio.to_thread(
                                                    _parse_doc_text, tmp_path, suffix
                                                )
                                            finally:
                                                try:
                                                    tmp_path.unlink()
                                                except Exception:
                                                    pass
                                        except Exception as exc:
                                            ui.notify(f"Could not read file: {exc}", type="negative")
                                            return
                                        if not text.strip():
                                            ui.notify("File appears empty or unreadable.", type="warning")
                                            return
                                        truncated = len(text) > _DOC_MAX_CHARS
                                        if truncated:
                                            text = text[:_DOC_MAX_CHARS]
                                        _doc_ctx["text"]  = text
                                        _doc_ctx["name"]  = e.name
                                        _doc_ctx["chars"] = len(text)
                                        _refresh_doc_ui()
                                        msg = f"Loaded '{e.name}' ({len(text):,} chars)"
                                        if truncated:
                                            msg += " — truncated to 40K chars"
                                        elif len(text) > _DOC_WARN_CHARS:
                                            msg += " — large doc, may consume significant context"
                                        ui.notify(msg, type="positive")

                                    ui.upload(
                                        label="Drop or click to upload",
                                        on_upload=_handle_doc_upload,
                                        auto_upload=True,
                                        max_file_size=20_000_000,
                                    ).props(
                                        "accept='.pdf,.docx,.pptx,.xlsx,.xls,.txt,.md,.csv,"
                                        ".json,.ndjson,.html,.htm,.py,.js,.ts,.yaml,.yml,.xml,.log'"
                                        " flat bordered"
                                    ).classes("w-full")

                                    def _clear_doc():
                                        _doc_ctx["text"]  = ""
                                        _doc_ctx["name"]  = ""
                                        _doc_ctx["chars"] = 0
                                        _refresh_doc_ui()
                                        ui.notify("Document cleared", type="info")

                                    ui.button(
                                        "Clear Document", icon="delete", on_click=_clear_doc,
                                    ).props("flat dense").classes("text-red-400 text-xs w-full")

=======
>>>>>>> origin/main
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
<<<<<<< HEAD
        # Redraw events — VS Code–style timeline with dots + timing
        events_col.clear()
        with events_col:
            if not a["events"]:
                ui.label("No events yet.").style(
                    "font-size:.72rem;color:#475569;font-style:italic;"
                )
            else:
                _EV_DOT = {
                    "running": "#3b82f6", "done": "#10b981",
                    "error": "#ef4444",   "waiting": "#f59e0b",
                }
                base_ts = a["events"][0].get("ts", 0.0)
                for ev in a["events"][-22:]:
                    c   = _EV_DOT.get(ev["status"], "#475569")
                    _ts = ev.get("ts", base_ts)
                    _el = _ts - base_ts
                    _el_str = f"{_el:.1f}s" if _el < 60 else f"{int(_el//60)}m{int(_el%60)}s"
                    with ui.element("div").classes("ev-row"):
                        ui.element("div").classes("ev-dot").style(f"background:{c};")
                        with ui.column().classes("flex-1 gap-0"):
                            ui.label(ev["label"]).style(
                                "font-size:.72rem;color:#94a3b8;"
                                "line-height:1.3;word-break:break-word;"
                            )
                            ui.label(_el_str).style(
                                "font-size:.6rem;color:#475569;font-family:monospace;"
                            )
=======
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
>>>>>>> origin/main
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
<<<<<<< HEAD
                            _load_into_active(t, tl)):
=======
                            asyncio.ensure_future(_load_into_active(t, tl))):
>>>>>>> origin/main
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
<<<<<<< HEAD
                        # Notify while the button's slot context is still alive —
                        # _render_sidebar() calls sess_col.clear() which destroys
                        # this button and invalidates its slot parent.
                        ui.notify("Conversation deleted.", type="positive", timeout=2000)
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
=======
                        ui.notify("Conversation deleted.", type="positive", timeout=2000)
>>>>>>> origin/main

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
<<<<<<< HEAD
                "enriched_prompt": False,
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
            "stop_btn":   None,
=======
>>>>>>> origin/main
        }

        with panels_container:
            p["container"] = ui.element("div").classes(
                "flex-1 flex flex-col w-full overflow-hidden"
            ).style("background:#0d1117;")
            p["container"].set_visibility(False)
            with p["container"]:
                # message scroll area
<<<<<<< HEAD
                with ui.scroll_area().classes("flex-1 w-full") as _sa:
                    p["chat_scroll"] = _sa
                    p["chat_col"] = ui.column().classes("w-full px-5 pt-5 pb-3 gap-4")
                    p["chat_col_cid"] = f"c{p['chat_col'].id}"
=======
                with ui.scroll_area().classes("flex-1 w-full"):
                    p["chat_scroll"] = None
                    p["chat_col"] = ui.column().classes("w-full px-5 pt-5 pb-3 gap-4")
>>>>>>> origin/main
                    with p["chat_col"]:
                        # welcome quick-start — populated async after panel creation
                        p["_welcome"] = ui.element("div").classes("w-full")

<<<<<<< HEAD
                # ── Status strip (VS Code–style, multi-segment) ───────────
                with ui.row().classes(
                    "w-full items-center gap-0 flex-shrink-0"
                ).style(
                    "background:#070c18;border-top:1px solid #1e293b;"
                    "min-height:24px;overflow:hidden;"
                ):
                    # Phase segment
                    with ui.row().classes("items-center gap-1 px-3 py-1").style(
                        "border-right:1px solid #1e293b;flex-shrink:0;"
                    ):
                        p["phase_icon"] = ui.icon(
                            "fiber_manual_record", size="0.6rem"
                        ).style("color:#475569;")
                        p["status_lbl"] = ui.label("Ready").style(
                            "font-size:.65rem;color:#475569;white-space:nowrap;"
                        )
                    # Agent label segment
                    p["_status_agent_seg"] = ui.element("div").style(
                        "padding:0 10px;border-right:1px solid #1e293b;"
                        "flex-shrink:0;display:flex;align-items:center;"
                    )
                    with p["_status_agent_seg"]:
                        p["_status_agent_lbl"] = ui.label("Auto").style(
                            "font-size:.65rem;color:#3b82f6;"
                        )
                    p["_status_agent_seg"].set_visibility(False)
                    # Flex spacer
                    ui.element("div").style("flex:1;")
                    # Metrics: tokens
                    p["metrics_lbl"] = ui.label("").style(
                        "font-size:.62rem;font-family:monospace;color:#3b82f6;"
                        "padding:0 10px;border-left:1px solid #1e293b;"
                    )

                # ── Composer ──────────────────────────────────────────────
                with ui.element("div").classes("flex-shrink-0 px-3 pb-2 pt-2").style(
                    "background:#070c18;border-top:1px solid #1e293b;"
                ):
                    # Single unified card: textarea + toolbar in one rounded box
                    with ui.element("div").style(
                        "background:#0f1624;border:1px solid #1e293b;border-radius:10px;"
                        "display:flex;flex-direction:column;gap:0;overflow:hidden;"
                    ):
                        p["user_input"] = ui.textarea(
                            placeholder="Message the agent…  Enter ↵ send · Shift+Enter newline",
                        ).props("autogrow rows=1 dark borderless").classes(
                            "w-full text-sm"
                        ).style(
                            "background:transparent;color:#e2e8f0;"
                            "padding:8px 12px 4px;resize:none;min-height:unset;"
                        )

                        # Toolbar row: agent | model | attach | chip ─── send
                        with ui.row().classes("w-full items-center gap-0").style(
                            "padding:2px 6px 4px 6px;border-top:1px solid #1a2236;min-height:34px;"
                        ):
                            # Agent selector (icon + compact select)
                            ui.icon("smart_toy", size="0.8rem").style(
                                "color:#475569;flex-shrink:0;margin-right:2px;"
                            )
                            p["agent_sel"] = ui.select(
                                options=agent_opts, value="", label="Agent",
                                on_change=lambda e, _p=p: _on_agent_change(_p, e.value),
                            ).props("dense options-dense dark borderless").classes(
                                "text-xs"
                            ).style("min-width:90px;max-width:130px;")

                            # Divider
                            ui.element("div").style(
                                "width:1px;height:16px;background:#1e293b;"
                                "flex-shrink:0;margin:0 4px;"
                            )

                            # Model selector
                            ui.icon("memory", size="0.8rem").style(
                                "color:#475569;flex-shrink:0;margin-right:2px;"
                            )
                            p["model_sel"] = ui.select(
                                options=model_opts, value="", label="Model",
                                on_change=lambda e, _p=p: _on_model_change(_p, e.value),
                            ).props("dense options-dense dark borderless").classes(
                                "text-xs"
                            ).style("min-width:90px;max-width:130px;")

                            # Divider
                            ui.element("div").style(
                                "width:1px;height:16px;background:#1e293b;"
                                "flex-shrink:0;margin:0 4px;"
                            )

                            # Spacer pushed left by the controls below
                            ui.element("div").style("flex:1;")

                            # --- doc chip + attach + send group ---
                            # Helper functions (defined before UI so lambdas can reference them)
                            _uploader_ref: list = [None]

                            def _clear_doc_chip():
                                _doc_ctx["text"]  = ""
                                _doc_ctx["name"]  = ""
                                _doc_ctx["chars"] = 0
                                try:
                                    _refresh_doc_ui()
                                except Exception:
                                    for _fn in _doc_chip_refreshers:
                                        try: _fn()
                                        except Exception: pass

                            async def _handle_composer_upload(e):
                                import tempfile as _tf, pathlib as _pl
                                suffix = _pl.Path(e.name).suffix.lower()
                                try:
                                    with _tf.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                                        tmp.write(e.content.read())
                                        tmp_path = _pl.Path(tmp.name)
                                    try:
                                        text = await asyncio.to_thread(
                                            _parse_doc_text, tmp_path, suffix
                                        )
                                    finally:
                                        try: tmp_path.unlink()
                                        except Exception: pass
                                except Exception as exc:
                                    ui.notify(f"Cannot read file: {exc}", type="negative")
                                    return
                                if not text.strip():
                                    ui.notify("File appears empty or unreadable.", type="warning")
                                    return
                                truncated = len(text) > _DOC_MAX_CHARS
                                if truncated:
                                    text = text[:_DOC_MAX_CHARS]
                                _doc_ctx["text"]  = text
                                _doc_ctx["name"]  = e.name
                                _doc_ctx["chars"] = len(text)
                                try:
                                    _refresh_doc_ui()
                                except Exception:
                                    for _fn in _doc_chip_refreshers:
                                        try: _fn()
                                        except Exception: pass
                                msg = f"'{e.name}' loaded ({len(text):,} chars)"
                                if truncated: msg += " — truncated to 40K"
                                elif len(text) > _DOC_WARN_CHARS: msg += " — large doc"
                                ui.notify(msg, type="positive")

                            async def _trigger_doc_pick():
                                if _uploader_ref[0]:
                                    await _uploader_ref[0].run_method("pickFiles")

                            # Right group: doc chip + attach btn + send btn
                            with ui.row().classes("items-center gap-1").style("flex-shrink:0;"):
                                # Doc chip pill (hidden until a doc is loaded)
                                doc_chip = ui.element("div").style(
                                    "display:none;align-items:center;gap:3px;"
                                    "background:#1e3a5f;border:1px solid #3b82f6;"
                                    "border-radius:20px;padding:1px 6px;"
                                )
                                p["_doc_chip"] = doc_chip
                                with doc_chip:
                                    ui.icon("description", size="0.75rem").style(
                                        "color:#60a5fa;flex-shrink:0;"
                                    )
                                    doc_chip_lbl = ui.label("").style(
                                        "font-size:.62rem;color:#93c5fd;max-width:90px;"
                                        "overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
                                    )
                                    p["_doc_chip_lbl"] = doc_chip_lbl
                                    ui.icon("close", size="0.7rem").style(
                                        "color:#60a5fa;cursor:pointer;flex-shrink:0;"
                                    ).on("click", lambda: _clear_doc_chip())

                                def _refresh_chip(_chip=doc_chip, _lbl=doc_chip_lbl):
                                    if _doc_ctx["text"]:
                                        _chip.style(
                                            "display:inline-flex;align-items:center;gap:3px;"
                                            "background:#1e3a5f;border:1px solid #3b82f6;"
                                            "border-radius:20px;padding:1px 6px;"
                                        )
                                        name = _doc_ctx["name"]
                                        _lbl.text = name[:16] + "…" if len(name) > 16 else name
                                    else:
                                        _chip.style("display:none;")
                                        _lbl.text = ""

                                _doc_chip_refreshers.append(_refresh_chip)

                                # Hidden uploader (triggered by paperclip)
                                with ui.element("div").style(
                                    "position:absolute;width:1px;height:1px;"
                                    "opacity:0;overflow:hidden;pointer-events:none;"
                                ):
                                    _uploader = ui.upload(
                                        on_upload=_handle_composer_upload,
                                        auto_upload=True,
                                        max_file_size=20_000_000,
                                    ).props(
                                        "accept='.pdf,.docx,.pptx,.xlsx,.xls,.txt,.md,.csv,"
                                        ".json,.ndjson,.html,.htm,.py,.js,.ts,.yaml,.yml,.xml,.log'"
                                    )
                                    _uploader_ref[0] = _uploader

                                ui.button(
                                    icon="attach_file",
                                    on_click=_trigger_doc_pick,
                                ).props("flat dense round").style(
                                    "color:#475569;width:26px;height:26px;min-height:unset;"
                                ).tooltip("Attach document")

                                # Enriched Prompt toggle — when on, an LLM rewrites the
                                # message into a clearer prompt before it's used anywhere
                                # (response generation, RAG queries, tool execution).
                                def _toggle_enrich(_p=p):
                                    _p["_s"]["enriched_prompt"] = not _p["_s"]["enriched_prompt"]
                                    on = _p["_s"]["enriched_prompt"]
                                    enrich_btn.style(
                                        ("color:#a855f7;background:rgba(168,85,247,.18);"
                                         if on else "color:#475569;background:transparent;")
                                        + "width:26px;height:26px;min-height:unset;"
                                    )
                                    enrich_btn.tooltip(
                                        f"Enriched Prompt — currently {'ON' if on else 'OFF'} "
                                        "(AI rewrites your message before it's used)"
                                    )
                                    ui.notify(
                                        "Enriched Prompt ON — your next message will be "
                                        "optimized by AI before use." if on else "Enriched Prompt OFF",
                                        type="info" if on else "warning", timeout=2000,
                                    )

                                enrich_btn = ui.button(
                                    icon="auto_fix_high",
                                    on_click=_toggle_enrich,
                                ).props("flat dense round").style(
                                    "color:#475569;width:26px;height:26px;min-height:unset;"
                                ).tooltip(
                                    "Enriched Prompt — currently OFF "
                                    "(AI rewrites your message before it's used)"
                                )
                                p["_enrich_btn"] = enrich_btn

                                p["send_btn"] = ui.button(
                                    icon="send",
                                    on_click=lambda _p=p: _send(_p),
                                ).props("round unelevated").style(
                                    "height:26px;width:26px;min-height:unset;"
                                    "background:linear-gradient(135deg,#3b82f6,#8b5cf6);"
                                    "color:white;box-shadow:0 0 8px rgba(99,102,241,.3);"
                                    "font-size:.7rem;"
                                )

                                async def _stop_running(_p=p):
                                    task = _p["_s"].get("_task")
                                    if task and not task.done():
                                        task.cancel()

                                p["stop_btn"] = ui.button(
                                    icon="stop",
                                    on_click=lambda _p=p: _stop_running(_p),
                                ).props("round unelevated").style(
                                    "height:26px;width:26px;min-height:unset;"
                                    "background:#dc2626;color:white;font-size:.7rem;"
                                ).tooltip("Stop")
                                p["stop_btn"].set_visibility(False)

        # Keyboard shortcut for this panel
        p["user_input"].on(
            "keydown.enter",
            lambda e, _p=p: _send(_p)
=======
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
>>>>>>> origin/main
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
<<<<<<< HEAD
                ).on("click", lambda _e, idx=i: _activate_panel(idx)):
=======
                ).on("click", lambda _e, idx=i: asyncio.ensure_future(_activate_panel(idx))):
>>>>>>> origin/main
                    if busy:
                        ui.icon("pending", size="0.8rem").style("color:#f59e0b;flex-shrink:0;")
                    ui.label(title).style(
                        "flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
                    )
                    if len(open_panels) > 1:
                        ui.icon("close", size="0.7rem").style(
                            "color:#475569;flex-shrink:0;"
<<<<<<< HEAD
                        ).on("click.stop", lambda _e, idx=i: _close_panel(idx))
=======
                        ).on("click.stop", lambda _e, idx=i: asyncio.ensure_future(_close_panel(idx)))
>>>>>>> origin/main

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
<<<<<<< HEAD
                                return _send(_p)
=======
                                asyncio.ensure_future(_send(_p))
>>>>>>> origin/main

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

<<<<<<< HEAD
    # Per-agent accent colours for bubble icon (key = substring of agent_name lower)
    _AGENT_ACCENT: dict[str, tuple] = {
        "researcher": ("#0a1e2e", "#0ea5e9"),
        "coder":      ("#071a0f", "#22c55e"),
        "document":   ("#1a0f04", "#f97316"),
        "ansa":       ("#071428", "#38bdf8"),
        "animator":   ("#1a0a2e", "#a855f7"),
        "cae":        ("#150a2e", "#8b5cf6"),
    }

    def _agent_bubble_start(p: dict, agent_name: str) -> tuple:
        result: list = []
        # Pick accent colour
        _bg, _col = "#162032", "#58a6ff"
        for k, (b, c) in _AGENT_ACCENT.items():
            if k in (agent_name or "").lower():
                _bg, _col = b, c
                break

        with p["chat_col"]:
            with ui.element("div").classes("vsc-msg w-full flex justify-start items-start gap-2 py-1"):
                # Agent icon badge
                with ui.element("div").style(
                    f"width:28px;height:28px;border-radius:7px;flex-shrink:0;margin-top:2px;"
                    f"background:{_bg};border:1px solid {_col}50;"
                    f"display:flex;align-items:center;justify-content:center;"
                ):
                    ui.icon("smart_toy", size="0.9rem").style(f"color:{_col};")

                with ui.column().classes("flex-1 max-w-3xl gap-0"):
                    # ── Header: name + live token badge ──────────────────────
                    with ui.row().classes("items-center gap-2 mb-1").style("padding-left:2px;"):
                        ui.label(agent_name).style(
                            f"font-size:.65rem;font-weight:700;color:{_col};"
                        )
                        tok_badge = ui.label("").classes("tok-badge").style(
                            "font-size:.58rem;font-family:monospace;color:#3b82f6;"
                            "padding:0 6px;background:#0a1422;border-radius:10px;"
                            "border:1px solid #1e3a5f;"
                        )
                        tok_badge.set_visibility(False)

                    # ── Message card ──────────────────────────────────────────
                    msg_card = ui.element("div").style(
                        "background:#161b22;border:1px solid #21262d;"
                        "border-radius:0 8px 8px 8px;width:100%;overflow:hidden;"
                    )
                    with msg_card:
                        # Animated progress bar across top (shown while processing)
                        prog_bar = ui.element("div").classes("exec-prog")
                        prog_bar.set_visibility(False)

                        with ui.element("div").style("padding:10px 14px;"):
                            # ── Execution pipeline: node + tool cards ─────────
                            pipeline_area = ui.column().classes("w-full gap-0.5")
                            pipeline_area.set_visibility(False)

                            # ── Thin separator between pipeline and response ──
                            resp_sep = ui.element("div").classes("resp-sep").style(
                                "height:1px;background:#21262d;margin:7px 0 5px;"
                            )
                            resp_sep.set_visibility(False)

                            # ── Wave thinking animation (5 dots) ─────────────
                            thinking_row = ui.element("div").style(
                                "display:flex;align-items:flex-end;gap:4px;padding:5px 2px 4px;"
                            )
                            with thinking_row:
                                _wave_colors = [
                                    "#1e3a5f","#1e4a8a","#3b82f6","#1e4a8a","#1e3a5f"
                                ]
                                for _i in range(5):
                                    ui.element("div").classes(f"tw{_i}").style(
                                        f"width:5px;height:5px;border-radius:50%;"
                                        f"background:{_wave_colors[_i]};"
                                    )

                            # ── Streaming response text ───────────────────────
                            stream_lbl = ui.label("").style(
                                "font-size:.85rem;color:#cdd9e5;"
                                "white-space:pre-wrap;word-break:break-word;line-height:1.62;"
                            )

                    # Store refs used by helper functions
                    p["_cur_thinking"]         = thinking_row
                    p["_cur_pipeline_area"]    = pipeline_area
                    p["_cur_tool_area"]        = pipeline_area   # tools → same column
                    p["_cur_sep"]              = resp_sep
                    p["_cur_prog_bar"]         = prog_bar
                    p["_cur_tok_badge"]        = tok_badge
                    p["_pipeline_has_content"] = False
                    # Active node tracking
                    p["_cur_active_node_refs"] = None  # dict: card/spinner/time/check/lbl
                    p["_cur_node_start_ts"]    = 0.0
                    p["_cur_node_timer"]       = None  # live latency tick timer
                    # Tool tracking
                    p["_cur_tool_refs"]        = {}    # name→(card,spinner,time,check)
                    p["_cur_tool_timers"]      = {}    # name→ui.timer (live latency tick)
                    p["_cur_tool_start_ts"]    = {}    # name→float
                    p["_cur_last_tool"]        = ""
                    # Legacy compat refs (set to None; wrapped in try/except in _send)
                    p["_cur_steps_area"]  = None
                    p["_cur_exec_strip"]  = None
                    p["_cur_exec_lbl"]    = None
                    p["_cur_step_spc"]    = None

=======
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
>>>>>>> origin/main
                    result.extend([msg_card, stream_lbl])
        return result[0], result[1]

    def _agent_bubble_finish(msg_card, stream_lbl, final_text: str):
        msg_card.clear()
        with msg_card:
<<<<<<< HEAD
            with ui.element("div").style("padding:10px 14px;"):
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
            # ── Response footer: copy button ──────────────────────────────
            with ui.row().classes("items-center px-3 pb-2").style(
                "border-top:1px solid #1e293b14;"
            ):
                ui.element("div").style("flex:1;")
                ui.button(
                    icon="content_copy",
                    on_click=lambda t=final_text: ui.run_javascript(
                        f"navigator.clipboard.writeText({json.dumps(t)})"
                    ),
                ).props("flat dense round").style(
                    "color:#484f58;font-size:.6rem;min-height:unset;padding:2px 4px;"
                ).tooltip("Copy response")
=======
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
>>>>>>> origin/main

    def _set_phase(p: dict, phase: str, detail: str = ""):
        p["_s"]["phase"] = phase
        ico, col, txt = _PHASE.get(phase, ("circle", "#475569", phase))
        label = f"{txt} — {detail.replace('_', ' ')}" if detail and phase == "running" else txt
        p["phase_icon"].name = ico
        p["phase_icon"].style(f"color:{col};")
        p["status_lbl"].text = label
<<<<<<< HEAD
        p["status_lbl"].style(f"font-size:.65rem;color:{col};white-space:nowrap;")
=======
        p["status_lbl"].style(f"font-size:.7rem;color:{col};flex:1;")
>>>>>>> origin/main
        if open_panels and open_panels[active_idx[0]] is p:
            phase_dot.name = ico
            phase_dot.style(f"color:{col};")
            phase_lbl.text = label
            phase_lbl.style(f"font-size:.72rem;font-weight:600;color:{col};")

    def _push_ev(p: dict, icon: str, label: str, status: str = "running"):
<<<<<<< HEAD
        p["_act"]["events"].append({
            "icon": icon, "label": label, "status": status,
            "ts": time.time(),
        })
        if open_panels and open_panels[active_idx[0]] is p:
            _sync_right_panel()

    def _setup_scroll_observer(p: dict) -> None:
        """Install a MutationObserver that keeps the chat pinned to the bottom.
        Uses respond=False so the JS is sent fire-and-forget (safe from sync code)."""
        cid = p.get("chat_col_cid")
        if not cid:
            return
        try:
            ui.run_javascript(f"""
(function() {{
  var col = document.getElementById('{cid}');
  if (!col || col.__chatObserver) return;
  function findScroller(el) {{
    while (el && el !== document.body) {{
      var st = window.getComputedStyle(el);
      if (st.overflowY === 'auto' || st.overflowY === 'scroll') return el;
      el = el.parentElement;
    }}
    return null;
  }}
  var scroller = findScroller(col);
  if (!scroller) return;
  var pinned = true;
  scroller.addEventListener('scroll', function() {{
    pinned = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 40;
  }}, {{passive: true}});
  col.__chatObserver = new MutationObserver(function() {{
    if (pinned) scroller.scrollTop = scroller.scrollHeight;
  }});
  col.__chatObserver.observe(col, {{childList: true, subtree: true, characterData: true}});
}})();
""", respond=False)
        except Exception:
            pass

    def _scroll_chat(p: dict) -> None:
        """Imperatively scroll to bottom.  respond=False = fire-and-forget JS,
        safe to call from synchronous code without blocking the event loop."""
        cid = p.get("chat_col_cid")
        if not cid:
            return
        try:
            ui.run_javascript(f"""
(function() {{
  var col = document.getElementById('{cid}');
  if (!col) return;
  function findScroller(el) {{
    while (el && el !== document.body) {{
      var st = window.getComputedStyle(el);
      if (st.overflowY === 'auto' || st.overflowY === 'scroll') return el;
      el = el.parentElement;
    }}
    return null;
  }}
  var sc = findScroller(col);
  if (sc) sc.scrollTop = sc.scrollHeight;
}})();
""", respond=False)
        except Exception:
            pass

    def _tool_call_card(p: dict, tool_name: str) -> None:
        """Add an animated tool card to the pipeline area (running state)."""
        pa = p.get("_cur_pipeline_area")
        if not pa:
            return
        try:
            try:
                p["_cur_thinking"].set_visibility(False)
            except Exception:
                pass
            pa.set_visibility(True)
            try:
                p["_cur_prog_bar"].set_visibility(True)
            except Exception:
                pass
            p["_cur_last_tool"] = tool_name
            p.setdefault("_cur_tool_start_ts", {})[tool_name] = time.time()
            p.setdefault("_cur_tool_refs", {})
            p["_pipeline_has_content"] = True

            with pa:
                card = ui.element("div").classes("tool-in tool-node tool-node-run")
                with card:
                    ui.icon("build", size="0.65rem").style(
                        "color:#58a6ff;flex-shrink:0;"
                    )
                    ui.label(tool_name).style(
                        "flex:1;font-family:monospace;font-size:.68rem;color:#79c0ff;"
                    )
                    spn = ui.spinner("dots", size="xs").style(
                        "color:#484f58;flex-shrink:0;"
                    )
                    tlbl = ui.label("0ms").style(
                        "font-size:.6rem;font-family:monospace;"
                        "color:#3b82f6;flex-shrink:0;min-width:42px;text-align:right;"
                    )
                    chk = ui.icon("check_circle", size="0.65rem").style(
                        "color:transparent;flex-shrink:0;"
                    )
            p["_cur_tool_refs"][tool_name] = (card, spn, tlbl, chk)

            # Live elapsed-time tick for tool card
            _ts = p["_cur_tool_start_ts"][tool_name]
            def _tool_tick(tl=tlbl, ts=_ts):
                try:
                    ms = int((time.time() - ts) * 1000)
                    tl.text = f"{ms/1000:.1f}s" if ms >= 1000 else f"{ms}ms"
                except Exception:
                    pass

            p.setdefault("_cur_tool_timers", {})[tool_name] = ui.timer(0.2, _tool_tick)
        except Exception:
            pass

    def _tool_done_card(p: dict, tool_name: str) -> None:
        """Transition the matching tool card from running → done; cancel live timer."""
        try:
            # Cancel per-tool live tick
            try:
                tt = p.get("_cur_tool_timers", {}).pop(tool_name, None)
                if tt:
                    tt.cancel()
            except Exception:
                pass

            refs = (
                p.get("_cur_tool_refs", {}).get(tool_name)
                or p.get("_cur_tool_refs", {}).get(p.get("_cur_last_tool", ""))
            )
            if not refs:
                return
            card, spn, tlbl, chk = refs
            elapsed = int(
                (time.time() - p.get("_cur_tool_start_ts", {}).get(tool_name, time.time())) * 1000
            )
            lat_text = f"{elapsed/1000:.1f}s" if elapsed >= 1000 else f"{elapsed}ms"
            try:
                card.classes(remove="tool-node-run")
                card.classes(add="tool-node-done")
                spn.set_visibility(False)
                tlbl.text = lat_text
                tlbl.style(
                    "font-size:.6rem;font-family:monospace;"
                    "color:#4ade80;flex-shrink:0;min-width:42px;text-align:right;"
                )
                chk.classes(add="check-pop")
                chk.style("color:#22c55e;flex-shrink:0;")
            except Exception:
                pass
        except Exception:
            pass

    # ── Icon picker for node labels ────────────────────────────────────────
    def _node_icon_for(label: str) -> str:
        l = label.lower()
        if "memory" in l:   return "psychology"
        if "plan" in l:     return "account_tree"
        if "research" in l: return "search"
        if "cod" in l:      return "code"
        if "doc" in l:      return "description"
        if "format" in l:   return "format_align_left"
        if "anim" in l:     return "movie_creation"
        if "cae" in l:      return "account_tree"
        if "ansa" in l:     return "engineering"
        if "sav" in l:      return "save"
        return "smart_toy"

    def _show_exec_step(p: dict, label: str) -> None:
        """Add an animated running node card with live elapsed-time counter."""
        try:
            try:
                p["_cur_thinking"].set_visibility(False)
            except Exception:
                pass
            pa = p.get("_cur_pipeline_area")
            if pa:
                pa.set_visibility(True)
            try:
                p["_cur_prog_bar"].set_visibility(True)
            except Exception:
                pass

            p["_cur_node_start_ts"]    = time.time()
            p["_pipeline_has_content"] = True

            if not pa:
                return

            with pa:
                ico = _node_icon_for(label)
                card = ui.element("div").classes("step-node step-node-run node-running stage-in")
                with card:
                    ui.icon(ico, size="0.7rem").style("color:#60a5fa;flex-shrink:0;")
                    lbl_el = ui.label(label).style("flex:1;font-size:.7rem;color:#93c5fd;")
                    spn = ui.spinner("dots", size="xs").style("color:#3b82f6;flex-shrink:0;")
                    tlbl = ui.label("0ms").style(
                        "font-size:.6rem;font-family:monospace;"
                        "color:#3b82f6;flex-shrink:0;min-width:42px;text-align:right;"
                    )
                    chk = ui.icon("check_circle", size="0.7rem").style(
                        "color:transparent;flex-shrink:0;"
                    )

            p["_cur_active_node_refs"] = {
                "card": card, "spinner": spn,
                "time": tlbl, "check": chk, "label": lbl_el,
            }

            # Live elapsed-time tick (200 ms interval)
            _ts = p["_cur_node_start_ts"]
            def _tick(tl=tlbl, ts=_ts):
                try:
                    ms = int((time.time() - ts) * 1000)
                    tl.text = f"{ms/1000:.1f}s" if ms >= 1000 else f"{ms}ms"
                except Exception:
                    pass

            # Cancel previous timer if still alive
            try:
                old = p.get("_cur_node_timer")
                if old:
                    old.cancel()
            except Exception:
                pass
            p["_cur_node_timer"] = ui.timer(0.2, _tick)

        except Exception:
            pass

    def _add_done_step(p: dict, icon: str, label: str) -> None:
        """Transition the current running node card to done state; cancel live timer."""
        try:
            # Stop live latency tick
            try:
                nt = p.get("_cur_node_timer")
                if nt:
                    nt.cancel()
                    p["_cur_node_timer"] = None
            except Exception:
                pass

            elapsed = int(
                (time.time() - p.get("_cur_node_start_ts", time.time())) * 1000
            )
            lat_text = f"{elapsed/1000:.1f}s" if elapsed >= 1000 else f"{elapsed}ms"

            refs = p.get("_cur_active_node_refs")
            if refs:
                try:
                    refs["card"].classes(remove="step-node-run node-running")
                    refs["card"].classes(add="step-node-done")
                    refs["spinner"].set_visibility(False)
                    refs["label"].text = label
                    refs["label"].style("flex:1;font-size:.7rem;color:#4ade80;")
                    refs["time"].text = lat_text
                    refs["time"].style(
                        "font-size:.6rem;font-family:monospace;"
                        "color:#4ade80;flex-shrink:0;min-width:42px;text-align:right;"
                    )
                    refs["check"].classes(add="check-pop")
                    refs["check"].style("color:#22c55e;flex-shrink:0;")
                except Exception:
                    pass
            p["_cur_active_node_refs"] = None
        except Exception:
            pass

    def _render_thought_block(p: dict, thoughts: list) -> None:
        """Render LLM reasoning as a VS Code-style collapsible block (starts collapsed)."""
        import re as _re_th
        try:
            pa = p.get("_cur_pipeline_area")
            if not pa:
                return
            cleaned: list[str] = []
            for t in thoughts:
                if "<think>" in t:
                    inner = "\n".join(_re_th.findall(r"<think>(.*?)</think>", t, _re_th.DOTALL))
                    outer = _re_th.sub(r"<think>.*?</think>", "", t, flags=_re_th.DOTALL).strip()
                    combined = "\n".join(filter(None, [outer, inner])).strip()
                else:
                    combined = t.strip()
                if combined:
                    cleaned.append(combined[:4000])
            if not cleaned:
                return

            total_chars = sum(len(c) for c in cleaned)
            char_label = f"{total_chars / 1000:.1f}k chars" if total_chars >= 1000 else f"{total_chars} chars"

            pa.set_visibility(True)
            p["_pipeline_has_content"] = True

            with pa:
                with ui.element("div").classes("vsc-think"):
                    is_open = [False]  # collapsed by default, like VS Code
                    with ui.element("div").classes("vsc-think-hdr") as hdr:
                        chevron = ui.label("▶").style(
                            "font-size:.65rem;color:#7d8590;font-family:monospace;"
                            "width:10px;text-align:center;flex-shrink:0;"
                        )
                        ui.label("Thinking").style(
                            "font-size:.7rem;color:#7d8590;font-weight:500;flex:1;"
                        )
                        ui.label(f"{char_label} · {len(cleaned)} step(s)").style(
                            "font-size:.6rem;color:#484f58;background:#161b22;"
                            "padding:1px 8px;border-radius:10px;border:1px solid #30363d;"
                        )
                    with ui.element("div").classes("vsc-think-body") as body:
                        for i, chunk in enumerate(cleaned):
                            if i > 0:
                                ui.element("div").style(
                                    "height:1px;background:#21262d;margin:5px 0;"
                                )
                            ui.label(chunk).style(
                                "font-size:.68rem;color:#8b949e;white-space:pre-wrap;"
                                "word-break:break-word;line-height:1.55;font-family:monospace;"
                            )
                    body.set_visibility(False)

                    def _toggle(b=body, c=chevron, io=is_open):
                        io[0] = not io[0]
                        b.set_visibility(io[0])
                        c.text = "▼" if io[0] else "▶"

                    hdr.on("click", _toggle)
        except Exception:
            pass

    def _cae_plan_card_start(p: dict) -> tuple:
        """Inject an empty CAE pipeline card into chat_col. Returns (card_el, plan_col)."""
        with p["chat_col"]:
            with ui.element("div").classes("vsc-msg w-full").style(
                "background:#070e1c;border:1px solid #1e3a5f;"
                "border-left:3px solid #3b82f6;"
                "border-radius:0 10px 10px 10px;padding:10px 14px;margin-top:2px;"
            ) as card:
                with ui.row().classes("items-center gap-2 mb-2"):
                    ui.icon("account_tree", size="0.85rem").style("color:#60a5fa;")
                    ui.label("CAE EXECUTION PIPELINE").style(
                        "font-size:.58rem;font-weight:700;color:#3b82f6;letter-spacing:.14em;"
                    )
                    ui.spinner("dots", size="sm").style("color:#3b82f6;margin-left:auto;")
                plan_col = ui.column().classes("w-full gap-0")
                with plan_col:
                    with ui.row().classes("items-center gap-2 py-1"):
                        ui.spinner("dots", size="xs").style("color:#fbbf24;")
                        ui.label("Building execution plan…").style(
                            "font-size:.73rem;color:#94a3b8;font-style:italic;"
                        )
        return card, plan_col

=======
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

>>>>>>> origin/main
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
<<<<<<< HEAD
            _scroll_chat(p)
=======
>>>>>>> origin/main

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
<<<<<<< HEAD
        _scroll_chat(p)
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
            return _new_panel()
=======
            asyncio.ensure_future(_new_panel())
>>>>>>> origin/main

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
<<<<<<< HEAD
        p["_s"]["_task"]      = asyncio.current_task()
        p["send_btn"].props("disabled")
        try:
            p["stop_btn"].set_visibility(True)
        except Exception:
            pass
        _setup_scroll_observer(p)
=======
        p["send_btn"].props("disabled")
>>>>>>> origin/main

        # Dismiss the welcome quick-start panel on first send
        if p.get("_welcome"):
            try:
                p["_welcome"].clear()
                p["_welcome"].set_visibility(False)
            except Exception:
                pass
            p["_welcome"] = None

        _user_bubble(p, message)
<<<<<<< HEAD
        _scroll_chat(p)
=======
>>>>>>> origin/main
        p["_act"].update({
            "events": [], "memory": {"retrieved": 0, "semantic": 0, "episodic": 0},
            "metrics": {"tokens": 0, "latency_ms": 0, "tool_calls": 0},
        })
<<<<<<< HEAD
        # Reset status bar agent segment for new message
        try:
            p["_status_agent_seg"].set_visibility(False)
        except Exception:
            pass
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
        _scroll_chat(p)
        full_response = ""

        # Mutable refs for live CAE pipeline card + polling timer
        _cae_session_id   = [""]
        _cae_plan_col_ref = [None]
        _cae_timer_ref    = [None]
        _cae_hash_ref     = [""]

        # ── Tool-input side-channel refs ───────────────────────────────────────
        _input_form_shown = [False]   # True while form is visible
        _input_form_ref   = [None]    # element ref for cleanup
        _input_poll_ref   = [None]    # timer ref

=======
        full_response = ""

>>>>>>> origin/main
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
<<<<<<< HEAD
                            on_click=lambda rid=request_id, el=appr_el: _do_resume_and_finish(
                                p, p["_s"]["thread_id"], "approve", rid,
                                msg_card, stream_lbl, message,
                                p["_s"]["start_ts"], el,
=======
                            on_click=lambda rid=request_id, el=appr_el: asyncio.ensure_future(
                                _do_resume_and_finish(
                                    p, p["_s"]["thread_id"], "approve", rid,
                                    msg_card, stream_lbl, message,
                                    p["_s"]["start_ts"], el,
                                )
>>>>>>> origin/main
                            ),
                        ).props("dense unelevated no-caps").style(
                            "background:#1a7f37;color:#fff;font-size:.75rem;"
                            "padding:4px 14px;border-radius:6px;"
                        )
                        ui.button(
                            "Reject", icon="close",
<<<<<<< HEAD
                            on_click=lambda rid=request_id, el=appr_el: _do_resume_and_finish(
                                p, p["_s"]["thread_id"], "reject", rid,
                                msg_card, stream_lbl, message,
                                p["_s"]["start_ts"], el,
=======
                            on_click=lambda rid=request_id, el=appr_el: asyncio.ensure_future(
                                _do_resume_and_finish(
                                    p, p["_s"]["thread_id"], "reject", rid,
                                    msg_card, stream_lbl, message,
                                    p["_s"]["start_ts"], el,
                                )
>>>>>>> origin/main
                            ),
                        ).props("dense unelevated no-caps").style(
                            "background:#b91c1c;color:#fff;font-size:.75rem;"
                            "padding:4px 14px;border-radius:6px;"
                        )

<<<<<<< HEAD
        # ── Inline tool-input form — rendered directly in the chat flow ──────────
        def _show_tool_input_form(req: dict) -> None:
            tool_name = req["tool_name"]
            fields    = req["fields"]
            thread_id = p["_s"]["thread_id"]

            has_suggestions = any(f.get("llm_suggestion") for f in fields)
            ui.notify(
                f"Agent needs input for '{tool_name}' — "
                + ("review AI-suggested values before proceeding"
                   if has_suggestions else f"{len(fields)} required field(s) to fill"),
                type="info",
                timeout=12000,
            )
            _set_phase(p, "waiting")

            with p["chat_col"]:
                form_el = ui.element("div").classes("vsc-msg w-full").style(
                    "background:#0a1628;border:1px solid #1e40af;"
                    "border-left:4px solid #3b82f6;"
                    "border-radius:8px;padding:14px 16px;margin:4px 0;"
                )
                _input_form_ref[0] = form_el
                with form_el:
                    # ── Header ────────────────────────────────────────────────
                    with ui.row().classes("items-center gap-2 mb-1"):
                        ui.icon("edit_note", size="1rem").style("color:#3b82f6;")
                        ui.label(f"Tool: {tool_name}").style(
                            "font-size:.84rem;font-weight:700;color:#60a5fa;"
                        )
                        ui.label(f"· {len(fields)} required field(s)").style(
                            "font-size:.72rem;color:#475569;"
                        )
                    ui.label(
                        "Fill in the mandatory parameters below. All fields are required to run this tool."
                    ).style("font-size:.72rem;color:#64748b;margin-bottom:12px;")

                    inputs: dict = {}
                    for field in fields:
                        description = field.get("description", "")
                        suggestion  = field.get("llm_suggestion", "")
                        with ui.element("div").classes("w-full mb-4").style(
                            "border-bottom:1px solid #1e293b;padding-bottom:10px;"
                        ):
                            # Field label with required asterisk
                            with ui.row().classes("items-center gap-1 mb-1"):
                                ui.label(field["label"]).style(
                                    "font-size:.8rem;font-weight:600;color:#93c5fd;"
                                )
                                ui.label("*").style("color:#ef4444;font-size:.8rem;")
                                ui.label("required").style(
                                    "font-size:.63rem;color:#374151;"
                                    "background:#1f2937;padding:1px 5px;"
                                    "border-radius:3px;margin-left:2px;"
                                )
                            # Description always visible below label
                            if description:
                                ui.label(description).style(
                                    "font-size:.72rem;color:#94a3b8;"
                                    "margin-bottom:6px;display:block;"
                                    "line-height:1.4;"
                                )
                            # Input field — password mode for credential fields
                            _is_pw = field["name"].lower() in {
                                "password", "passwd", "secret", "passphrase", "private_key"
                            }
                            inp = ui.input(
                                value=suggestion,
                                placeholder=f"Enter {field['label'].lower()}…",
                                password=_is_pw,
                                password_toggle_button=_is_pw,
                            ).props("outlined dense dark").classes("w-full")
                            if suggestion:
                                with ui.row().classes("items-center gap-1 mt-1"):
                                    ui.icon("auto_awesome", size="0.7rem").style("color:#f59e0b;")
                                    ui.label(
                                        "AI suggested — verify before submitting"
                                    ).style(
                                        "font-size:.62rem;color:#f59e0b;"
                                    )
                        inputs[field["name"]] = inp

                    # ── Buttons ────────────────────────────────────────────────
                    async def submit_values(_el=form_el, _inps=inputs) -> None:
                        values = {name: inp.value for name, inp in _inps.items()}
                        from agents.tool_input import tool_input_broker
                        tool_input_broker.submit(thread_id, values)
                        _input_form_shown[0] = False
                        _input_form_ref[0]   = None
                        try:
                            _el.delete()
                        except Exception:
                            pass

                    async def skip_input(_el=form_el) -> None:
                        from agents.tool_input import tool_input_broker
                        tool_input_broker.cancel(thread_id)
                        _input_form_shown[0] = False
                        _input_form_ref[0]   = None
                        try:
                            _el.delete()
                        except Exception:
                            pass

                    with ui.row().classes("gap-3 mt-3 items-center"):
                        ui.button(
                            "Submit & Run", icon="check_circle",
                            on_click=submit_values,
                        ).props("dense unelevated no-caps").style(
                            "background:#1d4ed8;color:#fff;"
                            "font-size:.75rem;padding:4px 16px;border-radius:6px;"
                        )
                        ui.button(
                            "Skip tool", on_click=skip_input,
                        ).props("flat dense no-caps").style(
                            "color:#475569;font-size:.73rem;"
                        )

            _scroll_chat(p)

        def _check_tool_input() -> None:
            if _input_form_shown[0]:
                return
            from agents.tool_input import tool_input_broker
            req = tool_input_broker.get_pending(p["_s"]["thread_id"])
            if req:
                _input_form_shown[0] = True
                _show_tool_input_form(req)

        # ── Optional: LLM-based prompt enrichment (composer toggle) ─────────
        # When on, the raw message is rewritten by the LLM *first*, and only
        # that rewritten prompt is used for the task below — i.e. for the
        # agent response, RAG queries, and tool execution.
        enriched_message = message
        if p["_s"].get("enriched_prompt"):
            _push_ev(p, "auto_fix_high", "Enriching prompt…")
            try:
                from agents.prompt_enrichment import enrich_prompt
                enriched_message = await enrich_prompt(message, model=pref_model)
            except Exception:
                enriched_message = message

        # Build the task string: inject uploaded doc text if present (ephemeral only)
        if _doc_ctx.get("text"):
            task_content = (
                f"[DOCUMENT: {_doc_ctx['name']}]\n\n"
                f"{_doc_ctx['text']}\n\n"
                f"---\n\nUser question: {enriched_message}"
            )
        else:
            task_content = enriched_message

        try:
            state = initial_state(
                task=task_content,
=======
        try:
            state = initial_state(
                task=message,
>>>>>>> origin/main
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
<<<<<<< HEAD
                state["messages"] = history_msgs + [{"role": "user", "content": task_content}]
            else:
                state["messages"] = [{"role": "user", "content": task_content}]

            state["preferred_agent"] = pref_agent
            state["preferred_model"] = pref_model
            _builtin_agent_ids = {
                "researcher", "coder", "document_agent",
                "ansa_agent", "animator_agent", "cae_orchestrator",
            }
=======
                state["messages"] = history_msgs + [{"role": "user", "content": message}]
            else:
                state["messages"] = [{"role": "user", "content": message}]

            state["preferred_agent"] = pref_agent
            state["preferred_model"] = pref_model
            _builtin_agent_ids = {"researcher", "coder", "document_agent", "ansa_agent"}
>>>>>>> origin/main
            if pref_agent and pref_agent not in _builtin_agent_ids and not pref_agent.startswith("wf_"):
                state["custom_agent_id"] = pref_agent
            state["mcp_user_id"] = (
                app.storage.user.get("mcp_user_id") or app.storage.user.get("username", "")
            )
            state["mcp_api_key"] = app.storage.user.get("mcp_api_key", "")
<<<<<<< HEAD
            # Resolve mcp_agent_id so stream_run can set the context var immediately.
            # For custom agents the definition's mcp_agent_id is authoritative; fall
            # back to the agent's own ID (slug) which is what most servers expect.
            if pref_agent and pref_agent not in _builtin_agent_ids and not pref_agent.startswith("wf_"):
                _mcp_agent_id = ""
                try:
                    from agents.agent_definition import agent_definition_manager
                    _defn = await agent_definition_manager.get(pref_agent)
                    if _defn:
                        _mcp_agent_id = _defn.mcp_agent_id or _defn.agent_id
                except Exception:
                    pass
                state["mcp_agent_id"] = _mcp_agent_id or pref_agent
=======
>>>>>>> origin/main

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
<<<<<<< HEAD
                            _show_exec_step(p, _nlabel)
=======
                            stream_lbl.text = f"▶ Running: {_nlabel}…"
>>>>>>> origin/main
                        elif _etype == "node_done":
                            _nlabel = _ev.get("label", "Step")
                            _ms     = _ev.get("latency_ms", 0)
                            _ntype  = _ev.get("node_type", "")
                            _out    = (_ev.get("output") or "").strip()
                            _icon   = _node_icons.get(_ntype, "circle")
                            _push_ev(p, _icon, f"✓ {_nlabel} ({_ms} ms)", "done")
<<<<<<< HEAD
                            _add_done_step(p, _icon, f"{_nlabel} ({_ms} ms)")
                            if _out and _ntype not in ("start", "end", "condition"):
                                _step_outputs.append(f"**{_nlabel}**\n{_out}")
                                full_response = "\n\n---\n\n".join(_step_outputs)
                                # Show pipeline/response separator on first output
                                try:
                                    if p.get("_pipeline_has_content") and p.get("_cur_sep"):
                                        p["_cur_sep"].set_visibility(True)
                                except Exception:
                                    pass
                                stream_lbl.text = full_response + " ▌"
                                _scroll_chat(p)
=======
                            if _out and _ntype not in ("start", "end", "condition"):
                                _step_outputs.append(f"**{_nlabel}**\n{_out}")
                                full_response = "\n\n---\n\n".join(_step_outputs)
                                stream_lbl.text = full_response + " ▌"
>>>>>>> origin/main
                        elif _etype == "node_error":
                            _push_ev(p, "error", f"✗ {_ev.get('label','node')}: {_ev.get('error','')[:80]}", "error")
                        elif _etype == "complete":
                            _final = (_ev.get("final_output") or "").strip()
                            if _final:
                                full_response = _final
                            elif _step_outputs:
                                full_response = "\n\n---\n\n".join(_step_outputs)
            else:
<<<<<<< HEAD
              import asyncio as _asyncio

              async def _tool_input_poll_loop():
                  try:
                      while True:
                          await _asyncio.sleep(0.15)
                          _check_tool_input()
                  except _asyncio.CancelledError:
                      pass

              _input_poll_ref[0] = _asyncio.create_task(_tool_input_poll_loop())
=======
>>>>>>> origin/main
              async for event in agent_graph.stream_run(state, p["_s"]["thread_id"]):
                etype = event.get("event", "")
                ename = event.get("name", "")

                if etype == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk")
                    if chunk and hasattr(chunk, "content") and chunk.content:
                        if not full_response:
<<<<<<< HEAD
                            # First token — hide thinking, show pipeline/response separator
=======
                            # First text — hide thinking dots
>>>>>>> origin/main
                            try:
                                p["_cur_thinking"].set_visibility(False)
                            except Exception:
                                pass
<<<<<<< HEAD
                            try:
                                if p.get("_pipeline_has_content") and p.get("_cur_sep"):
                                    p["_cur_sep"].set_visibility(True)
                            except Exception:
                                pass
                        full_response += chunk.content
                        stream_lbl.text = full_response + " ▌"
                        _scroll_chat(p)
                        _tok = max(p["_act"]["metrics"]["tokens"], len(full_response) // 4)
                        p["_act"]["metrics"]["tokens"] = _tok
                        p["metrics_lbl"].text = f"{_tok} tok"
                        # Live token counter inside the bubble header
                        try:
                            tb = p.get("_cur_tok_badge")
                            if tb:
                                _ctx_win = _model_ctx_window(p["_s"].get("model", ""))
                                _pct = min(int(_tok * 100 / _ctx_win), 100) if _ctx_win else 0
                                _ctx_k = f"{_ctx_win // 1024}K" if _ctx_win >= 1024 else str(_ctx_win)
                                tb.text = f"{_tok:,} tok · {_pct}% of {_ctx_k} ctx"
                                tb.set_visibility(True)
                        except Exception:
                            pass
=======
                        full_response += chunk.content
                        stream_lbl.text = full_response + " ▌"
                        p["_act"]["metrics"]["tokens"] = max(
                            p["_act"]["metrics"]["tokens"], len(full_response) // 4
                        )
                        p["metrics_lbl"].text = f"{p['_act']['metrics']['tokens']} tok"
>>>>>>> origin/main

                elif etype == "on_chain_start" and ename in _NODE_START:
                    ico, lbl, phase = _NODE_START[ename]
                    _push_ev(p, ico, lbl, "running")
                    _set_phase(p, phase, ename if phase == "running" else "")
<<<<<<< HEAD
                    _show_exec_step(p, lbl)   # ← live step indicator in bubble
                    _node_disp = {
                        "ansa_agent": "ANSA Engineer",
                        "animator_agent": "Animator Agent",
                        "cae_orchestrator": "CAE Orchestrator",
                    }
                    if ename in ("researcher", "coder", "document_agent", "custom_agent",
                                 "ansa_agent", "animator_agent", "cae_orchestrator"):
                        disp = _node_disp.get(ename, ename.replace("_", " ").title())
                        p["_s"]["agent_label"] = disp
                        if open_panels[active_idx[0]] is p:
                            active_agent_lbl.text = disp
                        # Show agent name in status bar segment
                        try:
                            p["_status_agent_lbl"].text = disp
                            p["_status_agent_seg"].set_visibility(True)
                        except Exception:
                            pass
                    # CAE orchestrator starting — inject plan card + polling timer
                    if ename == "cae_orchestrator":
                        _cae_session_id[0] = state.get("session_id") or p["_s"]["thread_id"]
                        _, _cae_plan_col_ref[0] = _cae_plan_card_start(p)

                        def _do_cae_poll(
                            sid=_cae_session_id, col=_cae_plan_col_ref, h=_cae_hash_ref
                        ) -> None:
                            import json as _json
                            cs = get_cae_state(sid[0])
                            if not cs:
                                return
                            try:
                                _h = _json.dumps(cs, default=str, sort_keys=True)
                                if _h == h[0]:
                                    return
                                h[0] = _h
                                if col[0]:
                                    _cae_plan_col_update(col[0], cs)
                            except Exception:
                                pass

                        _cae_timer_ref[0] = ui.timer(0.8, _do_cae_poll)

                elif etype == "on_custom_event":
                    # Live events from custom_agent_node via get_stream_writer()
                    _cdata = event.get("data") or {}
                    if isinstance(_cdata, dict):
                        _refs = p.get("_cur_active_node_refs")

                        if "_agent_status" in _cdata:
                            # Plain status string — update the running node card label
                            if _refs:
                                try:
                                    _refs["label"].text = _cdata["_agent_status"]
                                except Exception:
                                    pass

                        elif "_agent_thought" in _cdata:
                            # Model reasoning before a tool call (pre-<tool_use> text)
                            thought = str(_cdata["_agent_thought"])
                            p.setdefault("_live_thoughts", []).append(thought)
                            if _refs:
                                snippet = thought.replace("\n", " ")[:80]
                                try:
                                    _refs["label"].text = f"Reasoning: {snippet}…"
                                except Exception:
                                    pass

                        elif "_agent_tool_call" in _cdata:
                            # Tool is about to execute — show immediately in pipeline
                            call_str = str(_cdata["_agent_tool_call"])
                            tname = call_str.split("(")[0] if "(" in call_str else call_str[:40]
                            _push_ev(p, "terminal", f"Tool: {tname}", "running")
                            p["_act"]["metrics"]["tool_calls"] += 1
                            if _refs:
                                try:
                                    _refs["label"].text = f"Calling {tname}…"
                                except Exception:
                                    pass

                        elif "_agent_observation" in _cdata:
                            # Tool result arrived — mark done in pipeline and right panel
                            obs = _cdata["_agent_observation"]
                            call_str = str(obs.get("call", "tool"))
                            result_str = str(obs.get("result", ""))
                            first_line = result_str.split("\n")[0][:80]
                            tname = call_str.split("(")[0] if "(" in call_str else call_str[:40]
                            _push_ev(p, "check_circle", f"✓ {tname}: {first_line}", "done")
                            if _refs:
                                try:
                                    _refs["label"].text = f"✓ {tname} done"
                                except Exception:
                                    pass
                            if open_panels[active_idx[0]] is p:
                                _sync_right_panel()

                        elif "_agent_tokens" in _cdata:
                            # Accurate token count from Ollama's prompt_eval_count + eval_count
                            _tok_real = int(_cdata.get("_agent_tokens", 0))
                            if _tok_real > 0:
                                p["_act"]["metrics"]["tokens"] = max(
                                    p["_act"]["metrics"]["tokens"], _tok_real
                                )
                                try:
                                    p["metrics_lbl"].text = f"{_tok_real:,} tok"
                                except Exception:
                                    pass
                                try:
                                    tb = p.get("_cur_tok_badge")
                                    if tb:
                                        _ctx_win = _model_ctx_window(p["_s"].get("model", ""))
                                        _pct = min(int(_tok_real * 100 / _ctx_win), 100) if _ctx_win else 0
                                        _ctx_k = f"{_ctx_win // 1024}K" if _ctx_win >= 1024 else str(_ctx_win)
                                        tb.text = f"{_tok_real:,} tok · {_pct}% of {_ctx_k} ctx"
                                        tb.set_visibility(True)
                                except Exception:
                                    pass

                elif etype == "on_chain_end":
                    if ename in _NODE_END:
                        _ev_ico, _ev_lbl = _NODE_END[ename]
                        _push_ev(p, _ev_ico, _ev_lbl, "done")
=======
                    if ename in ("researcher", "coder", "document_agent", "custom_agent", "ansa_agent"):
                        disp = "ANSA Engineer" if ename == "ansa_agent" else ename.replace("_", " ").title()
                        p["_s"]["agent_label"] = disp
                        if open_panels[active_idx[0]] is p:
                            active_agent_lbl.text = disp

                elif etype == "on_chain_end":
                    if ename in _NODE_END:
                        _push_ev(p, *_NODE_END[ename], "done")
>>>>>>> origin/main
                    if ename == "memory_load":
                        out = event.get("data", {}).get("output", {})
                        if isinstance(out, dict):
                            ctx = out.get("memory_context", {})
                            sem  = ctx.get("semantic", [])
                            epi  = ctx.get("episodic", [])
                            conv = ctx.get("conversation", [])
<<<<<<< HEAD
                            n_mem = len(sem) + len(epi) + len(conv)
                            p["_act"]["memory"].update({
                                "retrieved": n_mem,
=======
                            p["_act"]["memory"].update({
                                "retrieved": len(sem) + len(epi) + len(conv),
>>>>>>> origin/main
                                "semantic":  len(sem),
                                "episodic":  len(epi),
                            })
                            if open_panels[active_idx[0]] is p:
                                _sync_right_panel()
<<<<<<< HEAD
                            mem_lbl = f"Memory loaded ({n_mem} items)" if n_mem else "Memory loaded"
                            _add_done_step(p, "psychology", mem_lbl)
                            # Memory pills — animated breakdown badges
                            if n_mem > 0:
                                try:
                                    pa = p.get("_cur_pipeline_area")
                                    if pa:
                                        with pa:
                                            with ui.row().classes("items-center gap-1 pb-1").style(
                                                "padding-left:20px;flex-wrap:wrap;"
                                            ):
                                                _pill_defs = [
                                                    (len(sem), "semantic", "psychology"),
                                                    (len(epi), "episodic", "history"),
                                                    (len(conv), "conv", "chat"),
                                                ]
                                                for _cnt, _kind, _ico in _pill_defs:
                                                    if _cnt > 0:
                                                        with ui.element("div").classes("mem-pill"):
                                                            ui.icon(_ico, size="0.6rem")
                                                            ui.label(
                                                                f"{_kind} ×{_cnt}"
                                                            ).style("font-size:.6rem;")
                                except Exception:
                                    pass
                    elif ename in ("planner", "researcher", "coder", "document_agent",
                                   "custom_agent", "ansa_agent", "animator_agent"):
                        _add_done_step(p, *_NODE_END[ename])
                        if ename == "custom_agent":
                            out = event.get("data", {}).get("output", {})
                            if isinstance(out, dict):
                                # agent_thoughts has real thoughts; fall back to the
                                # live thoughts accumulated via _agent_thought events.
                                thoughts = (
                                    out.get("agent_thoughts", [])
                                    or p.pop("_live_thoughts", [])
                                )
                                if thoughts:
                                    _render_thought_block(p, thoughts)
                        if ename == "ansa_agent":
                            out = event.get("data", {}).get("output", {})
                            if isinstance(out, dict):
                                tool_results = out.get("tool_results") or []
                                for tr in tool_results:
                                    call_str = tr.get("call", "tool")
                                    result_str = str(tr.get("result", ""))
                                    first_line = result_str.split("\n")[0][:80]
                                    _push_ev(p, "search", f"{call_str[:60]} → {first_line}", "done")
                                if tool_results:
                                    p["_act"]["metrics"]["tool_calls"] = len(tool_results)
                                    if open_panels[active_idx[0]] is p:
                                        _sync_right_panel()
                    elif ename == "cae_orchestrator":
                        # Stop polling and do a final render of the plan card
                        if _cae_timer_ref[0]:
                            _cae_timer_ref[0].cancel()
                            _cae_timer_ref[0] = None
                        cs = get_cae_state(_cae_session_id[0])
                        if cs and _cae_plan_col_ref[0]:
                            try:
                                _cae_plan_col_update(_cae_plan_col_ref[0], cs)
                            except Exception:
                                pass
                        _add_done_step(p, "account_tree", "CAE complete")
                    elif ename == "response_formatter":
=======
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
>>>>>>> origin/main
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
<<<<<<< HEAD
                    try:
                        p["_cur_thinking"].set_visibility(False)
                        p["_cur_exec_strip"].set_visibility(False)
=======
                    # Tool starting means agent is no longer just thinking
                    try:
                        p["_cur_thinking"].set_visibility(False)
>>>>>>> origin/main
                    except Exception:
                        pass

                elif etype == "on_tool_end":
<<<<<<< HEAD
                    _tname_done = event.get("name", "tool")
                    _push_ev(p, "check_circle", f"✓ {_tname_done}", "done")
                    _tool_done_card(p, _tname_done)
=======
                    _push_ev(p, "check", f"Done: {event.get('name', 'tool')}", "done")
>>>>>>> origin/main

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
<<<<<<< HEAD
                    _scroll_chat(p)
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
            _scroll_chat(p)
=======
>>>>>>> origin/main

            elapsed = int((time.time() - p["_s"]["start_ts"]) * 1000)
            p["_act"]["metrics"].update({
                "latency_ms": elapsed,
                "tokens":     max(p["_act"]["metrics"]["tokens"], len(final_text) // 4),
            })
<<<<<<< HEAD
            # Token badge is only updated live during on_chat_model_stream (LangChain
            # streaming path).  For the direct-Ollama path (custom_agent XML tool calls,
            # qwen3:8b) no stream events fire, so show the final estimate here instead.
            try:
                tb = p.get("_cur_tok_badge")
                if tb:
                    _final_tok = p["_act"]["metrics"]["tokens"]
                    _ctx_win = _model_ctx_window(p["_s"].get("model", ""))
                    _pct = min(int(_final_tok * 100 / _ctx_win), 100) if _ctx_win else 0
                    _ctx_k = f"{_ctx_win // 1024}K" if _ctx_win >= 1024 else str(_ctx_win)
                    tb.text = f"{_final_tok:,} tok · {_pct}% of {_ctx_k} ctx"
                    tb.set_visibility(True)
            except Exception:
                pass
=======
>>>>>>> origin/main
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

<<<<<<< HEAD
        except asyncio.CancelledError:
            try:
                _agent_bubble_finish(msg_card, stream_lbl, "_Stopped by user._")
                _set_phase(p, "idle")
                _push_ev(p, "stop_circle", "Stopped", "idle")
            except Exception:
                pass
            raise
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
            # Cancel tool-input poll timer and any dangling pending request
            if _input_poll_ref[0]:
                try:
                    _input_poll_ref[0].cancel()
                except Exception:
                    pass
                _input_poll_ref[0] = None
            if _input_form_ref[0]:
                try:
                    _input_form_ref[0].delete()
                except Exception:
                    pass
                _input_form_ref[0] = None
            try:
                from agents.tool_input import tool_input_broker
                tool_input_broker.cancel(p["_s"]["thread_id"])
            except Exception:
                pass

            # Cancel CAE polling timer on any exit path
            if _cae_timer_ref[0]:
                try:
                    _cae_timer_ref[0].cancel()
                except Exception:
                    pass
                _cae_timer_ref[0] = None
            # Cancel live node-latency timer
            try:
                nt = p.get("_cur_node_timer")
                if nt:
                    nt.cancel()
                    p["_cur_node_timer"] = None
            except Exception:
                pass
            # Cancel any leftover tool-latency timers
            try:
                for _tt in list(p.get("_cur_tool_timers", {}).values()):
                    try:
                        _tt.cancel()
                    except Exception:
                        pass
                p["_cur_tool_timers"] = {}
            except Exception:
                pass
            # Hide stop button, clear task ref
            p["_s"]["_task"] = None
            try:
                p["stop_btn"].set_visibility(False)
            except Exception:
                pass
=======
>>>>>>> origin/main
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
