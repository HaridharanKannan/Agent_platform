"""
Infrastructure Monitoring Dashboard
=====================================
Full-featured monitoring UI with live hardware metrics, GPU explorer,
agent / MCP / LLM performance analytics, alert management, and data export.
"""

from __future__ import annotations

import asyncio
from datetime import datetime

from nicegui import ui, app


# ── Auth helper ───────────────────────────────────────────────────────────────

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
# ── Shared dark-theme CSS (injected once) ────────────────────────────────────

_DARK_CSS = """<style>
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
.q-card{background:#0f1624!important;color:#e2e8f0!important;border:1px solid #1e293b!important;border-radius:12px!important;}
.q-tabs{background:transparent!important;border-bottom:1px solid #1e293b!important;}
.q-tab{color:#94a3b8!important;font-size:.72rem!important;text-transform:uppercase!important;letter-spacing:.06em!important;}
.q-tab--active{color:#60a5fa!important;}
.q-tabs__slider{background:linear-gradient(90deg,#3b82f6,#8b5cf6)!important;height:2px!important;}
.q-tab-panel,.q-tab-panels{background:transparent!important;}
.q-table{background:#0d1117!important;border-radius:10px!important;overflow:hidden!important;}
.q-table thead th{background:#111827!important;color:#94a3b8!important;font-size:.68rem!important;text-transform:uppercase!important;letter-spacing:.06em!important;border-color:#1e293b!important;}
.q-table tbody td{color:#e2e8f0!important;border-color:#1a2035!important;font-size:.78rem!important;}
.q-table tbody tr:hover td{background:#1a2035!important;}
.q-field__control{background:#131d2e!important;border-radius:8px!important;}
.q-field__native,.q-field__input{color:#e2e8f0!important;}
.q-field__label{color:#94a3b8!important;}
.q-field--outlined .q-field__control:before{border-color:#243044!important;}
.q-field--focused .q-field__control:before{border-color:#3b82f6!important;}
.q-menu{background:#131d2e!important;border:1px solid #243044!important;border-radius:10px!important;}
.q-item{color:#e2e8f0!important;}
.q-item:hover{background:#1e2d47!important;}
.q-notification{background:#1a2035!important;color:#e2e8f0!important;border-left:3px solid #3b82f6!important;}
.q-dialog__inner>div{background:#0f1624!important;border:1px solid #243044!important;border-radius:14px!important;}
.q-separator{background:#1e293b!important;}
.q-header{border-bottom:1px solid rgba(59,130,246,.15)!important;}

.mon-card{background:#0f1624!important;border:1px solid #1e293b!important;border-radius:12px!important;padding:18px 20px;}
.mon-card:hover{border-color:#3b82f6!important;box-shadow:0 0 20px rgba(59,130,246,.1)!important;transition:all .2s;}
.nav-active{background:rgba(59,130,246,.18)!important;border:1px solid rgba(59,130,246,.35)!important;border-radius:7px!important;color:#60a5fa!important;}
.prog-track{height:6px;background:#1e293b;border-radius:3px;overflow:hidden;}
.prog-fill{height:100%;border-radius:3px;transition:width .8s cubic-bezier(.23,1,.32,1);}
.dot-online{width:8px;height:8px;border-radius:50%;background:#10b981;display:inline-block;animation:pulseGreen 2s infinite;}
.dot-warn{width:8px;height:8px;border-radius:50%;background:#f59e0b;display:inline-block;}
.dot-crit{width:8px;height:8px;border-radius:50%;background:#ef4444;display:inline-block;animation:pulseCrit 1s infinite;}
@keyframes pulseGreen{0%{box-shadow:0 0 0 0 rgba(16,185,129,.5)}70%{box-shadow:0 0 0 8px rgba(16,185,129,0)}100%{box-shadow:0 0 0 0 rgba(16,185,129,0)}}
@keyframes pulseCrit{0%{box-shadow:0 0 0 0 rgba(239,68,68,.6)}70%{box-shadow:0 0 0 8px rgba(239,68,68,0)}100%{box-shadow:0 0 0 0 rgba(239,68,68,0)}}

.metric-val{font-size:1.8rem;font-weight:800;line-height:1;letter-spacing:-.03em;}
.metric-lbl{font-size:.65rem;font-weight:600;color:#475569;text-transform:uppercase;letter-spacing:.08em;}
.section-hdr{font-size:.85rem;font-weight:700;color:#e2e8f0;margin-bottom:12px;}
.chip-blue{padding:2px 8px;border-radius:5px;font-size:.62rem;font-weight:700;background:#1e3a5f;color:#60a5fa;border:1px solid #1d4ed8;}
.chip-green{padding:2px 8px;border-radius:5px;font-size:.62rem;font-weight:700;background:#0d2a1a;color:#34d399;border:1px solid #047857;}
.chip-red{padding:2px 8px;border-radius:5px;font-size:.62rem;font-weight:700;background:#2d1a1a;color:#f87171;border:1px solid #b91c1c;}
.chip-orange{padding:2px 8px;border-radius:5px;font-size:.62rem;font-weight:700;background:#2d1f0a;color:#fbbf24;border:1px solid #b45309;}
.chip-gray{padding:2px 8px;border-radius:5px;font-size:.62rem;font-weight:700;background:#1a2035;color:#94a3b8;border:1px solid #243044;}
</style>"""


# ── ECharts helpers ──────────────────────────────────────────────────────────

def _sparkline_opts(tss: list, vals: list, color: str = "#3b82f6",
                    fill: bool = True, unit: str = "") -> dict:
    return {
        "animation": False,
        "tooltip": {"trigger": "axis", "formatter": f"{{b}}<br/>{{c}}{unit}",
                    "backgroundColor": "#131d2e", "borderColor": "#243044",
                    "textStyle": {"color": "#e2e8f0", "fontSize": 11}},
        "grid": {"left": "48px", "right": "6px", "top": "8px", "bottom": "22px"},
        "xAxis": {"type": "category", "data": tss,
                  "axisLine": {"lineStyle": {"color": "#1e293b"}},
                  "axisTick": {"show": False},
                  "axisLabel": {"color": "#475569", "fontSize": 9,
                                "interval": max(0, len(tss) // 5 - 1)}},
        "yAxis": {"type": "value",
                  "axisLine": {"show": False}, "axisTick": {"show": False},
                  "axisLabel": {"color": "#475569", "fontSize": 9},
                  "splitLine": {"lineStyle": {"color": "#1e293b"}}},
        "series": [{
            "type": "line", "data": vals, "smooth": True,
            "lineStyle": {"color": color, "width": 2},
            "itemStyle": {"color": color},
            "symbol": "none",
            "areaStyle": {"color": {"type": "linear", "x": 0, "y": 0, "x2": 0, "y2": 1,
                                    "colorStops": [{"offset": 0, "color": f"{color}33"},
                                                   {"offset": 1, "color": f"{color}00"}]}
                         } if fill else None,
        }],
    }


def _bar_opts(labels: list, vals: list, color: str = "#3b82f6") -> dict:
    return {
        "animation": False,
        "tooltip": {"trigger": "axis", "backgroundColor": "#131d2e",
                    "borderColor": "#243044", "textStyle": {"color": "#e2e8f0", "fontSize": 11}},
        "grid": {"left": "120px", "right": "20px", "top": "8px", "bottom": "22px"},
        "xAxis": {"type": "value",
                  "axisLine": {"show": False}, "axisTick": {"show": False},
                  "axisLabel": {"color": "#475569", "fontSize": 9},
                  "splitLine": {"lineStyle": {"color": "#1e293b"}}},
        "yAxis": {"type": "category", "data": labels,
                  "axisLine": {"lineStyle": {"color": "#1e293b"}},
                  "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
        "series": [{"type": "bar", "data": vals,
                    "itemStyle": {"color": color, "borderRadius": [0, 4, 4, 0]}}],
    }


def _gauge_svg(pct: float, color: str, size: int = 64, label: str = "") -> str:
    r = 24
    circ = 2 * 3.14159 * r
    fill = circ * min(pct / 100, 1)
    empty = circ - fill
    return f"""<svg width="{size}" height="{size}" viewBox="0 0 60 60">
      <circle cx="30" cy="30" r="{r}" fill="none" stroke="#1e293b" stroke-width="6"/>
      <circle cx="30" cy="30" r="{r}" fill="none" stroke="{color}" stroke-width="6"
              stroke-dasharray="{fill:.1f} {empty:.1f}" stroke-linecap="round"
              transform="rotate(-90 30 30)"
              style="transition:stroke-dasharray .8s cubic-bezier(.23,1,.32,1)"/>
      <text x="30" y="33" text-anchor="middle" fill="{color}"
            font-size="11" font-weight="700" font-family="monospace">{pct:.0f}%</text>
    </svg>"""


def _color_for_pct(pct: float) -> str:
    if pct >= 90: return "#ef4444"
    if pct >= 75: return "#f59e0b"
    return "#10b981"


def _progress_bar(pct: float, color: str = "#3b82f6") -> None:
    with ui.element("div").classes("prog-track w-full"):
        ui.element("div").classes("prog-fill").style(
            f"width:{min(pct,100):.1f}%;background:{color};"
        )


# ── Navigation bar (shared across all pages) ─────────────────────────────────

def _nav_bar(current: str = "monitoring"):
    from ui.dashboard import nav_bar
    nav_bar(current)


# ── Reusable mini-card ───────────────────────────────────────────────────────

def _kpi(label: str, value: str, unit: str = "", color: str = "#60a5fa",
         icon: str = "speed") -> None:
    with ui.element("div").classes("mon-card").style("flex:1;min-width:140px;"):
        with ui.row().classes("items-center gap-2 mb-2"):
            ui.icon(icon, size="1rem").style(f"color:{color};")
            ui.label(label).classes("metric-lbl")
        ui.label(value + unit).style(
            f"font-size:1.6rem;font-weight:800;color:{color};line-height:1;"
        )


# ── Overview panel ────────────────────────────────────────────────────────────

def _overview_panel() -> None:
    from monitoring.collector import metrics_collector

    hw = metrics_collector.get_current()
    cpu = hw.get("cpu", {})
    ram = hw.get("ram", {})
    disk = hw.get("disk", {})
    net = hw.get("network", {})
    gpus = hw.get("gpu", [])

    # ── KPI row ─────────────────────────────────────────────────────────
    with ui.row().classes("w-full gap-3 flex-wrap mb-4"):
        _kpi("CPU Usage", f"{cpu.get('usage_percent', 0):.1f}", "%",
             _color_for_pct(cpu.get("usage_percent", 0)), "speed")
        _kpi("RAM Usage", f"{ram.get('percent', 0):.1f}", "%",
             _color_for_pct(ram.get("percent", 0)), "memory")
        max_disk = max((p.get("percent", 0) for p in disk.get("partitions", [])), default=0)
        _kpi("Disk Usage", f"{max_disk:.1f}", "%",
             _color_for_pct(max_disk), "storage")
        _kpi("Upload", f"{net.get('upload_mbps', 0):.2f}", " Mbps",
             "#22d3ee", "upload")
        _kpi("Download", f"{net.get('download_mbps', 0):.2f}", " Mbps",
             "#a78bfa", "download")
        if gpus:
            g = gpus[0]
            _kpi("GPU VRAM", f"{g.get('vram_percent', 0):.1f}", "%",
                 _color_for_pct(g.get("vram_percent", 0)), "memory")
            _kpi("GPU Temp", f"{g.get('temperature_celsius', 0):.0f}", "°C",
                 _color_for_pct(g.get("temperature_celsius", 0) / 100 * 100), "thermostat")

    # ── Gauges row ───────────────────────────────────────────────────────
    with ui.row().classes("w-full gap-4 flex-wrap mb-4"):

        with ui.element("div").classes("mon-card").style("flex:1;min-width:200px;"):
            ui.label("System Gauges").classes("section-hdr")
            with ui.row().classes("justify-around items-center"):
                for lbl, pct, col in [
                    ("CPU", cpu.get("usage_percent", 0), "#60a5fa"),
                    ("RAM", ram.get("percent", 0), "#a78bfa"),
                    ("DISK", max_disk, "#34d399"),
                ]:
                    with ui.column().classes("items-center gap-1"):
                        ui.html(_gauge_svg(pct, col, 72))
                        ui.label(lbl).style(f"font-size:.6rem;font-weight:700;color:{col};letter-spacing:.1em;")

        with ui.element("div").classes("mon-card").style("flex:1;min-width:200px;"):
            ui.label("CPU Trend (last 10 min)").classes("section-hdr")
            cpu_chart = ui.echart({}).style("height:100px;")
            _refresh_sparkline_on_load(cpu_chart, "cpu.usage_percent", "#60a5fa", unit="%")

        with ui.element("div").classes("mon-card").style("flex:1;min-width:200px;"):
            ui.label("RAM Trend (last 10 min)").classes("section-hdr")
            ram_chart = ui.echart({}).style("height:100px;")
            _refresh_sparkline_on_load(ram_chart, "ram.percent", "#a78bfa", unit="%")

    # ── Platform stats ────────────────────────────────────────────────────
    async def _load_platform():
        from monitoring.tracker import agent_tracker, mcp_tracker, llm_tracker
        from monitoring.alerting import alert_manager
        a = (await agent_tracker.get_stats(24)).get("summary", {})
        m = (await mcp_tracker.get_stats(24)).get("summary", {})
        l = (await llm_tracker.get_stats(24)).get("summary", {})
        alerts = await alert_manager.get_active_count()
        return a, m, l, alerts

    async def _render_platform():
        a, m, l, alerts = await _load_platform()
        platform_container.clear()
        with platform_container:
            with ui.row().classes("w-full gap-3 flex-wrap"):
                _kpi("Agent Runs (24h)", str(a.get("total", 0)), "", "#22d3ee", "smart_toy")
                _kpi("Agent Errors", str(a.get("errors", 0)), "",
                     "#ef4444" if (a.get("errors") or 0) > 0 else "#34d399", "error")
                _kpi("Avg Agent Time", f"{(a.get('avg_ms') or 0)/1000:.1f}", "s", "#a78bfa", "timer")
                _kpi("MCP Calls (24h)", str(m.get("total", 0)), "", "#f59e0b", "electrical_services")
                _kpi("MCP Avg Latency", f"{m.get('avg_ms') or 0:.0f}", "ms", "#fbbf24", "timer")
                _kpi("LLM Requests (24h)", str(l.get("total_requests", 0)), "", "#60a5fa", "model_training")
                _kpi("Avg LLM Time", f"{(l.get('avg_response_ms') or 0)/1000:.1f}", "s", "#a78bfa", "hourglass_empty")
                _kpi("Active Alerts", str(alerts), "",
                     "#ef4444" if alerts > 0 else "#34d399", "notifications")

    platform_container = ui.row().classes("w-full gap-3 flex-wrap")
    ui.timer(10, _render_platform)
    asyncio.ensure_future(_render_platform())


def _refresh_sparkline_on_load(chart, key: str, color: str, unit: str = "") -> None:
    from monitoring.collector import metrics_collector

    async def _update():
        tss, vals = metrics_collector.get_sparkline(key, 120)
        chart.options.clear()
        chart.options.update(_sparkline_opts(tss, vals, color, unit=unit))
        chart.update()

    ui.timer(5, _update)
    asyncio.ensure_future(_update())


# ── GPU panel ────────────────────────────────────────────────────────────────

def _gpu_panel() -> None:
    from monitoring.collector import metrics_collector

    hw = metrics_collector.get_current()
    gpus = hw.get("gpu", [])

    if not gpus:
        with ui.element("div").classes("mon-card").style("text-align:center;padding:40px;"):
            ui.icon("memory", size="3rem").style("color:#243044;")
            ui.label("No GPU detected").style("font-size:1rem;color:#475569;margin-top:12px;")
            ui.label("Install nvidia-ml-py for NVIDIA, or rocm-smi for AMD GPU monitoring.").style(
                "font-size:.78rem;color:#475569;margin-top:6px;"
            )
        return

    gpu_cards_col = ui.column().classes("w-full gap-4")

    async def _refresh_gpu():
        hw2 = metrics_collector.get_current()
        gpus2 = hw2.get("gpu", [])
        gpu_cards_col.clear()
        with gpu_cards_col:
            for g in gpus2:
                _render_gpu_card(g)

    with gpu_cards_col:
        for g in gpus:
            _render_gpu_card(g)

    ui.timer(5, _refresh_gpu)

    # Trend charts
    if gpus:
        ui.separator().style("margin:12px 0;background:#1e293b;")
        ui.label("GPU Trends").classes("section-hdr")
        with ui.row().classes("w-full gap-4 flex-wrap"):
            for metric_key, label, color in [
                ("gpu.0.vram_percent",  "VRAM %",           "#8b5cf6"),
                ("gpu.0.utilization",   "GPU Utilization %", "#3b82f6"),
                ("gpu.0.temperature",   "Temperature °C",    "#ef4444"),
                ("gpu.0.power_watts",   "Power (W)",         "#f59e0b"),
            ]:
                with ui.element("div").classes("mon-card").style("flex:1;min-width:220px;"):
                    ui.label(label).classes("section-hdr")
                    c = ui.echart({}).style("height:120px;")
                    _refresh_sparkline_on_load(c, metric_key, color)

    # GPU process table
    ui.separator().style("margin:12px 0;background:#1e293b;")
    ui.label("GPU Process Explorer").classes("section-hdr")
    proc_container = ui.element("div").classes("w-full")

    async def _refresh_procs():
        from monitoring.service import monitoring_service
        rows = await monitoring_service.get_gpu_process_table()
        proc_container.clear()
        with proc_container:
            if not rows:
                ui.label("No GPU processes detected.").style("font-size:.78rem;color:#475569;")
            else:
                cols = [
                    {"name": "gpu_name",       "label": "GPU",            "field": "gpu_name",       "sortable": True},
                    {"name": "pid",            "label": "PID",            "field": "pid",            "sortable": True},
                    {"name": "process_name",   "label": "Process",        "field": "process_name",   "sortable": True},
                    {"name": "gpu_memory_mb",  "label": "VRAM (MB)",      "field": "gpu_memory_mb",  "sortable": True},
                ]
                ui.table(columns=cols, rows=rows, row_key="pid").classes("w-full").props(
                    "dense flat bordered dark"
                ).style("background:#0d1117;border-radius:10px;")

    ui.timer(5, _refresh_procs)
    asyncio.ensure_future(_refresh_procs())


def _render_gpu_card(g: dict) -> None:
    vram_pct = g.get("vram_percent", 0)
    util_pct = g.get("gpu_utilization_percent", 0)
    temp = g.get("temperature_celsius", 0)
    power = g.get("power_draw_watts", 0)
    vendor_colors = {"NVIDIA": "#76b900", "AMD": "#ed1c24", "Intel": "#0071c5"}
    vc = vendor_colors.get(g.get("vendor", ""), "#60a5fa")

    with ui.element("div").classes("mon-card"):
        with ui.row().classes("items-center gap-3 mb-4"):
            ui.icon("memory", size="1.2rem").style(f"color:{vc};")
            ui.label(g.get("gpu_name", "GPU")).style(
                f"font-size:.95rem;font-weight:700;color:#e2e8f0;"
            )
            ui.element("div").classes("chip-gray" if not g.get("vendor") else "").style(
                f"padding:2px 8px;border-radius:5px;font-size:.62rem;font-weight:700;"
                f"background:#0d1117;color:{vc};border:1px solid {vc}44;"
            ).text = g.get("vendor", "GPU")
            ui.element("div").style("margin-left:auto;")
            ui.element("span").classes("dot-online")

        with ui.row().classes("w-full gap-6 flex-wrap"):
            # Gauges
            with ui.column().classes("items-center gap-1"):
                ui.html(_gauge_svg(vram_pct, _color_for_pct(vram_pct), 72))
                ui.label("VRAM").style(f"font-size:.62rem;font-weight:700;color:{_color_for_pct(vram_pct)};letter-spacing:.08em;")
                ui.label(f"{g.get('vram_used_mb',0):.0f} / {g.get('vram_total_mb',0):.0f} MB").style(
                    "font-size:.62rem;color:#475569;"
                )
            with ui.column().classes("items-center gap-1"):
                ui.html(_gauge_svg(util_pct, "#3b82f6", 72))
                ui.label("UTIL").style("font-size:.62rem;font-weight:700;color:#3b82f6;letter-spacing:.08em;")
            with ui.column().classes("items-center gap-1"):
                tc = "#ef4444" if temp > 80 else "#f59e0b" if temp > 65 else "#10b981"
                ui.html(_gauge_svg(min(temp / 100 * 100, 100), tc, 72, f"{temp:.0f}°"))
                ui.label("TEMP").style(f"font-size:.62rem;font-weight:700;color:{tc};letter-spacing:.08em;")

            # Stats column
            with ui.column().classes("gap-2 flex-1"):
                for lbl, val, unit in [
                    ("Power Draw", f"{power:.1f}", "W"),
                    ("Fan Speed", f"{g.get('fan_speed_percent', 0):.0f}", "%"),
                    ("VRAM Free", f"{g.get('vram_free_mb', 0):.0f}", "MB"),
                    ("Processes", str(len(g.get("active_processes", []))), ""),
                ]:
                    with ui.row().classes("items-center"):
                        ui.label(lbl).style("font-size:.72rem;color:#475569;width:90px;flex-shrink:0;")
                        ui.label(val + unit).style("font-size:.78rem;font-weight:700;color:#e2e8f0;")


# ── CPU & RAM panel ──────────────────────────────────────────────────────────

def _cpu_ram_panel() -> None:
    from monitoring.collector import metrics_collector

    hw = metrics_collector.get_current()
    cpu = hw.get("cpu", {})
    ram = hw.get("ram", {})

    with ui.row().classes("w-full gap-4 flex-wrap mb-4"):
        # CPU stats card
        with ui.element("div").classes("mon-card").style("flex:1;min-width:200px;"):
            ui.label("CPU Details").classes("section-hdr")
            for lbl, val in [
                ("Usage", f"{cpu.get('usage_percent', 0):.1f}%"),
                ("Temperature", f"{cpu.get('temperature_celsius', 0):.1f}°C"),
                ("Frequency", f"{cpu.get('frequency_mhz', 0):.0f} MHz"),
                ("Physical Cores", str(cpu.get("physical_cores", 0))),
                ("Logical Cores", str(cpu.get("logical_cores", 0))),
            ]:
                with ui.row().classes("items-center justify-between mb-1"):
                    ui.label(lbl).style("font-size:.72rem;color:#475569;")
                    ui.label(val).style("font-size:.78rem;font-weight:700;color:#e2e8f0;")

        # RAM stats card
        with ui.element("div").classes("mon-card").style("flex:1;min-width:200px;"):
            ui.label("Memory Details").classes("section-hdr")
            for lbl, val in [
                ("Usage", f"{ram.get('percent', 0):.1f}%"),
                ("Used", f"{ram.get('used_gb', 0):.2f} GB"),
                ("Available", f"{ram.get('available_gb', 0):.2f} GB"),
                ("Total", f"{ram.get('total_gb', 0):.2f} GB"),
                ("Swap Used", f"{ram.get('swap_used_gb', 0):.2f} GB"),
                ("Swap Total", f"{ram.get('swap_total_gb', 0):.2f} GB"),
            ]:
                with ui.row().classes("items-center justify-between mb-1"):
                    ui.label(lbl).style("font-size:.72rem;color:#475569;")
                    ui.label(val).style("font-size:.78rem;font-weight:700;color:#e2e8f0;")

    # Per-core bars
    with ui.element("div").classes("mon-card w-full mb-4"):
        core_lbl = ui.label("Per-Core CPU Utilization").classes("section-hdr")
        core_container = ui.column().classes("w-full gap-1")

    async def _refresh_cores():
        hw2 = metrics_collector.get_current()
        per_core = hw2.get("cpu", {}).get("per_core_percent", [])
        core_container.clear()
        with core_container:
            for idx, pct in enumerate(per_core):
                col = _color_for_pct(pct)
                with ui.row().classes("w-full items-center gap-2"):
                    ui.label(f"Core {idx:02d}").style(
                        "font-size:.65rem;color:#475569;width:50px;flex-shrink:0;"
                    )
                    with ui.element("div").classes("flex-1 prog-track"):
                        ui.element("div").classes("prog-fill").style(
                            f"width:{pct:.1f}%;background:{col};"
                        )
                    ui.label(f"{pct:.1f}%").style(
                        f"font-size:.65rem;font-weight:700;color:{col};width:40px;text-align:right;"
                    )

    ui.timer(5, _refresh_cores)
    asyncio.ensure_future(_refresh_cores())

    # Trend charts
    with ui.row().classes("w-full gap-4 flex-wrap"):
        for key, lbl, col in [
            ("cpu.usage_percent",     "CPU Usage %",      "#60a5fa"),
            ("cpu.temperature_celsius","CPU Temperature °C","#ef4444"),
            ("ram.percent",           "RAM Usage %",      "#a78bfa"),
            ("ram.used_gb",           "RAM Used (GB)",    "#8b5cf6"),
        ]:
            with ui.element("div").classes("mon-card").style("flex:1;min-width:220px;"):
                ui.label(lbl).classes("section-hdr")
                c = ui.echart({}).style("height:120px;")
                _refresh_sparkline_on_load(c, key, col)


# ── Storage & Network panel ──────────────────────────────────────────────────

def _storage_network_panel() -> None:
    from monitoring.collector import metrics_collector

    hw = metrics_collector.get_current()
    disk = hw.get("disk", {})
    net = hw.get("network", {})

    with ui.row().classes("w-full gap-4 flex-wrap mb-4"):
        # Network stats
        with ui.element("div").classes("mon-card").style("flex:1;min-width:200px;"):
            ui.label("Network").classes("section-hdr")
            for lbl, val in [
                ("Upload",       f"{net.get('upload_mbps', 0):.3f} Mbps"),
                ("Download",     f"{net.get('download_mbps', 0):.3f} Mbps"),
                ("Connections",  str(net.get("active_connections", 0))),
                ("Sent Total",   f"{net.get('bytes_sent_total', 0) / 1e9:.2f} GB"),
                ("Recv Total",   f"{net.get('bytes_recv_total', 0) / 1e9:.2f} GB"),
            ]:
                with ui.row().classes("items-center justify-between mb-1"):
                    ui.label(lbl).style("font-size:.72rem;color:#475569;")
                    ui.label(val).style("font-size:.78rem;font-weight:700;color:#e2e8f0;")

        # Disk I/O stats
        with ui.element("div").classes("mon-card").style("flex:1;min-width:200px;"):
            ui.label("Disk I/O").classes("section-hdr")
            for lbl, val in [
                ("Read",  f"{disk.get('read_mb_s', 0):.3f} MB/s"),
                ("Write", f"{disk.get('write_mb_s', 0):.3f} MB/s"),
            ]:
                with ui.row().classes("items-center justify-between mb-2"):
                    ui.label(lbl).style("font-size:.72rem;color:#475569;")
                    ui.label(val).style("font-size:.78rem;font-weight:700;color:#e2e8f0;")

    # Disk partition table
    with ui.element("div").classes("mon-card w-full mb-4"):
        ui.label("Disk Partitions").classes("section-hdr")
        part_container = ui.column().classes("w-full gap-2")

    async def _refresh_partitions():
        from monitoring.service import monitoring_service
        parts = await monitoring_service.get_disk_table()
        part_container.clear()
        with part_container:
            for p in parts:
                pct = p.get("percent", 0)
                col = _color_for_pct(pct)
                with ui.row().classes("w-full items-center gap-3"):
                    ui.label(p.get("mountpoint", "")).style(
                        "font-size:.72rem;font-weight:600;color:#e2e8f0;width:100px;flex-shrink:0;"
                    )
                    ui.label(p.get("device", "")).style(
                        "font-size:.65rem;color:#475569;width:120px;flex-shrink:0;"
                    )
                    with ui.element("div").classes("flex-1 prog-track"):
                        ui.element("div").classes("prog-fill").style(
                            f"width:{pct:.1f}%;background:{col};"
                        )
                    ui.label(f"{pct:.1f}%").style(
                        f"font-size:.72rem;font-weight:700;color:{col};width:40px;"
                    )
                    ui.label(f"{p.get('used_gb',0):.1f} / {p.get('total_gb',0):.1f} GB").style(
                        "font-size:.65rem;color:#475569;width:120px;"
                    )

    asyncio.ensure_future(_refresh_partitions())

    # Trend charts
    with ui.row().classes("w-full gap-4 flex-wrap"):
        for key, lbl, col in [
            ("network.upload_mbps",   "Upload (Mbps)",   "#22d3ee"),
            ("network.download_mbps", "Download (Mbps)", "#a78bfa"),
            ("disk.read_mb_s",        "Disk Read MB/s",  "#34d399"),
            ("disk.write_mb_s",       "Disk Write MB/s", "#f59e0b"),
        ]:
            with ui.element("div").classes("mon-card").style("flex:1;min-width:220px;"):
                ui.label(lbl).classes("section-hdr")
                c = ui.echart({}).style("height:120px;")
                _refresh_sparkline_on_load(c, key, col)


# ── Agent Performance panel ──────────────────────────────────────────────────

def _agents_panel(hours_ref: list) -> None:
    container = ui.column().classes("w-full gap-4")

    async def _refresh():
        from monitoring.tracker import agent_tracker
        h = hours_ref[0]
        data = await agent_tracker.get_stats(hours=h)
        trend = await agent_tracker.get_hourly_trend(hours=h)
        summary = data.get("summary", {})
        by_agent = data.get("by_agent", [])
        recent = data.get("recent", [])

        container.clear()
        with container:
            # Summary KPIs
            with ui.row().classes("w-full gap-3 flex-wrap mb-2"):
                total = summary.get("total") or 0
                success = summary.get("success") or 0
                errors = summary.get("errors") or 0
                succ_rate = round(success / total * 100, 1) if total else 0
                _kpi("Total Runs", str(total), "", "#60a5fa", "smart_toy")
                _kpi("Success Rate", f"{succ_rate}", "%",
                     "#34d399" if succ_rate >= 90 else "#f59e0b" if succ_rate >= 70 else "#ef4444", "check_circle")
                _kpi("Errors", str(errors), "",
                     "#ef4444" if errors > 0 else "#34d399", "error")
                _kpi("Avg Duration", f"{(summary.get('avg_ms') or 0)/1000:.1f}", "s", "#a78bfa", "timer")
                _kpi("Max Duration", f"{(summary.get('max_ms') or 0)/1000:.1f}", "s", "#f59e0b", "hourglass_full")
                _kpi("Input Tokens", f"{(summary.get('total_tokens_in') or 0):,}", "", "#22d3ee", "token")
                _kpi("Output Tokens", f"{(summary.get('total_tokens_out') or 0):,}", "", "#a78bfa", "token")

            with ui.row().classes("w-full gap-4 flex-wrap"):
                # By-agent breakdown
                if by_agent:
                    with ui.element("div").classes("mon-card").style("flex:1;min-width:260px;"):
                        ui.label("Agent Breakdown").classes("section-hdr")
                        names = [a["agent_name"] for a in by_agent[:10]]
                        calls = [a["runs"] for a in by_agent[:10]]
                        c = ui.echart(_bar_opts(names, calls, "#3b82f6")).style("height:200px;")

                # Hourly trend
                if trend:
                    with ui.element("div").classes("mon-card").style("flex:1;min-width:260px;"):
                        ui.label(f"Hourly Trend ({h}h)").classes("section-hdr")
                        tss = [r["hour"][-5:] for r in trend]
                        runs = [r["runs"] for r in trend]
                        successes = [r["success"] for r in trend]
                        c2 = ui.echart({
                            "animation": False,
                            "tooltip": {"trigger": "axis"},
                            "grid": {"left": "40px", "right": "10px", "top": "10px", "bottom": "22px"},
                            "xAxis": {"type": "category", "data": tss,
                                      "axisLabel": {"color": "#475569", "fontSize": 9}},
                            "yAxis": {"type": "value",
                                      "axisLabel": {"color": "#475569", "fontSize": 9},
                                      "splitLine": {"lineStyle": {"color": "#1e293b"}}},
                            "series": [
                                {"name": "Total", "type": "bar", "data": runs,
                                 "itemStyle": {"color": "#3b82f6"}},
                                {"name": "Success", "type": "bar", "data": successes,
                                 "itemStyle": {"color": "#10b981"}},
                            ],
                            "legend": {"textStyle": {"color": "#94a3b8"}, "top": "0"},
                        }).style("height:200px;")

            # Recent executions table
            if recent:
                with ui.element("div").classes("mon-card w-full"):
                    ui.label("Recent Executions").classes("section-hdr")
                    table_rows = []
                    for r in recent[:30]:
                        status_chip = (
                            '<span class="chip-green">success</span>' if r.get("status") == "success"
                            else '<span class="chip-red">error</span>' if r.get("status") == "error"
                            else '<span class="chip-orange">running</span>'
                        )
                        table_rows.append({
                            "agent": r.get("agent_name", ""),
                            "status": r.get("status", ""),
                            "duration": f"{(r.get('duration_ms') or 0) / 1000:.2f}s",
                            "tokens": f"{(r.get('tokens_input') or 0) + (r.get('tokens_output') or 0):,}",
                            "started": (r.get("start_time") or "")[:19].replace("T", " "),
                        })
                    cols = [
                        {"name": "agent",    "label": "Agent",    "field": "agent",    "sortable": True},
                        {"name": "status",   "label": "Status",   "field": "status",   "sortable": True},
                        {"name": "duration", "label": "Duration", "field": "duration", "sortable": True},
                        {"name": "tokens",   "label": "Tokens",   "field": "tokens",   "sortable": True},
                        {"name": "started",  "label": "Started",  "field": "started",  "sortable": True},
                    ]
                    ui.table(columns=cols, rows=table_rows, row_key="started").classes("w-full").props(
                        "dense flat bordered dark"
                    )

    ui.timer(15, _refresh)
    asyncio.ensure_future(_refresh())


# ── MCP Performance panel ────────────────────────────────────────────────────

def _mcp_panel(hours_ref: list) -> None:
    container = ui.column().classes("w-full gap-4")

    async def _refresh():
        from monitoring.tracker import mcp_tracker
        h = hours_ref[0]
        data = await mcp_tracker.get_stats(hours=h)
        slowest = await mcp_tracker.get_slowest_tools(10, h)
        summary = data.get("summary", {})
        by_tool = data.get("by_tool", [])
        recent = data.get("recent", [])

        container.clear()
        with container:
            with ui.row().classes("w-full gap-3 flex-wrap mb-2"):
                total = summary.get("total") or 0
                sc = summary.get("success_count") or 0
                sr = round(sc / total * 100, 1) if total else 0
                _kpi("Total Calls", str(total), "", "#f59e0b", "electrical_services")
                _kpi("Success Rate", f"{sr}", "%",
                     "#34d399" if sr >= 95 else "#f59e0b" if sr >= 80 else "#ef4444", "check_circle")
                _kpi("Errors", str(summary.get("error_count") or 0), "",
                     "#ef4444" if (summary.get("error_count") or 0) > 0 else "#34d399", "error")
                _kpi("Avg Latency", f"{summary.get('avg_ms') or 0:.0f}", "ms", "#60a5fa", "timer")
                _kpi("Max Latency", f"{summary.get('max_ms') or 0:.0f}", "ms", "#ef4444", "hourglass_full")

            with ui.row().classes("w-full gap-4 flex-wrap"):
                if by_tool:
                    with ui.element("div").classes("mon-card").style("flex:1;min-width:260px;"):
                        ui.label("Most Used Tools").classes("section-hdr")
                        names = [f"{t['mcp_server']}.{t['tool_name']}"[:28] for t in by_tool[:10]]
                        calls = [t["calls"] for t in by_tool[:10]]
                        ui.echart(_bar_opts(names, calls, "#f59e0b")).style("height:200px;")

                if slowest:
                    with ui.element("div").classes("mon-card").style("flex:1;min-width:260px;"):
                        ui.label("Slowest Tools (Avg ms)").classes("section-hdr")
                        snames = [f"{t['mcp_server']}.{t['tool_name']}"[:28] for t in slowest]
                        slats = [t["avg_ms"] for t in slowest]
                        ui.echart(_bar_opts(snames, slats, "#ef4444")).style("height:200px;")

            if by_tool:
                with ui.element("div").classes("mon-card w-full"):
                    ui.label("Tool Statistics").classes("section-hdr")
                    cols = [
                        {"name": "server", "label": "Server",   "field": "mcp_server", "sortable": True},
                        {"name": "tool",   "label": "Tool",     "field": "tool_name",  "sortable": True},
                        {"name": "calls",  "label": "Calls",    "field": "calls",      "sortable": True},
                        {"name": "avg_ms", "label": "Avg (ms)", "field": "avg_ms",     "sortable": True},
                        {"name": "sc",     "label": "Success",  "field": "success_count", "sortable": True},
                        {"name": "ec",     "label": "Errors",   "field": "error_count",   "sortable": True},
                    ]
                    ui.table(columns=cols, rows=by_tool, row_key="tool_name").classes("w-full").props(
                        "dense flat bordered dark"
                    )

    ui.timer(15, _refresh)
    asyncio.ensure_future(_refresh())


# ── LLM Performance panel ────────────────────────────────────────────────────

def _llm_panel(hours_ref: list) -> None:
    container = ui.column().classes("w-full gap-4")

    async def _refresh():
        from monitoring.tracker import llm_tracker
        h = hours_ref[0]
        data = await llm_tracker.get_stats(hours=h)
        summary = data.get("summary", {})
        by_model = data.get("by_model", [])
        hourly = data.get("hourly", [])

        container.clear()
        with container:
            with ui.row().classes("w-full gap-3 flex-wrap mb-2"):
                total = summary.get("total_requests") or 0
                _kpi("Requests", str(total), "", "#60a5fa", "model_training")
                _kpi("Avg Response", f"{(summary.get('avg_response_ms') or 0)/1000:.2f}", "s", "#a78bfa", "timer")
                _kpi("Max Response", f"{(summary.get('max_response_ms') or 0)/1000:.2f}", "s", "#ef4444", "hourglass_full")
                total_tok = (summary.get("total_tokens") or 0)
                _kpi("Total Tokens", f"{total_tok:,}", "", "#22d3ee", "token")
                rpm = round(total / h, 1) if h else 0
                tpm = round(total_tok / (h * 60), 0) if h else 0
                _kpi("Req/Min (avg)", f"{rpm:.1f}", "", "#34d399", "speed")
                _kpi("Tok/Min (avg)", f"{tpm:.0f}", "", "#f59e0b", "speed")

            with ui.row().classes("w-full gap-4 flex-wrap"):
                if by_model:
                    with ui.element("div").classes("mon-card").style("flex:1;min-width:260px;"):
                        ui.label("Requests by Model").classes("section-hdr")
                        models = [m["model_name"] for m in by_model]
                        reqs = [m["requests"] for m in by_model]
                        ui.echart(_bar_opts(models, reqs, "#3b82f6")).style("height:180px;")

                if hourly:
                    with ui.element("div").classes("mon-card").style("flex:1;min-width:260px;"):
                        ui.label(f"Requests / Avg Latency ({h}h)").classes("section-hdr")
                        tss = [r["hour"][-5:] for r in hourly]
                        reqs_h = [r["requests"] for r in hourly]
                        avg_ms = [r["avg_ms"] for r in hourly]
                        ui.echart({
                            "animation": False,
                            "tooltip": {"trigger": "axis"},
                            "grid": {"left": "50px", "right": "50px", "top": "15px", "bottom": "22px"},
                            "xAxis": {"type": "category", "data": tss,
                                      "axisLabel": {"color": "#475569", "fontSize": 9}},
                            "yAxis": [
                                {"type": "value", "name": "Reqs",
                                 "axisLabel": {"color": "#475569", "fontSize": 9},
                                 "splitLine": {"lineStyle": {"color": "#1e293b"}}},
                                {"type": "value", "name": "ms",
                                 "axisLabel": {"color": "#475569", "fontSize": 9}},
                            ],
                            "series": [
                                {"name": "Requests", "type": "bar", "data": reqs_h,
                                 "itemStyle": {"color": "#3b82f6"}},
                                {"name": "Avg ms", "type": "line", "yAxisIndex": 1,
                                 "data": avg_ms, "smooth": True,
                                 "lineStyle": {"color": "#f59e0b"}},
                            ],
                        }).style("height:180px;")

            if by_model:
                with ui.element("div").classes("mon-card w-full"):
                    ui.label("Model Statistics").classes("section-hdr")
                    cols = [
                        {"name": "model",  "label": "Model",          "field": "model_name", "sortable": True},
                        {"name": "reqs",   "label": "Requests",       "field": "requests",   "sortable": True},
                        {"name": "avg_ms", "label": "Avg (ms)",       "field": "avg_ms",     "sortable": True},
                        {"name": "pin",    "label": "Prompt Tokens",  "field": "prompt_tokens",     "sortable": True},
                        {"name": "cout",   "label": "Completion Tok", "field": "completion_tokens", "sortable": True},
                    ]
                    ui.table(columns=cols, rows=by_model, row_key="model_name").classes("w-full").props(
                        "dense flat bordered dark"
                    )

    ui.timer(15, _refresh)
    asyncio.ensure_future(_refresh())


# ── Alerts panel ─────────────────────────────────────────────────────────────

def _alerts_panel() -> None:
    from monitoring.alerting import alert_manager

    async def _refresh_history(hist_container):
        alerts = await alert_manager.get_history(100, 24)
        hist_container.clear()
        with hist_container:
            if not alerts:
                ui.label("No alerts in the last 24 hours.").style("font-size:.78rem;color:#475569;")
                return
            for a in alerts:
                sev = a.get("severity", "warning")
                sev_color = "#ef4444" if sev == "critical" else "#f59e0b"
                ack = bool(a.get("acknowledged"))
                with ui.element("div").style(
                    f"padding:10px 14px;border-radius:8px;margin-bottom:6px;"
                    f"background:#0f1624;border:1px solid {sev_color}44;"
                    f"opacity:{'0.5' if ack else '1'};"
                ):
                    with ui.row().classes("items-center gap-3"):
                        ui.element("span").classes("dot-crit" if sev == "critical" else "dot-warn")
                        ui.label(a.get("rule_name", "")).style(
                            f"font-size:.8rem;font-weight:700;color:{sev_color};flex:1;"
                        )
                        ui.label(a.get("created_at", "")[:19].replace("T", " ")).style(
                            "font-size:.65rem;color:#475569;"
                        )
                        if ack:
                            ui.element("div").classes("chip-gray").text = "ACK"
                        else:
                            ui.button("Ack", icon="check",
                                      on_click=lambda aid=a["alert_id"]: asyncio.ensure_future(
                                          _ack_alert(aid, hist_container)
                                      )).props("flat dense no-caps").style("color:#60a5fa;font-size:.65rem;")
                    ui.label(a.get("message", "")).style("font-size:.72rem;color:#94a3b8;margin-top:4px;")

    async def _ack_alert(alert_id, hist_container):
        await alert_manager.acknowledge(alert_id)
        await _refresh_history(hist_container)

    # Rules section
    ui.label("Alert Rules").classes("section-hdr")

    async def _load_rules(rules_container):
        rules = await alert_manager.get_rules()
        rules_container.clear()
        with rules_container:
            if not rules:
                ui.label("No alert rules defined.").style("font-size:.78rem;color:#475569;")
                return
            for rule in rules:
                sev = rule.get("severity", "warning")
                sev_col = "#ef4444" if sev == "critical" else "#f59e0b"
                active = bool(rule.get("is_active", 1))
                with ui.row().classes("items-center gap-3 mb-2 p-2").style(
                    "border:1px solid #1e293b;border-radius:8px;background:#0d1117;"
                ):
                    ui.element("div").style(
                        f"width:10px;height:10px;border-radius:50%;background:{sev_col};flex-shrink:0;"
                    )
                    ui.label(rule["name"]).style("font-size:.8rem;font-weight:600;color:#e2e8f0;flex:1;")
                    ui.label(f"{rule['metric_type']}.{rule['metric_name']} {rule['operator']} {rule['threshold']}").style(
                        "font-size:.7rem;color:#475569;"
                    )
                    ui.element("div").classes("chip-red" if sev == "critical" else "chip-orange").text = sev
                    ui.label("ON" if active else "OFF").style(
                        f"font-size:.65rem;font-weight:700;color:{'#34d399' if active else '#475569'};"
                    )
                    ui.button(icon="delete",
                              on_click=lambda rid=rule["rule_id"]: asyncio.ensure_future(
                                  _delete_rule(rid, rules_container)
                              )).props("flat dense round").style("color:#475569;")

    async def _delete_rule(rule_id, rules_container):
        await alert_manager.delete_rule(rule_id)
        await _load_rules(rules_container)
        ui.notify("Rule deleted", type="warning")

    rules_container = ui.column().classes("w-full")
    asyncio.ensure_future(_load_rules(rules_container))

    # Add rule form
    ui.separator().style("margin:16px 0;background:#1e293b;")
    ui.label("Add Alert Rule").classes("section-hdr")
    with ui.row().classes("w-full gap-3 flex-wrap items-end"):
        name_in = ui.input("Rule Name").style("min-width:160px;").props("dense outlined dark")
        mtype_in = ui.select(
            {"cpu": "CPU", "ram": "RAM", "gpu": "GPU", "disk": "Disk", "network": "Network"},
            label="Metric Type"
        ).style("min-width:120px;").props("dense outlined dark")
        mname_in = ui.input("Metric Name (e.g. usage_percent)").style("min-width:180px;").props("dense outlined dark")
        thresh_in = ui.number("Threshold", value=90).style("min-width:100px;").props("dense outlined dark")
        op_in = ui.select({"gte": ">=", "gt": ">", "lte": "<=", "lt": "<"}, label="Op", value="gte").style("min-width:80px;").props("dense outlined dark")
        sev_in = ui.select({"warning": "Warning", "critical": "Critical"}, label="Severity", value="warning").style("min-width:100px;").props("dense outlined dark")

        async def _add_rule():
            if not name_in.value or not mname_in.value:
                ui.notify("Name and metric name are required", type="negative")
                return
            rule = {
                "name": name_in.value,
                "metric_type": mtype_in.value or "cpu",
                "metric_name": mname_in.value,
                "threshold": float(thresh_in.value or 90),
                "operator": op_in.value or "gte",
                "severity": sev_in.value or "warning",
                "is_active": 1,
            }
            await alert_manager.upsert_rule(rule)
            ui.notify("Rule added!", type="positive")
            await _load_rules(rules_container)

        ui.button("Add Rule", icon="add", on_click=_add_rule).props("no-caps").style(
            "background:#2563eb;color:white;border-radius:8px;"
        )

    # Alert history
    ui.separator().style("margin:16px 0;background:#1e293b;")
    ui.label("Alert History (Last 24h)").classes("section-hdr")
    hist_container = ui.column().classes("w-full")
    asyncio.ensure_future(_refresh_history(hist_container))
    ui.timer(30, lambda: asyncio.ensure_future(_refresh_history(hist_container)))


# ── Historical Analytics panel ───────────────────────────────────────────────

def _history_panel() -> None:
    hours_ref = [24]

    with ui.row().classes("items-center gap-3 mb-4"):
        ui.label("Time Range:").style("font-size:.8rem;color:#94a3b8;")
        sel = ui.select({1: "1 Hour", 6: "6 Hours", 24: "24 Hours",
                         168: "7 Days", 720: "30 Days"},
                        value=24, label="Range").style("min-width:120px;").props("dense outlined dark")

    container = ui.column().classes("w-full gap-4")

    async def _render(h: int):
        from monitoring.service import monitoring_service
        container.clear()
        with container:
            with ui.row().classes("w-full gap-4 flex-wrap"):
                for mtype, mname, lbl, color in [
                    ("cpu",     "usage_percent",   "CPU Usage %",      "#60a5fa"),
                    ("ram",     "percent",          "RAM Usage %",      "#a78bfa"),
                    ("gpu",     "vram_percent",     "GPU VRAM %",       "#8b5cf6"),
                    ("network", "upload_mbps",      "Upload Mbps",      "#22d3ee"),
                    ("network", "download_mbps",    "Download Mbps",    "#06b6d4"),
                    ("disk",    "read_mb_s",        "Disk Read MB/s",   "#34d399"),
                    ("disk",    "write_mb_s",       "Disk Write MB/s",  "#10b981"),
                    ("cpu",     "temperature_celsius","CPU Temp °C",    "#ef4444"),
                ]:
                    rows = await monitoring_service.get_hardware_history(mtype, mname, hours=h)
                    if not rows:
                        continue
                    tss = [r["timestamp"][11:19] if h <= 24 else r["timestamp"][:13] for r in rows]
                    vals = [r["value"] for r in rows]
                    with ui.element("div").classes("mon-card").style("flex:1;min-width:280px;"):
                        ui.label(f"{lbl} ({h}h)").classes("section-hdr")
                        ui.echart(_sparkline_opts(tss, vals, color)).style("height:140px;")

    async def _on_change(e):
        h = e.value
        hours_ref[0] = h
        await _render(h)

    sel.on("update:model-value", _on_change)
    asyncio.ensure_future(_render(24))


# ── Export panel ──────────────────────────────────────────────────────────────

def _export_panel() -> None:
    ui.label("Export Monitoring Data").classes("section-hdr")
    ui.label("Download platform metrics in your preferred format.").style(
        "font-size:.78rem;color:#475569;margin-bottom:16px;"
    )

    hours_sel = ui.select({1: "Last 1h", 6: "Last 6h", 24: "Last 24h",
                            168: "Last 7 days (hourly)"}, value=24,
                           label="Time Range").style("min-width:160px;").props("dense outlined dark")
    fmt_sel = ui.select({"json": "JSON", "csv": "CSV", "excel": "Excel"}, value="json",
                        label="Format").style("min-width:120px;").props("dense outlined dark")

    async def _do_export(dataset: str):
        from monitoring.exporter import monitoring_exporter
        h = hours_sel.value or 24
        fmt = fmt_sel.value or "json"
        ui.notify(f"Preparing {dataset} export…")
        if dataset == "hardware":
            data = await monitoring_exporter.export_hardware(h, fmt)
        elif dataset == "agents":
            data = await monitoring_exporter.export_agents(h, fmt)
        elif dataset == "mcp":
            data = await monitoring_exporter.export_mcp(h, fmt)
        elif dataset == "llm":
            data = await monitoring_exporter.export_llm(h, fmt)
        elif dataset == "alerts":
            data = await monitoring_exporter.export_alerts(h, fmt)
        else:
            return

        ext = {"json": "json", "csv": "csv", "excel": "xlsx"}.get(fmt, "json")
        filename = f"{dataset}_metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
        mime = {
            "json": "application/json",
            "csv": "text/csv",
            "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }.get(fmt, "application/json")
        ui.download(data, filename=filename)
        ui.notify(f"Downloaded {filename}", type="positive")

    with ui.row().classes("w-full gap-3 mb-4"):
        hours_sel
        fmt_sel

    exports = [
        ("hardware", "Hardware Metrics", "monitor_heart", "#60a5fa"),
        ("agents",   "Agent Executions", "smart_toy",     "#22d3ee"),
        ("mcp",      "MCP Tool Calls",   "electrical_services", "#f59e0b"),
        ("llm",      "LLM Inference",    "model_training","#a78bfa"),
        ("alerts",   "Alert History",    "notifications", "#ef4444"),
    ]

    with ui.element("div").style(
        "display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;"
    ):
        for ds, label, icon, col in exports:
            with ui.element("div").classes("mon-card").style(
                f"cursor:pointer;border-color:{col}22;"
                "transition:all .2s;text-align:center;padding:24px 16px;"
            ).on("click", lambda d=ds: asyncio.ensure_future(_do_export(d))):
                ui.icon(icon, size="2rem").style(f"color:{col};")
                ui.label(label).style(
                    f"font-size:.85rem;font-weight:600;color:#e2e8f0;margin-top:8px;"
                )
                ui.label("Click to export").style("font-size:.65rem;color:#475569;margin-top:4px;")


# ── Main page ─────────────────────────────────────────────────────────────────

@ui.page("/monitoring")
async def monitoring_dashboard():
<<<<<<< HEAD
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("monitoring"):
        return

=======
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
>>>>>>> origin/main
    nav_bar("monitoring")

    ui.add_head_html(_DARK_CSS)

    role = app.storage.user.get("role", "viewer")

    with ui.column().classes("w-full gap-0 p-0"):

        # ── Page header ──────────────────────────────────────────────────
        with ui.element("div").style(
            "background:linear-gradient(135deg,#070c18 0%,#0f1635 40%,#070c18 100%);"
            "padding:24px 28px 16px;border-bottom:1px solid #1e293b;"
        ):
            with ui.row().classes("items-center gap-3"):
                ui.icon("monitor_heart", size="1.6rem").style("color:#60a5fa;")
                with ui.column().style("gap:2px;"):
                    ui.label("Infrastructure Monitoring").style(
                        "font-size:1.3rem;font-weight:800;color:#e2e8f0;letter-spacing:-.02em;"
                    )
                    ui.label("Real-time hardware, agent, MCP, and LLM performance analytics").style(
                        "font-size:.75rem;color:#475569;"
                    )

                ui.element("div").style("flex:1;")

                # Live indicator
                with ui.element("div").style(
                    "display:flex;align-items:center;gap:8px;padding:5px 14px;"
                    "background:#0f1624;border:1px solid #1e293b;border-radius:20px;"
                ):
                    ui.element("span").classes("dot-online")
                    ui.label("LIVE").style("font-size:.65rem;font-weight:700;color:#34d399;letter-spacing:.1em;")

                ui.button("Dashboard", icon="dashboard",
                          on_click=lambda: ui.navigate.to("/dashboard")).props("flat no-caps").style(
                    "color:#60a5fa;font-size:.78rem;"
                )

<<<<<<< HEAD
        # ── Help guide ───────────────────────────────────────────────────
        with ui.element("div").style("padding:10px 28px;"):
            _help("Infrastructure Monitoring", [
                "Monitor GPU/CPU/RAM usage, agent performance, and LLM inference metrics in real time.",
                "GPU tab: check VRAM usage — if it stays above 90%, reduce model size or concurrent sessions.",
                "Agents tab: see which agents are running, their success rate, and average latency.",
                "LLM tab: track tokens used per model and response times — useful for cost tracking.",
                "Alerts tab: set thresholds (e.g. CPU > 85%) to get notified before performance degrades.",
            ], tips=[
                "Export historical data as CSV for compliance reporting or capacity planning.",
                "If agent latency is high, check the LLM tab — the model may be overloaded.",
            ])

=======
>>>>>>> origin/main
        # ── Time range selector (shared) ─────────────────────────────────
        hours_ref = [24]

        with ui.element("div").style("padding:10px 28px;border-bottom:1px solid #1e293b;"):
            with ui.row().classes("items-center gap-3"):
                ui.label("Time Window:").style("font-size:.72rem;color:#475569;")
                for h, lbl in [(1, "1h"), (6, "6h"), (24, "24h"), (168, "7d")]:
                    btn = ui.button(
                        lbl,
                        on_click=lambda _h=h: hours_ref.__setitem__(0, _h)
                    ).props("flat dense no-caps").style(
                        f"font-size:.72rem;border-radius:6px;padding:3px 10px;"
                        f"{'background:#1e3a5f;color:#60a5fa;' if h == 24 else 'color:#475569;'}"
                    )

        # ── Tabs ─────────────────────────────────────────────────────────
        with ui.element("div").style("padding:0 28px;"):
            with ui.tabs().style(
                "border-bottom:1px solid #1e293b;margin-bottom:0;"
            ) as tabs:
                t_overview = ui.tab("Overview",           icon="dashboard")
                t_gpu      = ui.tab("GPU",                icon="memory")
                t_cpu      = ui.tab("CPU & RAM",          icon="speed")
                t_storage  = ui.tab("Storage & Network",  icon="storage")
                t_agents   = ui.tab("Agents",             icon="smart_toy")
                t_mcp      = ui.tab("MCP Tools",          icon="electrical_services")
                t_llm      = ui.tab("LLM",                icon="model_training")
                t_history  = ui.tab("Historical",         icon="timeline")
                t_alerts   = ui.tab("Alerts",             icon="notifications")
                t_export   = ui.tab("Export",             icon="download")

        # ── Tab panels ────────────────────────────────────────────────────
        with ui.tab_panels(tabs, value=t_overview).style("padding:20px 28px;"):

            with ui.tab_panel(t_overview):
                _overview_panel()

            with ui.tab_panel(t_gpu):
                _gpu_panel()

            with ui.tab_panel(t_cpu):
                _cpu_ram_panel()

            with ui.tab_panel(t_storage):
                _storage_network_panel()

            with ui.tab_panel(t_agents):
                _agents_panel(hours_ref)

            with ui.tab_panel(t_mcp):
                _mcp_panel(hours_ref)

            with ui.tab_panel(t_llm):
                _llm_panel(hours_ref)

            with ui.tab_panel(t_history):
                _history_panel()

            with ui.tab_panel(t_alerts):
                _alerts_panel()

            with ui.tab_panel(t_export):
                _export_panel()
