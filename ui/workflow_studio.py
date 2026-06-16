"""
Enterprise Workflow Studio — NiceGUI + FastAPI
Served as a full-screen standalone page at /workflow-studio
"""
from __future__ import annotations
import json, uuid
from fastapi import Request
from fastapi.responses import HTMLResponse
from nicegui import ui, app

# ─────────────────────────────────────────────────────────────────────────────
# STUDIO HTML
# ─────────────────────────────────────────────────────────────────────────────

STUDIO_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Enterprise Workflow Studio</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:'Inter',system-ui,sans-serif}
html,body{width:100%;height:100%;overflow:hidden;background:#0d1117;color:#e2e8f0}
:root{
  --bg-base:#0d1117;--bg-panel:#0f172a;--bg-card:#1e293b;--bg-hover:#243044;
  --border:#2d3748;--border-light:#334155;
  --blue:#3182ce;--blue-h:#2b6cb0;--green:#276749;--red:#742a2a;
  --text-primary:#e2e8f0;--text-muted:#718096;--text-dim:#4a5568;
  --accent:#63b3ed;--accent2:#90cdf4;
  --success:#68d391;--warning:#f6ad55;--danger:#fc8181;
}

/* ── Layout ── */
#app{display:flex;flex-direction:column;height:100vh;overflow:hidden}

/* ── Toolbar ── */
#toolbar{
  background:var(--bg-panel);border-bottom:1px solid var(--border);
  height:50px;display:flex;align-items:center;gap:8px;padding:0 12px;
  flex-shrink:0;overflow-x:auto;white-space:nowrap;z-index:100
}
#toolbar .brand{font-weight:700;font-size:14px;color:var(--accent2);margin-right:4px;white-space:nowrap}
.tb-sep{width:1px;height:22px;background:var(--border);margin:0 4px;flex-shrink:0}
.tb-btn{
  background:var(--bg-card);color:var(--text-primary);border:1px solid var(--border-light);
  padding:5px 11px;border-radius:6px;cursor:pointer;font-size:12px;
  display:flex;align-items:center;gap:5px;transition:all .15s;white-space:nowrap;flex-shrink:0
}
.tb-btn:hover{background:var(--bg-hover);border-color:var(--accent)}
.tb-btn.primary{background:var(--blue);border-color:var(--blue)}
.tb-btn.primary:hover{background:var(--blue-h)}
.tb-btn.success{background:var(--green);border-color:var(--green)}
.tb-btn.danger{background:var(--red);border-color:var(--red)}
.tb-btn.active{background:var(--blue);border-color:var(--blue)}
#wf-name{
  background:var(--bg-card);border:1px solid var(--border-light);color:var(--text-primary);
  padding:4px 10px;border-radius:6px;font-size:13px;width:180px;min-width:120px
}
#wf-name:focus{outline:none;border-color:var(--accent)}
#status-bar{margin-left:auto;font-size:11px;color:var(--text-muted);white-space:nowrap;flex-shrink:0}
.version-badge{
  background:var(--bg-card);border:1px solid var(--border);padding:2px 8px;
  border-radius:10px;font-size:11px;color:var(--text-muted)
}

/* ── Main 3-panel ── */
#main{display:flex;flex:1;overflow:hidden;min-height:0}

/* ── Left panel ── */
#left-panel{
  width:220px;min-width:160px;max-width:320px;
  background:var(--bg-panel);border-right:1px solid var(--border);
  display:flex;flex-direction:column;overflow:hidden;flex-shrink:0;position:relative
}
#left-panel .panel-header{
  padding:10px 12px 6px;font-size:11px;font-weight:700;
  text-transform:uppercase;letter-spacing:.07em;color:var(--text-muted);
  border-bottom:1px solid var(--border);flex-shrink:0
}
#node-search{
  margin:8px 8px 4px;background:var(--bg-card);border:1px solid var(--border-light);
  color:var(--text-primary);padding:5px 9px;border-radius:6px;font-size:12px;width:calc(100% - 16px)
}
#node-search:focus{outline:none;border-color:var(--accent)}
#palette-scroll{flex:1;overflow-y:auto;padding:4px 6px 8px}
.pal-group{margin-bottom:4px}
.pal-group-hdr{
  display:flex;align-items:center;gap:5px;padding:5px 6px 3px;
  font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;
  color:var(--text-dim);cursor:pointer;border-radius:4px;transition:background .1s
}
.pal-group-hdr:hover{background:var(--bg-card)}
.pal-group-hdr .arrow{transition:transform .15s;font-size:10px}
.pal-group-hdr.collapsed .arrow{transform:rotate(-90deg)}
.pal-nodes{overflow:hidden}
.pal-node{
  background:var(--bg-card);border:1px solid var(--border-light);border-radius:6px;
  padding:6px 10px;margin-bottom:3px;cursor:grab;font-size:12px;
  display:flex;align-items:center;gap:7px;transition:all .12s;user-select:none
}
.pal-node:hover{border-color:var(--accent);background:var(--bg-hover);transform:translateX(2px)}
.pal-node:active{cursor:grabbing}
.pal-icon{font-size:14px;width:18px;text-align:center;flex-shrink:0}

/* panel resize handle */
.resize-handle{
  position:absolute;right:0;top:0;bottom:0;width:5px;cursor:ew-resize;
  background:transparent;z-index:10
}
.resize-handle:hover{background:var(--accent)}

/* ── Center ── */
#center{flex:1;display:flex;flex-direction:column;overflow:hidden;min-width:0}

/* Tabs */
#studio-tabs{
  background:var(--bg-panel);border-bottom:1px solid var(--border);
  display:flex;align-items:center;padding:0 8px;height:36px;flex-shrink:0
}
.stab{
  padding:6px 14px;font-size:12px;font-weight:600;color:var(--text-muted);
  cursor:pointer;border-bottom:2px solid transparent;transition:all .15s;white-space:nowrap
}
.stab:hover{color:var(--text-primary)}
.stab.active{color:var(--accent);border-bottom-color:var(--accent)}
.tab-content{display:none;flex:1;overflow:hidden}
.tab-content.active{display:flex;flex-direction:column}

/* ── Canvas ── */
#canvas-wrap{
  flex:1;position:relative;overflow:hidden;background:var(--bg-base);cursor:default
}
#canvas-wrap.connecting{cursor:crosshair}
#canvas-wrap.panning{cursor:grab}
#grid-cvs{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none}
#svg-layer{position:absolute;top:0;left:0;width:100%;height:100%;overflow:visible;pointer-events:none}
#node-layer{position:absolute;top:0;left:0}
#select-box{
  position:absolute;display:none;border:1px dashed var(--accent);
  background:rgba(99,179,237,.07);pointer-events:none;z-index:50
}
/* minimap */
#minimap{
  position:absolute;bottom:12px;right:12px;width:160px;height:100px;
  background:rgba(15,23,42,.9);border:1px solid var(--border);border-radius:6px;
  overflow:hidden;pointer-events:none;z-index:20
}
#minimap-canvas{width:100%;height:100%}

/* ── Nodes ── */
.flow-node{
  position:absolute;background:var(--bg-card);border:2px solid var(--border-light);
  border-radius:10px;min-width:148px;cursor:move;user-select:none;
  transition:border-color .12s,box-shadow .12s;z-index:5
}
.flow-node.selected{border-color:var(--accent)!important;box-shadow:0 0 0 3px rgba(99,179,237,.2)}
.flow-node.multi-selected{border-color:#a78bfa!important;box-shadow:0 0 0 3px rgba(167,139,250,.2)}
.flow-node.running{border-color:var(--warning)!important;animation:noderun 1s infinite}
.flow-node.done-node{border-color:var(--success)!important}
.flow-node.error-node{border-color:var(--danger)!important}
.flow-node.breakpoint{border-color:#ff6b6b!important;box-shadow:0 0 0 3px rgba(255,107,107,.3)}
@keyframes noderun{0%,100%{box-shadow:0 0 0 0 rgba(246,173,85,.4)}50%{box-shadow:0 0 0 8px rgba(246,173,85,0)}}
.fn-header{
  padding:7px 10px;border-radius:8px 8px 0 0;
  display:flex;align-items:center;gap:7px;font-weight:600;font-size:12px
}
.fn-title{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fn-actions{display:flex;gap:3px;margin-left:auto}
.fn-icon-btn{
  background:none;border:none;color:var(--text-muted);cursor:pointer;
  font-size:12px;padding:1px 3px;border-radius:3px;line-height:1
}
.fn-icon-btn:hover{background:rgba(255,255,255,.1)}
.fn-body{
  padding:5px 10px 8px;font-size:11px;color:var(--text-muted);
  max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-height:22px
}
.fn-status{
  height:3px;border-radius:0 0 8px 8px;background:transparent;transition:background .2s
}
.fn-status.running{background:var(--warning)}
.fn-status.success{background:var(--success)}
.fn-status.error{background:var(--danger)}
.fn-bp{
  position:absolute;top:-6px;left:-6px;width:12px;height:12px;
  background:#ff6b6b;border-radius:50%;border:2px solid #0d1117;display:none
}
.flow-node.breakpoint .fn-bp{display:block}

/* ── Ports ── */
.port{
  position:absolute;width:12px;height:12px;border-radius:50%;
  background:var(--bg-card);border:2px solid var(--border-light);
  cursor:crosshair;transition:all .12s;z-index:15
}
.port:hover,.port.active{background:var(--blue);border-color:var(--accent);transform:scale(1.3)}
.port.out{right:-7px}.port.in{left:-7px}
.port-lbl{
  position:absolute;font-size:9px;color:var(--text-dim);white-space:nowrap;pointer-events:none
}
.port-lbl.out-lbl{right:9px;transform:translateY(-50%)}
.port-lbl.in-lbl{left:9px;transform:translateY(-50%)}

/* sticky note */
.sticky-note{
  position:absolute;min-width:140px;min-height:80px;background:#2d3a1e;
  border:1px solid #3d5a26;border-radius:6px;padding:10px;font-size:12px;
  color:#a7d98e;cursor:move;user-select:none;z-index:4;resize:both;overflow:auto
}
.sticky-note textarea{
  background:transparent;border:none;color:#a7d98e;resize:none;
  width:100%;height:calc(100% - 20px);font-size:12px;outline:none;font-family:inherit
}
.sticky-note .sn-close{
  position:absolute;top:4px;right:4px;background:none;border:none;
  color:#718096;cursor:pointer;font-size:11px
}

/* ── Group ── */
.node-group{
  position:absolute;border:2px dashed #4a5568;border-radius:12px;
  background:rgba(99,179,237,.03);z-index:2;cursor:move
}
.node-group .grp-label{
  position:absolute;top:-12px;left:12px;background:var(--bg-panel);
  padding:1px 8px;border-radius:4px;font-size:11px;color:var(--text-muted)
}

/* ── Edges ── */
svg path.edge-path{fill:none;stroke:#4a5568;stroke-width:2;transition:stroke .12s}
svg path.edge-path:hover{stroke:var(--accent)}
svg path.edge-preview{fill:none;stroke:var(--accent);stroke-width:2;stroke-dasharray:6,3;opacity:.8}
svg text.edge-label{fill:var(--text-muted);font-size:10px;pointer-events:none}
svg .edge-arrow{fill:#4a5568}

/* ── Right panel ── */
#right-panel{
  width:300px;min-width:240px;max-width:440px;
  background:var(--bg-panel);border-left:1px solid var(--border);
  display:flex;flex-direction:column;overflow:hidden;flex-shrink:0;position:relative
}
.right-resize{
  position:absolute;left:0;top:0;bottom:0;width:5px;cursor:ew-resize;
  background:transparent;z-index:10
}
.right-resize:hover{background:var(--accent)}
#inspector-tabs{
  display:flex;border-bottom:1px solid var(--border);flex-shrink:0
}
.itab{
  flex:1;padding:8px 4px;font-size:11px;font-weight:600;text-align:center;
  color:var(--text-muted);cursor:pointer;border-bottom:2px solid transparent;transition:all .15s
}
.itab.active{color:var(--accent);border-bottom-color:var(--accent)}
.itab:hover{color:var(--text-primary)}
<<<<<<< HEAD
#inspector-body{flex:1;overflow-y:auto;padding:10px;display:flex;flex-direction:column}
#inspector-body.acfg-mode{padding:0}
=======
#inspector-body{flex:1;overflow-y:auto;padding:10px}
>>>>>>> origin/main
.no-sel{color:var(--text-dim);font-size:12px;text-align:center;padding-top:40px}
.ifield{margin-bottom:12px}
.ifield label{
  display:block;font-size:10px;font-weight:700;text-transform:uppercase;
  letter-spacing:.06em;color:var(--text-muted);margin-bottom:4px
}
.ifield input,.ifield select,.ifield textarea{
  width:100%;background:var(--bg-card);border:1px solid var(--border-light);
  color:var(--text-primary);padding:6px 9px;border-radius:5px;font-size:12px
}
.ifield input:focus,.ifield select:focus,.ifield textarea:focus{
  outline:none;border-color:var(--accent)
}
.ifield textarea{resize:vertical;min-height:70px;font-family:monospace;font-size:11px}
.ifield select option{background:var(--bg-card)}
.isave-btn{
  width:100%;background:var(--blue);color:#fff;border:none;padding:7px;
  border-radius:6px;cursor:pointer;font-size:12px;font-weight:600;transition:background .15s
}
.isave-btn:hover{background:var(--blue-h)}
.isection{
  font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;
  color:var(--text-muted);margin:12px 0 8px;border-bottom:1px solid var(--border);padding-bottom:4px
}
.ibadge{
  display:inline-block;padding:1px 7px;border-radius:10px;font-size:10px;
  background:var(--bg-card);border:1px solid var(--border-light);color:var(--text-muted);margin:2px
}

/* ── Debugger tab ── */
#debugger-tab{padding:0}
.debug-toolbar{
  display:flex;gap:6px;padding:8px 10px;border-bottom:1px solid var(--border);flex-shrink:0
}
.debug-trace{flex:1;overflow-y:auto;padding:8px}
.trace-item{
  padding:7px 10px;border-radius:6px;margin-bottom:4px;font-size:12px;
  border-left:3px solid transparent;background:var(--bg-card);cursor:pointer;transition:background .1s
}
.trace-item:hover{background:var(--bg-hover)}
.trace-item.ti-success{border-left-color:var(--success)}
.trace-item.ti-error{border-left-color:var(--danger)}
.trace-item.ti-running{border-left-color:var(--warning)}
.trace-item .ti-name{font-weight:600;color:var(--text-primary)}
.trace-item .ti-meta{font-size:10px;color:var(--text-muted);margin-top:2px}
.trace-item .ti-output{
  font-size:10px;color:#94a3b8;margin-top:4px;
  background:#0d1117;padding:4px 6px;border-radius:3px;
  max-height:60px;overflow:auto;font-family:monospace;white-space:pre-wrap;word-break:break-all
}
.state-viewer{
  background:var(--bg-card);border:1px solid var(--border);border-radius:6px;
  padding:8px;margin:8px;font-size:11px;font-family:monospace;
  white-space:pre-wrap;word-break:break-all;max-height:200px;overflow:auto;color:#94a3b8
}

/* ── Monitor tab ── */
.metric-card{
  background:var(--bg-card);border:1px solid var(--border);border-radius:8px;
  padding:12px;margin-bottom:8px
}
.metric-val{font-size:24px;font-weight:700;color:var(--accent2)}
.metric-label{font-size:11px;color:var(--text-muted);margin-top:2px}
.metric-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px}
.chart-bar{
  height:8px;background:var(--border);border-radius:4px;overflow:hidden;margin-top:6px
}
.chart-bar-fill{height:100%;background:var(--blue);border-radius:4px;transition:width .3s}
.run-row{
  display:flex;justify-content:space-between;align-items:center;
  padding:5px 8px;border-radius:4px;font-size:11px;margin-bottom:3px;
  background:var(--bg-card);cursor:pointer;transition:background .1s
}
.run-row:hover{background:var(--bg-hover)}
.run-status{
  padding:1px 6px;border-radius:8px;font-size:10px;font-weight:600
}
.rs-success{background:#1a4731;color:var(--success)}
.rs-failed{background:#3d1515;color:var(--danger)}
.rs-running{background:#3d2c0a;color:var(--warning)}

/* ── Templates tab ── */
.tpl-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:8px}
.tpl-card{
  background:var(--bg-card);border:1px solid var(--border);border-radius:8px;
  padding:10px;cursor:pointer;transition:all .15s
}
.tpl-card:hover{border-color:var(--accent);background:var(--bg-hover)}
.tpl-name{font-weight:600;font-size:12px;margin-bottom:4px}
.tpl-desc{font-size:10px;color:var(--text-muted);line-height:1.4}
.tpl-cat{font-size:10px;color:var(--accent);margin-top:4px}
.tpl-tag{
  display:inline-block;padding:1px 5px;border-radius:3px;font-size:9px;
  background:rgba(99,179,237,.15);color:var(--accent);margin:2px 1px 0
}

/* ── Variables tab ── */
.var-row{
  display:flex;align-items:center;gap:6px;padding:5px 8px;
  background:var(--bg-card);border-radius:4px;margin-bottom:3px;font-size:11px
}
.var-name{flex:1;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.var-val{flex:1;color:var(--text-muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.var-del{
  background:none;border:none;color:var(--text-dim);cursor:pointer;padding:2px 4px;
  border-radius:3px;font-size:11px
}
.var-del:hover{color:var(--danger);background:rgba(252,129,129,.1)}

/* ── Versions tab ── */
.ver-row{
  padding:8px 10px;border-radius:6px;margin-bottom:4px;background:var(--bg-card);
  border:1px solid var(--border);cursor:pointer;transition:all .1s
}
.ver-row:hover{border-color:var(--accent)}
.ver-row.current{border-color:var(--success)}
.ver-num{font-weight:700;font-size:13px;color:var(--accent)}
.ver-meta{font-size:10px;color:var(--text-muted);margin-top:2px}
.ver-published{
  display:inline-block;padding:1px 6px;border-radius:8px;font-size:9px;
  background:#1a4731;color:var(--success);margin-left:6px
}

/* ── Schedule tab ── */
.sched-row{
  padding:8px 10px;border-radius:6px;margin-bottom:4px;
  background:var(--bg-card);border:1px solid var(--border)
}
.sched-name{font-weight:600;font-size:12px}
.sched-meta{font-size:10px;color:var(--text-muted);margin-top:2px}
.toggle-sw{cursor:pointer;color:var(--text-muted);font-size:13px}
.toggle-sw.on{color:var(--success)}

/* ── Modals ── */
.modal-overlay{
  position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,.6);
  z-index:1000;display:flex;align-items:center;justify-content:center
}
.modal-box{
  background:var(--bg-panel);border:1px solid var(--border);border-radius:12px;
  width:480px;max-height:80vh;overflow-y:auto;box-shadow:0 25px 60px rgba(0,0,0,.6)
}
.modal-box.wide{width:640px}
.modal-hdr{
  display:flex;justify-content:space-between;align-items:center;
  padding:14px 18px;border-bottom:1px solid var(--border)
}
.modal-hdr h3{font-size:14px;font-weight:700}
.modal-close{background:none;border:none;color:var(--text-muted);cursor:pointer;font-size:18px}
.modal-body{padding:16px 18px}
.modal-footer{
  padding:12px 18px;border-top:1px solid var(--border);
  display:flex;justify-content:flex-end;gap:8px
}

/* scrollbars */
::-webkit-scrollbar{width:5px;height:5px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:#2d3748;border-radius:3px}
::-webkit-scrollbar-thumb:hover{background:#4a5568}

<<<<<<< HEAD
/* ── Embedded mode (no toolbar) ── */
body.embedded #toolbar{display:none!important}
body.embedded #app{height:100vh}

=======
>>>>>>> origin/main
/* canvas toolbar */
#canvas-toolbar{
  position:absolute;top:10px;left:50%;transform:translateX(-50%);
  background:rgba(15,23,42,.92);border:1px solid var(--border);border-radius:8px;
  display:flex;gap:4px;padding:4px 8px;z-index:30;backdrop-filter:blur(8px)
}
.ct-btn{
  background:none;border:1px solid transparent;color:var(--text-muted);
  padding:4px 8px;border-radius:5px;cursor:pointer;font-size:12px;transition:all .12s
}
.ct-btn:hover{background:var(--bg-card);color:var(--text-primary);border-color:var(--border)}
.ct-btn.active{background:var(--blue);color:#fff}
.zoom-display{font-size:11px;color:var(--text-muted);padding:4px 8px;align-self:center}

/* notification */
#notify{
  position:fixed;bottom:20px;right:20px;z-index:2000;
  display:flex;flex-direction:column;gap:6px;pointer-events:none
}
.notif{
  background:var(--bg-panel);border:1px solid var(--border);border-radius:8px;
  padding:10px 14px;font-size:12px;max-width:320px;
  box-shadow:0 4px 20px rgba(0,0,0,.4);pointer-events:all;
  animation:slideIn .2s ease
}
.notif.ok{border-left:3px solid var(--success)}
.notif.err{border-left:3px solid var(--danger)}
.notif.info{border-left:3px solid var(--blue)}
@keyframes slideIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}

/* keyboard shortcut hint */
.kbd{
  background:var(--bg-card);border:1px solid var(--border);border-radius:3px;
  padding:1px 5px;font-size:10px;font-family:monospace;color:var(--text-muted)
}
<<<<<<< HEAD

/* ── Agent Config editor (inspector ⚙ Agent tab) ── */
.acfg-section{
  font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;
  color:#22d3ee;margin:14px 0 6px;border-bottom:1px solid #0e4d4d;
  padding-bottom:4px;display:flex;align-items:center;gap:5px;cursor:pointer
}
.acfg-section .arrow{transition:transform .15s;font-size:9px;margin-left:auto}
.acfg-section.collapsed .arrow{transform:rotate(-90deg)}
.acfg-body{overflow:hidden;transition:max-height .2s}
.acfg-body.collapsed{max-height:0!important}
.acfg-loading{text-align:center;padding:30px;color:var(--text-muted);font-size:12px}
.acfg-badge{
  display:inline-flex;align-items:center;gap:4px;padding:2px 8px;
  border-radius:10px;font-size:10px;margin:2px;cursor:pointer;
  background:rgba(14,116,144,.2);border:1px solid #0e7490;color:#22d3ee
}
.acfg-badge.remove:hover{background:rgba(239,68,68,.2);border-color:#ef4444;color:#ef4444}
.acfg-toggle{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.acfg-toggle input[type=checkbox]{width:14px;height:14px;accent-color:#22d3ee;cursor:pointer}
.acfg-toggle label{font-size:12px;color:var(--text-primary);cursor:pointer}
.acfg-save-bar{
  position:sticky;bottom:0;background:var(--bg-panel);
  border-top:1px solid var(--border);padding:8px 10px;
  display:flex;gap:6px;align-items:center
}
.acfg-save-btn{
  flex:1;background:#0e7490;color:#fff;border:none;padding:7px;
  border-radius:6px;cursor:pointer;font-size:12px;font-weight:600;
  transition:background .15s
}
.acfg-save-btn:hover{background:#0891b2}
.acfg-refresh-btn{
  background:var(--bg-card);border:1px solid var(--border-light);color:var(--text-muted);
  padding:7px 10px;border-radius:6px;cursor:pointer;font-size:11px
}
.acfg-refresh-btn:hover{border-color:var(--accent);color:var(--accent)}
</style>
</head>
<body>
<script>if(new URLSearchParams(location.search).get('embedded')==='1')document.body.classList.add('embedded');</script>
=======
</style>
</head>
<body>
>>>>>>> origin/main
<div id="app">

<!-- TOOLBAR -->
<div id="toolbar">
  <a href="/dashboard" style="color:var(--accent);text-decoration:none;font-size:12px;white-space:nowrap;flex-shrink:0">← Platform</a>
  <div class="tb-sep"></div>
  <span class="brand">⚡ Workflow Studio</span>
  <input id="wf-name" type="text" placeholder="Workflow name…" value="My Workflow">
  <div class="tb-sep"></div>
  <button class="tb-btn" onclick="Studio.newWorkflow()" title="New (Ctrl+N)">📄 New</button>
  <button class="tb-btn primary" onclick="Studio.saveWorkflow()" title="Save (Ctrl+S)">💾 Save</button>
  <button class="tb-btn" onclick="Studio.showLoad()" title="Load">📂 Load</button>
  <div class="tb-sep"></div>
  <button class="tb-btn success" onclick="Studio.runWorkflow()" title="Run (F5)">▶ Run</button>
  <button class="tb-btn" id="btn-debug" onclick="Studio.toggleDebug()" title="Debug Mode">🐛 Debug</button>
  <div class="tb-sep"></div>
  <button class="tb-btn" onclick="Studio.undo()" title="Undo (Ctrl+Z)">↩ Undo</button>
  <button class="tb-btn" onclick="Studio.redo()" title="Redo (Ctrl+Y)">↪ Redo</button>
  <div class="tb-sep"></div>
  <button class="tb-btn" onclick="Studio.showExport()" title="Export">📤 Export</button>
  <button class="tb-btn" onclick="Studio.showImport()" title="Import">📥 Import</button>
  <button class="tb-btn" onclick="Studio.createVersion()" title="Save Version">🔖 Version</button>
  <div class="tb-sep"></div>
<<<<<<< HEAD
  <button class="tb-btn" onclick="loadCAEWorkflow(true)" title="Reset canvas to CAE multi-agent workflow" style="border-color:#0e7490;color:#22d3ee">⚙ CAE Workflow</button>
  <div class="tb-sep"></div>
=======
>>>>>>> origin/main
  <span class="version-badge" id="version-badge">v1 · draft</span>
  <span id="status-bar">Ready</span>
</div>

<!-- MAIN -->
<div id="main">

  <!-- LEFT PANEL -->
  <div id="left-panel">
    <div class="panel-header">Node Catalog</div>
    <input id="node-search" type="text" placeholder="🔍 Search nodes…" oninput="Palette.filter(this.value)">
    <div id="palette-scroll"></div>
    <div class="resize-handle" id="left-resize"></div>
  </div>

  <!-- CENTER -->
  <div id="center">
    <div id="studio-tabs">
      <div class="stab active" onclick="Studio.switchTab('designer')" data-tab="designer">🎨 Designer</div>
      <div class="stab" onclick="Studio.switchTab('debugger')" data-tab="debugger">🐛 Debugger</div>
      <div class="stab" onclick="Studio.switchTab('monitor')" data-tab="monitor">📊 Monitor</div>
      <div class="stab" onclick="Studio.switchTab('templates')" data-tab="templates">📁 Templates</div>
      <div class="stab" onclick="Studio.switchTab('variables')" data-tab="variables">🔑 Variables</div>
      <div class="stab" onclick="Studio.switchTab('versions')" data-tab="versions">🔖 Versions</div>
      <div class="stab" onclick="Studio.switchTab('schedule')" data-tab="schedule">⏰ Schedule</div>
    </div>

    <!-- DESIGNER -->
    <div class="tab-content active" id="tab-designer">
      <div id="canvas-wrap">
        <canvas id="grid-cvs"></canvas>
        <svg id="svg-layer" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <marker id="arrowhead" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
              <polygon points="0 0, 8 3, 0 6" fill="#4a5568"/>
            </marker>
            <marker id="arrowhead-sel" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
              <polygon points="0 0, 8 3, 0 6" fill="#63b3ed"/>
            </marker>
          </defs>
        </svg>
        <div id="node-layer"></div>
        <div id="select-box"></div>
        <div id="canvas-toolbar">
          <button class="ct-btn" onclick="Canvas.zoomIn()" title="Zoom In (+)">＋</button>
          <span class="zoom-display" id="zoom-display">100%</span>
          <button class="ct-btn" onclick="Canvas.zoomOut()" title="Zoom Out (-)">－</button>
          <button class="ct-btn" onclick="Canvas.fitView()" title="Fit View (F)">⊡</button>
          <button class="ct-btn" onclick="Canvas.resetView()" title="Reset">↺</button>
          <div style="width:1px;background:var(--border);margin:2px 4px"></div>
          <button class="ct-btn" id="btn-snap" onclick="Canvas.toggleSnap()" title="Grid Snap">⊞ Snap</button>
          <button class="ct-btn" onclick="Nodes.autoLayout()" title="Auto Layout">⟳ Layout</button>
          <button class="ct-btn" onclick="Studio.addStickyNote()" title="Sticky Note">🗒</button>
        </div>
        <div id="minimap"><canvas id="minimap-canvas"></canvas></div>
      </div>
    </div>

    <!-- DEBUGGER -->
    <div class="tab-content" id="tab-debugger">
      <div class="debug-toolbar">
        <button class="tb-btn" onclick="Debugger.stepRun()" title="Step Execute">⏭ Step</button>
        <button class="tb-btn success" onclick="Debugger.fullRun()" title="Run to End">▶ Run</button>
        <button class="tb-btn" onclick="Debugger.clearBreakpoints()" title="Clear Breakpoints">❌ Breakpoints</button>
        <button class="tb-btn" onclick="Debugger.clearTrace()" title="Clear">🗑 Clear</button>
        <span style="margin-left:auto;font-size:11px;color:var(--text-muted)" id="debug-status">No execution</span>
      </div>
      <div style="display:flex;flex:1;overflow:hidden;min-height:0">
        <div style="flex:1;overflow-y:auto;padding:8px" id="debug-trace"></div>
        <div style="width:220px;border-left:1px solid var(--border);overflow-y:auto;padding:8px" id="debug-state">
          <div class="isection">State Snapshot</div>
          <div id="state-json" class="state-viewer">{}</div>
        </div>
      </div>
    </div>

    <!-- MONITOR -->
    <div class="tab-content" id="tab-monitor">
      <div style="overflow-y:auto;flex:1;padding:12px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
          <h3 style="font-size:13px">Execution Monitoring</h3>
          <button class="tb-btn" onclick="Monitor.refresh()" style="font-size:11px">⟳ Refresh</button>
        </div>
        <div class="metric-grid" id="monitor-metrics"></div>
        <div class="isection">Recent Runs</div>
        <div id="monitor-runs"></div>
        <div class="isection">Node Latency</div>
        <div id="monitor-node-stats"></div>
      </div>
    </div>

    <!-- TEMPLATES -->
    <div class="tab-content" id="tab-templates">
      <div style="padding:8px;border-bottom:1px solid var(--border);display:flex;gap:6px;flex-shrink:0">
        <input id="tpl-search" type="text" placeholder="Search templates…" oninput="TemplatesMgr.filter(this.value)" style="flex:1;background:var(--bg-card);border:1px solid var(--border-light);color:var(--text-primary);padding:5px 9px;border-radius:5px;font-size:12px">
        <button class="tb-btn" onclick="TemplatesMgr.saveCurrentAsTemplate()">+ Save</button>
      </div>
      <div style="overflow-y:auto;flex:1;padding:8px" id="templates-grid"></div>
    </div>

    <!-- VARIABLES -->
    <div class="tab-content" id="tab-variables">
      <div style="padding:8px;border-bottom:1px solid var(--border);display:flex;gap:6px;flex-shrink:0">
        <select id="var-scope" style="background:var(--bg-card);border:1px solid var(--border-light);color:var(--text-primary);padding:5px 9px;border-radius:5px;font-size:12px">
          <option value="workflow">Workflow Variables</option>
          <option value="global">Global Variables</option>
          <option value="secrets">Secrets</option>
        </select>
        <button class="tb-btn primary" onclick="VarsMgr.showAdd()">+ Add</button>
      </div>
      <div style="overflow-y:auto;flex:1;padding:8px" id="vars-list"></div>
    </div>

    <!-- VERSIONS -->
    <div class="tab-content" id="tab-versions">
      <div style="padding:8px;border-bottom:1px solid var(--border);display:flex;gap:6px;flex-shrink:0">
        <button class="tb-btn primary" onclick="VersionsMgr.createVersion()">🔖 Save Version</button>
        <button class="tb-btn" onclick="VersionsMgr.refresh()">⟳ Refresh</button>
      </div>
      <div style="overflow-y:auto;flex:1;padding:8px" id="versions-list"></div>
    </div>

    <!-- SCHEDULE -->
    <div class="tab-content" id="tab-schedule">
      <div style="padding:8px;border-bottom:1px solid var(--border);display:flex;gap:6px;flex-shrink:0">
        <button class="tb-btn primary" onclick="ScheduleMgr.showAdd()">+ Add Schedule</button>
        <button class="tb-btn" onclick="ScheduleMgr.refresh()">⟳ Refresh</button>
      </div>
      <div style="overflow-y:auto;flex:1;padding:8px" id="schedule-list"></div>
    </div>
  </div>

  <!-- RIGHT PANEL (Inspector) -->
  <div id="right-panel">
    <div class="right-resize" id="right-resize"></div>
    <div id="inspector-tabs">
      <div class="itab active" onclick="Inspector.switchTab('general')" data-itab="general">General</div>
      <div class="itab" onclick="Inspector.switchTab('config')" data-itab="config">Config</div>
<<<<<<< HEAD
      <div class="itab" onclick="Inspector.switchTab('agent-cfg')" data-itab="agent-cfg" id="itab-agent-cfg" style="display:none;color:#22d3ee">⚙ Agent</div>
      <div class="itab" onclick="Inspector.switchTab('exec')" data-itab="exec">Exec</div>
=======
      <div class="itab" onclick="Inspector.switchTab('exec')" data-itab="exec">Execution</div>
>>>>>>> origin/main
      <div class="itab" onclick="Inspector.switchTab('output')" data-itab="output">Output</div>
    </div>
    <div id="inspector-body">
      <p class="no-sel">Select a node to inspect it</p>
    </div>
  </div>

</div><!-- /main -->
</div><!-- /app -->

<!-- Notification area -->
<div id="notify"></div>

<script>
// ════════════════════════════════════════════════════════════════════════════
// NODE CATALOG
// ════════════════════════════════════════════════════════════════════════════
const NODE_CATALOG = [
  {group:"Agent",color:"#1e3a5f",types:[
    {type:"agent",           label:"Agent",          icon:"🤖"},
    {type:"planner_agent",   label:"Planner Agent",  icon:"📋"},
    {type:"research_agent",  label:"Research Agent", icon:"🔬"},
    {type:"developer_agent", label:"Dev Agent",      icon:"💻"},
    {type:"reviewer_agent",  label:"Reviewer Agent", icon:"✅"},
    {type:"architect_agent", label:"Architect Agent",icon:"🏗"},
    {type:"custom_agent",    label:"Custom Agent",   icon:"⚙"},
  ]},
  {group:"MCP",color:"#065666",types:[
    {type:"mcp_tool",    label:"MCP Tool",     icon:"🔌"},
    {type:"mcp_server",  label:"MCP Server",   icon:"🖥"},
    {type:"mcp_workflow",label:"MCP Workflow", icon:"🔗"},
  ]},
  {group:"Tools",color:"#7b341e",types:[
    {type:"api_tool",      label:"API Call",       icon:"🌐"},
    {type:"python_tool",   label:"Python Script",  icon:"🐍"},
    {type:"shell_tool",    label:"Shell Command",  icon:"💲"},
    {type:"database_tool", label:"Database Query", icon:"🗄"},
    {type:"file_tool",     label:"File Operation", icon:"📁"},
    {type:"search_tool",   label:"Search",         icon:"🔎"},
    {type:"custom_tool",   label:"Custom Tool",    icon:"🔧"},
  ]},
  {group:"Memory",color:"#521b41",types:[
    {type:"memory_retrieve",label:"Retrieve Memory", icon:"📤"},
    {type:"memory_store",   label:"Store Memory",    icon:"📥"},
    {type:"memory_update",  label:"Update Memory",   icon:"✏"},
    {type:"memory_semantic",label:"Semantic Search", icon:"🧠"},
    {type:"memory_episodic",label:"Episodic Search", icon:"📚"},
  ]},
  {group:"RAG",color:"#1d4044",types:[
    {type:"rag_retrieval",    label:"RAG Retrieval",   icon:"🔍"},
    {type:"rag_query_expand", label:"Query Expansion", icon:"📡"},
    {type:"rag_reranker",     label:"Reranker",        icon:"📊"},
    {type:"rag_context_builder",label:"Context Builder",icon:"📄"},
    {type:"rag_citation",     label:"Citation Builder",icon:"📎"},
  ]},
  {group:"Logic",color:"#2d3748",types:[
    {type:"condition",label:"Condition",       icon:"⚡"},
    {type:"switch",   label:"Switch",          icon:"🔀"},
    {type:"router",   label:"Router",          icon:"🔄"},
    {type:"if_else",  label:"If / Else",       icon:"❓"},
    {type:"parallel", label:"Parallel Branch", icon:"⫸"},
    {type:"merge",    label:"Merge",           icon:"⫶"},
    {type:"loop",     label:"Loop",            icon:"🔁"},
    {type:"iterator", label:"Iterator",        icon:"📌"},
  ]},
  {group:"Human-Loop",color:"#744210",types:[
    {type:"approval",   label:"Approval Gate", icon:"✋"},
    {type:"review",     label:"Review & Edit", icon:"👁"},
    {type:"feedback",   label:"Feedback",      icon:"💬"},
    {type:"manual_task",label:"Manual Task",   icon:"📝"},
  ]},
  {group:"Events",color:"#2c5f2e",types:[
    {type:"file_arrival",  label:"File Arrival",   icon:"📂"},
    {type:"webhook",       label:"Webhook",         icon:"🪝"},
    {type:"schedule_event",label:"Schedule Trigger",icon:"⏰"},
    {type:"db_change",     label:"DB Change",       icon:"🔔"},
    {type:"custom_event",  label:"Custom Event",    icon:"📡"},
  ]},
  {group:"Flow",color:"#276749",types:[
    {type:"start",    label:"Start",    icon:"▶",  color:"#276749"},
    {type:"end",      label:"End",      icon:"■",  color:"#742a2a"},
    {type:"llm",      label:"LLM Call", icon:"💬", color:"#44337a"},
    {type:"code",     label:"Code",     icon:"📟", color:"#1a365d"},
    {type:"transform",label:"Transform",icon:"⚙",  color:"#1a365d"},
  ]},
<<<<<<< HEAD
  {group:"CAE Agents",color:"#0e4d4d",types:[
    {type:"cae_assistant",      label:"CAE Assistant",      icon:"🎯", color:"#1e3a5f"},
    {type:"ansa_agent",         label:"ANSA Pre-processing", icon:"🔧", color:"#065666"},
    {type:"ansa_coder_agent",   label:"ANSA Coder",          icon:"💻", color:"#065666"},
    {type:"animator_agent",     label:"Animator / Post-proc",icon:"🎬", color:"#7b341e"},
    {type:"correlation_agent",  label:"Correlation",         icon:"📊", color:"#521b41"},
    {type:"rear_crash_expert",  label:"Rear Crash Expert",   icon:"🚗", color:"#742a2a"},
    {type:"frontal_crash_expert",label:"Frontal Crash Expert",icon:"💥",color:"#742a2a"},
    {type:"model_study_agent",  label:"Model Study",         icon:"🔬", color:"#1d4044"},
    {type:"hpc_agent",          label:"HPC Infrastructure",  icon:"🖥", color:"#7c2d12"},
  ]},
=======
>>>>>>> origin/main
];

const NODE_PORTS = {
  start:{in:[],out:["output"]}, end:{in:["input"],out:[]},
  llm:{in:["input"],out:["output"]}, code:{in:["input"],out:["output","error"]},
  transform:{in:["input"],out:["output"]}, note:{in:[],out:[]},
  agent:{in:["input"],out:["output","error"]},
  planner_agent:{in:["input"],out:["plan","error"]},
  research_agent:{in:["input"],out:["findings","error"]},
  developer_agent:{in:["input"],out:["code","error"]},
  reviewer_agent:{in:["input"],out:["approved","rejected"]},
  architect_agent:{in:["input"],out:["design","error"]},
  custom_agent:{in:["input"],out:["output","error"]},
  mcp_tool:{in:["input"],out:["output","error"]},
  mcp_server:{in:["input"],out:["output"]},
  mcp_workflow:{in:["input"],out:["output","error"]},
  api_tool:{in:["input"],out:["output","error"]},
  python_tool:{in:["input"],out:["output","error"]},
  shell_tool:{in:["input"],out:["output","error"]},
  database_tool:{in:["input"],out:["rows","error"]},
  file_tool:{in:["input"],out:["output","error"]},
  search_tool:{in:["input"],out:["results","error"]},
  custom_tool:{in:["input"],out:["output","error"]},
  memory_retrieve:{in:["input"],out:["output"]},
  memory_store:{in:["input"],out:["output"]},
  memory_update:{in:["input"],out:["output"]},
  memory_semantic:{in:["input"],out:["results"]},
  memory_episodic:{in:["input"],out:["results"]},
  rag_retrieval:{in:["input"],out:["context","error"]},
  rag_query_expand:{in:["input"],out:["queries"]},
  rag_reranker:{in:["input","queries"],out:["reranked"]},
  rag_context_builder:{in:["input"],out:["context"]},
  rag_citation:{in:["input"],out:["cited"]},
  condition:{in:["input"],out:["true","false"]},
  switch:{in:["input"],out:["case_1","case_2","case_3","default"]},
  router:{in:["input"],out:["route_a","route_b","route_c"]},
  if_else:{in:["input"],out:["then","else"]},
  parallel:{in:["input"],out:["branch_1","branch_2","branch_3"]},
  merge:{in:["input_1","input_2","input_3"],out:["merged"]},
  loop:{in:["input"],out:["continue","done"]},
  iterator:{in:["input"],out:["item","done"]},
  approval:{in:["input"],out:["approved","rejected"]},
  review:{in:["input"],out:["accepted","revised"]},
  feedback:{in:["input"],out:["output"]},
  manual_task:{in:["input"],out:["done","skipped"]},
  file_arrival:{in:[],out:["triggered"]},
  webhook:{in:[],out:["payload"]},
  schedule_event:{in:[],out:["triggered"]},
  db_change:{in:[],out:["payload"]},
  custom_event:{in:[],out:["payload"]},
<<<<<<< HEAD
  cae_assistant:{in:["input"],out:["result","error"]},
  ansa_agent:{in:["task"],out:["result","error"]},
  ansa_coder_agent:{in:["task"],out:["script","error"]},
  animator_agent:{in:["task"],out:["result","error"]},
  correlation_agent:{in:["task"],out:["score","error"]},
  rear_crash_expert:{in:["task"],out:["verdict","error"]},
  frontal_crash_expert:{in:["task"],out:["verdict","error"]},
  model_study_agent:{in:["task"],out:["study","error"]},
  hpc_agent:{in:["task"],out:["result","error"]},
=======
>>>>>>> origin/main
};

function getNodeDef(type){
  for(const g of NODE_CATALOG){
    const t=g.types.find(x=>x.type===type);
    if(t) return {...t, color:t.color||g.color};
  }
  return {type,label:type,icon:"◉",color:"#2d3748"};
}
function getPortDef(type){
  return NODE_PORTS[type]||{in:["input"],out:["output"]};
}

// ════════════════════════════════════════════════════════════════════════════
// STATE
// ════════════════════════════════════════════════════════════════════════════
let nodes=[], edges=[], groups=[], stickyNotes=[];
let selectedIds=new Set();
let currentWorkflowId=null;
let debugMode=false;
let breakpoints=new Set();
let undoStack=[], redoStack=[];
let connectingFrom=null;
let previewPath=null;
let availableTools=[], availableAgents=[], availableMcpServers=[], availableModels=[];
let availableMcpTools={};
let lastSelectedNode=null;
let currentInspectorTab='general';

const wrap=()=>document.getElementById('canvas-wrap');
const svgEl=()=>document.getElementById('svg-layer');
const nodeLayer=()=>document.getElementById('node-layer');

// ════════════════════════════════════════════════════════════════════════════
// CANVAS ENGINE
// ════════════════════════════════════════════════════════════════════════════
const Canvas=(()=>{
  let pan={x:0,y:0}, scale=1, snapEnabled=true;
  let isPanning=false, panStart={x:0,y:0};

  function screenToCanvas(sx,sy){
    const r=wrap().getBoundingClientRect();
    return{x:(sx-r.left-pan.x)/scale, y:(sy-r.top-pan.y)/scale};
  }
  function canvasToScreen(cx,cy){
    return{x:cx*scale+pan.x, y:cy*scale+pan.y};
  }
  function snapCoord(v){
    if(!snapEnabled) return v;
    const g=20;
    return Math.round(v/g)*g;
  }
  function applyTransform(){
    nodeLayer().style.transform=`translate(${pan.x}px,${pan.y}px) scale(${scale})`;
    nodeLayer().style.transformOrigin='0 0';
    document.getElementById('zoom-display').textContent=Math.round(scale*100)+'%';
    drawGrid(); renderAllEdges(); updateMinimap();
  }
  function drawGrid(){
    const c=document.getElementById('grid-cvs');
    const w=wrap(); if(!w) return;
    c.width=w.clientWidth; c.height=w.clientHeight;
    const ctx=c.getContext('2d');
    ctx.clearRect(0,0,c.width,c.height);
    const step=24*scale, ox=pan.x%step, oy=pan.y%step;
    ctx.strokeStyle='rgba(255,255,255,0.035)';
    ctx.lineWidth=1;
    for(let x=ox;x<c.width;x+=step){
      ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,c.height);ctx.stroke();
    }
    for(let y=oy;y<c.height;y+=step){
      ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(c.width,y);ctx.stroke();
    }
    // Major grid
    ctx.strokeStyle='rgba(255,255,255,0.05)';
    const mstep=step*5;
    const mox=pan.x%mstep, moy=pan.y%mstep;
    for(let x=mox;x<c.width;x+=mstep){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,c.height);ctx.stroke();}
    for(let y=moy;y<c.height;y+=mstep){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(c.width,y);ctx.stroke();}
  }
  function updateMinimap(){
    const mc=document.getElementById('minimap-canvas');
    if(!mc||!nodes.length) return;
    const ctx=mc.getContext('2d');
    const mw=mc.offsetWidth, mh=mc.offsetHeight;
    mc.width=mw; mc.height=mh;
    ctx.clearRect(0,0,mw,mh);
    ctx.fillStyle='rgba(30,41,59,0.8)';
    ctx.fillRect(0,0,mw,mh);
    const xs=nodes.map(n=>n.x), ys=nodes.map(n=>n.y);
    const minX=Math.min(...xs)-20, minY=Math.min(...ys)-20;
    const maxX=Math.max(...xs)+200, maxY=Math.max(...ys)+100;
    const scx=mw/(maxX-minX||1), scy=mh/(maxY-minY||1);
    const sc=Math.min(scx,scy)*0.85;
    const ox=(mw-(maxX-minX)*sc)/2, oy=(mh-(maxY-minY)*sc)/2;
    // edges
    ctx.strokeStyle='rgba(74,85,104,0.6)'; ctx.lineWidth=1;
    edges.forEach(e=>{
      const sn=nodes.find(x=>x.id===e.source), tn=nodes.find(x=>x.id===e.target);
      if(!sn||!tn) return;
      ctx.beginPath();
      ctx.moveTo((sn.x-minX)*sc+ox,(sn.y-minY)*sc+oy);
      ctx.lineTo((tn.x-minX)*sc+ox,(tn.y-minY)*sc+oy);
      ctx.stroke();
    });
    // nodes
    nodes.forEach(n=>{
      const def=getNodeDef(n.type);
      ctx.fillStyle=def.color+'cc';
      const nx=(n.x-minX)*sc+ox, ny=(n.y-minY)*sc+oy;
      ctx.fillRect(nx,ny,30*sc,18*sc);
    });
    // viewport rect
    const vw=wrap().clientWidth, vh=wrap().clientHeight;
    const vx=-pan.x/scale, vy=-pan.y/scale;
    ctx.strokeStyle='rgba(99,179,237,0.5)'; ctx.lineWidth=1.5;
    ctx.strokeRect((vx-minX)*sc+ox,(vy-minY)*sc+oy,(vw/scale)*sc,(vh/scale)*sc);
  }
  function zoomIn(){scale=Math.min(2.5,scale*1.2);applyTransform();}
  function zoomOut(){scale=Math.max(0.15,scale/1.2);applyTransform();}
  function fitView(){
    if(!nodes.length){pan={x:0,y:0};scale=1;applyTransform();return;}
    const xs=nodes.map(n=>n.x), ys=nodes.map(n=>n.y);
    const minX=Math.min(...xs)-60, minY=Math.min(...ys)-60;
    const maxX=Math.max(...xs)+220, maxY=Math.max(...ys)+120;
    const w=wrap().clientWidth, h=wrap().clientHeight;
    scale=Math.min(2,Math.min(w/(maxX-minX),h/(maxY-minY)))*0.88;
    pan={x:(w-(maxX+minX)*scale)/2, y:(h-(maxY+minY)*scale)/2};
    applyTransform();
  }
  function resetView(){pan={x:0,y:0};scale=1;applyTransform();}
  function toggleSnap(){
    snapEnabled=!snapEnabled;
    document.getElementById('btn-snap').classList.toggle('active',snapEnabled);
    notify(snapEnabled?'Grid snap ON':'Grid snap OFF','info');
  }
  function getPan(){return pan;}
  function getScale(){return scale;}
  function setPan(p){pan=p;}
  function setScale(s){scale=s;}
  function initPanZoom(){
    const c=wrap();
    // Wheel zoom
    c.addEventListener('wheel',e=>{
      e.preventDefault();
      const factor=e.deltaY<0?1.1:0.9;
      const r=c.getBoundingClientRect();
      const mx=e.clientX-r.left, my=e.clientY-r.top;
      pan.x=mx-(mx-pan.x)*factor;
      pan.y=my-(my-pan.y)*factor;
      scale=Math.max(0.15,Math.min(2.5,scale*factor));
      applyTransform();
    },{passive:false});
    // Middle-button or Alt+drag pan
    c.addEventListener('mousedown',e=>{
      if(e.button===1||(e.button===0&&e.altKey)){
        isPanning=true; panStart={x:e.clientX-pan.x,y:e.clientY-pan.y};
        c.classList.add('panning');
        const stop=()=>{isPanning=false;c.classList.remove('panning');
          document.removeEventListener('mousemove',doPan);document.removeEventListener('mouseup',stop);};
        const doPan=e2=>{if(!isPanning)return;pan.x=e2.clientX-panStart.x;pan.y=e2.clientY-panStart.y;applyTransform();};
        document.addEventListener('mousemove',doPan);
        document.addEventListener('mouseup',stop,{once:true});
        e.preventDefault();
      }
    });
    window.addEventListener('resize',()=>{drawGrid();renderAllEdges();updateMinimap();});
  }
  return{screenToCanvas,canvasToScreen,snapCoord,applyTransform,drawGrid,updateMinimap,
         zoomIn,zoomOut,fitView,resetView,toggleSnap,
         getPan,getScale,setPan,setScale,initPanZoom};
})();

// ════════════════════════════════════════════════════════════════════════════
// NODE MANAGER
// ════════════════════════════════════════════════════════════════════════════
const Nodes=(()=>{
  let dragNodeId=null, dragStart=null, nodeStart=null, dragStarted=false;

  function renderAll(){
    const nl=nodeLayer(); nl.innerHTML='';
    nodes.forEach(n=>render(n));
    Canvas.applyTransform();
  }

  function render(n){
    const def=getNodeDef(n.type);
    const ports=getPortDef(n.type);
    const el=document.createElement('div');
    el.className='flow-node'+(selectedIds.has(n.id)?' selected':'');
    el.id='nd-'+n.id;
    el.style.left=n.x+'px';
    el.style.top=n.y+'px';
    if(n.color) el.style.borderColor=n.color;
    if(breakpoints.has(n.id)) el.classList.add('breakpoint');

    // Breakpoint dot
    const bp=document.createElement('div');
    bp.className='fn-bp';
    el.appendChild(bp);

    // Header
    const hdr=document.createElement('div');
    hdr.className='fn-header';
    hdr.style.background=(n.color||def.color)+'55';
    hdr.innerHTML=`<span style="font-size:14px">${def.icon}</span><span class="fn-title">${esc(n.label)}</span>`;
    // Actions
    const acts=document.createElement('div');
    acts.className='fn-actions';
    const bpBtn=document.createElement('button');
    bpBtn.className='fn-icon-btn'; bpBtn.title='Toggle Breakpoint';
    bpBtn.textContent=breakpoints.has(n.id)?'🔴':'⚪';
    bpBtn.onclick=e=>{e.stopPropagation();toggleBreakpoint(n.id);};
    const delBtn=document.createElement('button');
    delBtn.className='fn-icon-btn'; delBtn.title='Delete node (Del)'; delBtn.textContent='✕';
    delBtn.onclick=e=>{e.stopPropagation();deleteNode(n.id);};
    acts.appendChild(bpBtn); acts.appendChild(delBtn);
    hdr.appendChild(acts); el.appendChild(hdr);

    // Body (summary)
    const body=document.createElement('div');
    body.className='fn-body';
    body.textContent=getNodeSummary(n);
    el.appendChild(body);

    // Status bar
    const st=document.createElement('div');
    st.className='fn-status'; el.appendChild(st);

    // Input ports
    ports.in.forEach((p,i)=>{
      const portEl=document.createElement('div');
      portEl.className='port in';
      portEl.style.top=(36+i*22)+'px';
      portEl.title=p;
      portEl.dataset.nid=n.id; portEl.dataset.pname=p; portEl.dataset.ptype='in';
      portEl.addEventListener('mousedown',onPortDown);
      el.appendChild(portEl);
      if(p!=='input'){
        const lbl=document.createElement('span');
        lbl.className='port-lbl in-lbl'; lbl.textContent=p;
        lbl.style.top=(36+i*22)+'px'; lbl.style.left='12px';
        el.appendChild(lbl);
      }
    });
    // Output ports
    ports.out.forEach((p,i)=>{
      const portEl=document.createElement('div');
      portEl.className='port out';
      portEl.style.top=(36+i*22)+'px';
      portEl.title=p;
      portEl.dataset.nid=n.id; portEl.dataset.pname=p; portEl.dataset.ptype='out';
      portEl.addEventListener('mousedown',onPortDown);
      el.appendChild(portEl);
      if(p!=='output'){
        const lbl=document.createElement('span');
        lbl.className='port-lbl out-lbl'; lbl.textContent=p;
        lbl.style.top=(36+i*22)+'px'; lbl.style.right='12px';
        el.appendChild(lbl);
      }
    });

    // Drag & click
    el.addEventListener('mousedown',e=>{
      if(e.target.classList.contains('port')||e.target.classList.contains('fn-icon-btn')) return;
      e.stopPropagation();
      dragNodeId=n.id;
      dragStart={x:e.clientX,y:e.clientY};
      nodeStart={...n};
      dragStarted=false;
      const onMove=ev=>{
        const dx=(ev.clientX-dragStart.x)/Canvas.getScale();
        const dy=(ev.clientY-dragStart.y)/Canvas.getScale();
        if(!dragStarted&&(Math.abs(dx)>3||Math.abs(dy)>3)){
          dragStarted=true;
          pushUndo();
        }
        if(dragStarted){
          if(selectedIds.size>1&&selectedIds.has(n.id)){
            // Move all selected nodes
            const ddx=(ev.clientX-dragStart.x)/Canvas.getScale();
            const ddy=(ev.clientY-dragStart.y)/Canvas.getScale();
            nodes.forEach(nd=>{
              if(selectedIds.has(nd.id)){
                nd.x=Canvas.snapCoord(nd._dragOx+ddx);
                nd.y=Canvas.snapCoord(nd._dragOy+ddy);
                const el2=document.getElementById('nd-'+nd.id);
                if(el2){el2.style.left=nd.x+'px';el2.style.top=nd.y+'px';}
              }
            });
          } else {
            n.x=Canvas.snapCoord(nodeStart.x+(ev.clientX-dragStart.x)/Canvas.getScale());
            n.y=Canvas.snapCoord(nodeStart.y+(ev.clientY-dragStart.y)/Canvas.getScale());
            el.style.left=n.x+'px'; el.style.top=n.y+'px';
          }
          renderAllEdges();
        }
      };
      const onUp=()=>{
        document.removeEventListener('mousemove',onMove);
        dragNodeId=null;
      };
      // Save drag offsets for multi-select
      if(selectedIds.size>1&&selectedIds.has(n.id)){
        nodes.forEach(nd=>{if(selectedIds.has(nd.id)){nd._dragOx=nd.x;nd._dragOy=nd.y;}});
      }
      document.addEventListener('mousemove',onMove);
      document.addEventListener('mouseup',onUp,{once:true});
    });
    el.addEventListener('click',e=>{
      if(e.target.classList.contains('port')||e.target.classList.contains('fn-icon-btn')) return;
      if(!e.shiftKey) selectedIds.clear();
      selectedIds.add(n.id);
      lastSelectedNode=n;
      updateSelectionClasses();
      Inspector.show(n);
    });
    el.addEventListener('dblclick',e=>{
      if(e.target.classList.contains('port')||e.target.classList.contains('fn-icon-btn')) return;
      Inspector.show(n);
      Studio.switchTab('designer');
    });
    nodeLayer().appendChild(el);
  }

  function getNodeSummary(n){
    const cfg=n.config||{};
    switch(n.type){
      case 'agent':case'planner_agent':case'research_agent':case'developer_agent':
      case'architect_agent':case'custom_agent':case'reviewer_agent':
        return cfg.system_prompt?cfg.system_prompt.slice(0,45)+'…':'No prompt set';
      case'llm': return `Model: ${cfg.model||'default'}`;
      case'condition':case'if_else': return cfg.expression?cfg.expression.slice(0,35)+'…':'';
      case'code':case'python_tool':case'custom_tool': return 'Python code block';
      case'tool':case'shell_tool': return cfg.tool_name||cfg.command||'';
      case'mcp':case'mcp_tool': return cfg.tool_name?`${cfg.tool_name}`:'No tool';
      case'api_tool': return cfg.url?cfg.url.slice(0,35):'No URL';
      case'database_tool': return cfg.query?cfg.query.slice(0,35):'No query';
      case'rag_retrieval':case'rag': return `top_k: ${cfg.top_k||5}`;
      case'memory_retrieve': return `key: ${cfg.key||'?'}`;
      case'memory_store': return `key: ${cfg.key||'?'}`;
      case'approval': return cfg.message?cfg.message.slice(0,40):'';
      case'switch': return cfg.expression?cfg.expression.slice(0,35):'';
      case'loop': return `max: ${cfg.max_iterations||10}`;
      case'webhook': return cfg.path||'';
      case'file_arrival': return cfg.path||'';
<<<<<<< HEAD
      case'cae_assistant': return '🎯 Orchestrator → 7 specialists';
      case'ansa_agent': return '🔧 '+( cfg.description||'Pre-processing');
      case'ansa_coder_agent': return '💻 '+(cfg.description||'Scripting');
      case'animator_agent': return '🎬 '+(cfg.description||'Post-processing');
      case'correlation_agent': return '📊 '+(cfg.description||'CORA scoring');
      case'rear_crash_expert': return '🚗 '+(cfg.description||'FMVSS 301 / RCAR');
      case'frontal_crash_expert': return '💥 '+(cfg.description||'NCAP / IIHS');
      case'model_study_agent': return '🔬 '+(cfg.description||'DoE / Sensitivity');
      case'hpc_agent': return '🖥 '+(cfg.description||'HPC / SSH / Slurm');
=======
>>>>>>> origin/main
      default: return n.label||'';
    }
  }

  function toggleBreakpoint(nodeId){
    if(breakpoints.has(nodeId)) breakpoints.delete(nodeId);
    else breakpoints.add(nodeId);
    const el=document.getElementById('nd-'+nodeId);
    if(el){
      el.classList.toggle('breakpoint',breakpoints.has(nodeId));
      const bpBtn=el.querySelector('.fn-icon-btn');
      if(bpBtn) bpBtn.textContent=breakpoints.has(nodeId)?'🔴':'⚪';
    }
    notify(breakpoints.has(nodeId)?'Breakpoint set':'Breakpoint cleared','info');
  }

  function addNode(type,x,y){
    const def=getNodeDef(type);
    const n={
      id:'n-'+Date.now()+'-'+Math.floor(Math.random()*1000),
      type,label:def.label,
      x:Canvas.snapCoord(x-74),y:Canvas.snapCoord(y-35),
      config:defaultConfig(type),color:'',group_id:'',collapsed:false,note:'',
    };
    pushUndo();
    nodes.push(n);
    render(n);
    Canvas.applyTransform();
    selectedIds.clear();
    selectedIds.add(n.id);
    lastSelectedNode=n;
    updateSelectionClasses();
    Inspector.show(n);
    setStatus(`Added: ${def.label}`);
    return n;
  }

  function defaultConfig(type){
    const defs={
      agent:{system_prompt:'You are a helpful AI assistant.',model:'',agent_id:'',temperature:0.7,on_error:'continue'},
<<<<<<< HEAD
      cae_assistant:{agent_id:'cae_assistant',model:'',temperature:0.3,on_error:'continue',description:'CAE orchestrator — delegates to specialist agents'},
      ansa_agent:{agent_id:'ansa_agent',model:'',temperature:0.1,on_error:'continue',description:'ANSA pre-processing: geometry, meshing, connections, deck export'},
      ansa_coder_agent:{agent_id:'ansa_coder_agent',model:'',temperature:0.15,on_error:'continue',description:'ANSA Python/MPython scripting and batch automation'},
      animator_agent:{agent_id:'animator_agent',model:'',temperature:0.1,on_error:'continue',description:'Post-processing: energy balance, results, animations'},
      correlation_agent:{agent_id:'correlation_agent',model:'',temperature:0.2,on_error:'continue',description:'Test vs simulation correlation — CORA / ISO 18571 scoring'},
      rear_crash_expert:{agent_id:'rear_crash_expert',model:'',temperature:0.2,on_error:'continue',description:'FMVSS 301, RCAR, ECE R32, AZT — rear impact regulatory assessment'},
      frontal_crash_expert:{agent_id:'frontal_crash_expert',model:'',temperature:0.2,on_error:'continue',description:'Euro NCAP, IIHS, FMVSS 208 — frontal impact regulatory assessment'},
      model_study_agent:{agent_id:'model_study_agent',model:'',temperature:0.3,on_error:'continue',description:'Sensitivity analysis, DoE, model validation, robustness'},
      hpc_agent:{agent_id:'hpc_agent',model:'',temperature:0.1,on_error:'continue',description:'HPC/Linux/Cloud: SSH, Slurm/PBS/LSF job management, file transfer, GPU monitoring'},
=======
>>>>>>> origin/main
      planner_agent:{system_prompt:'Create a detailed step-by-step plan.',model:'',on_error:'continue'},
      research_agent:{system_prompt:'Research and synthesize information.',model:'',on_error:'continue'},
      developer_agent:{system_prompt:'Write clean, working code.',model:'',on_error:'continue'},
      reviewer_agent:{system_prompt:'Review and approve or reject.',model:'',on_error:'continue'},
      architect_agent:{system_prompt:'Design scalable system architectures.',model:'',on_error:'continue'},
      custom_agent:{system_prompt:'',model:'',agent_id:'',on_error:'continue'},
      llm:{model:'',system_prompt:'',temperature:0.7,on_error:'continue'},
      code:{code:'# state dict available\nresult = state.get("current_output","")',on_error:'continue'},
      python_tool:{code:'# state dict available\nresult = state.get("current_output","")',on_error:'continue'},
      custom_tool:{code:'# custom tool code\nresult = state.get("current_output","")',on_error:'continue'},
      transform:{transform:'result = state.get("current_output","")'},
      api_tool:{url:'',method:'GET',headers:'{}',body:'',timeout:30,on_error:'continue'},
      shell_tool:{command:'',on_error:'continue'},
      database_tool:{query:'',on_error:'continue'},
      file_tool:{operation:'read',path:'',on_error:'continue'},
      search_tool:{query:'{{current_output}}',top_k:5,workspace:'',on_error:'continue'},
      mcp_tool:{server_id:'',tool_name:'',args_template:'{}',on_error:'continue'},
      mcp:{server_id:'',tool_name:'',args_template:'{}',on_error:'continue'},
      mcp_server:{server_id:''},
      mcp_workflow:{workflow_id:''},
      memory_retrieve:{key:'workflow_memory'},
      memory_store:{key:'workflow_memory',value:'{{current_output}}'},
      memory_update:{key:'workflow_memory',value:'{{current_output}}'},
      memory_semantic:{query:'{{current_output}}',top_k:5},
      memory_episodic:{query:'{{current_output}}',top_k:5},
      rag_retrieval:{top_k:5,workspace:'',query:'{{current_output}}',on_error:'continue'},
      rag_query_expand:{expand_count:3},
      rag_reranker:{top_k:5},
      rag_context_builder:{prefix:'Context:\n',max_length:2000,suffix:''},
      rag_citation:{},
      condition:{expression:'len(state.get("current_output","")) > 0',on_error:'continue'},
      if_else:{expression:'len(state.get("current_output","")) > 0'},
      switch:{expression:'state.get("current_output","")'},
      router:{routes:'{}'},
      parallel:{branches:3},
      merge:{strategy:'last'},
      loop:{continue_condition:'state["loop_count"] < 3',max_iterations:10},
      iterator:{items_key:'items'},
      approval:{message:'Please review and approve this step.',timeout_minutes:60},
      review:{instructions:'Please review the output.',timeout_minutes:120},
      feedback:{prompt:'Please provide feedback:'},
      manual_task:{description:'Complete this manual task.',assignee:''},
      file_arrival:{path:'',pattern:'*'},
      webhook:{path:'/webhook',method:'POST'},
      schedule_event:{cron:'0 9 * * *'},
      db_change:{table:'',operation:'any'},
      custom_event:{event_name:''},
      start:{},end:{},note:{text:''},
    };
    return JSON.parse(JSON.stringify(defs[type]||{}));
  }

  function deleteNode(nodeId){
    pushUndo();
    nodes=nodes.filter(n=>n.id!==nodeId);
    edges=edges.filter(e=>e.source!==nodeId&&e.target!==nodeId);
    selectedIds.delete(nodeId);
    if(lastSelectedNode&&lastSelectedNode.id===nodeId) lastSelectedNode=null;
    renderAll();
    Inspector.clear();
    setStatus('Node deleted');
  }

  function deleteSelected(){
    if(!selectedIds.size) return;
    pushUndo();
    const ids=[...selectedIds];
    nodes=nodes.filter(n=>!ids.includes(n.id));
    edges=edges.filter(e=>!ids.includes(e.source)&&!ids.includes(e.target));
    selectedIds.clear(); lastSelectedNode=null;
    renderAll();
    Inspector.clear();
    notify(`Deleted ${ids.length} node(s)`,'info');
  }

  function updateSelectionClasses(){
    document.querySelectorAll('.flow-node').forEach(el=>{
      const id=el.id.replace('nd-','');
      el.classList.toggle('selected',selectedIds.size===1&&selectedIds.has(id));
      el.classList.toggle('multi-selected',selectedIds.size>1&&selectedIds.has(id));
    });
  }

  function autoLayout(){
    if(!nodes.length) return;
    pushUndo();
    // Topological BFS layout
    const startNodes=nodes.filter(n=>n.type==='start');
    const adj={};
    edges.forEach(e=>{ (adj[e.source]=adj[e.source]||[]).push(e.target); });
    const levels={};
    const bfs=[(startNodes[0]||nodes[0]).id];
    const visited=new Set();
    let level=0;
    while(bfs.length){
      const next=[];
      bfs.forEach(id=>{
        if(visited.has(id)) return;
        visited.add(id); levels[id]=level;
        (adj[id]||[]).forEach(tid=>next.push(tid));
      });
      bfs.length=0; bfs.push(...next); level++;
    }
    // Position by level
    const levelNodes={};
    nodes.forEach(n=>{
      const l=levels[n.id]??level++;
      (levelNodes[l]=levelNodes[l]||[]).push(n);
    });
    const hGap=240, vGap=120;
    Object.entries(levelNodes).forEach(([l,ns])=>{
      const totalH=(ns.length-1)*vGap;
      ns.forEach((n,i)=>{
        n.x=parseInt(l)*hGap+80;
        n.y=i*vGap+(400-totalH)/2;
      });
    });
    renderAll();
    setTimeout(Canvas.fitView,50);
    notify('Auto layout applied','info');
  }

  function copySelected(){
    if(!selectedIds.size) return;
    window._clipboard=nodes.filter(n=>selectedIds.has(n.id)).map(n=>JSON.parse(JSON.stringify(n)));
    notify(`Copied ${window._clipboard.length} node(s)`,'info');
  }

  function pasteClipboard(){
    if(!window._clipboard||!window._clipboard.length) return;
    pushUndo();
    const newIds={};
    window._clipboard.forEach(n=>{
      const newId='n-'+Date.now()+'-'+Math.floor(Math.random()*9999);
      newIds[n.id]=newId;
      const copy={...JSON.parse(JSON.stringify(n)),id:newId,x:n.x+40,y:n.y+40};
      nodes.push(copy);
    });
    selectedIds.clear();
    Object.values(newIds).forEach(id=>selectedIds.add(id));
    renderAll();
    notify(`Pasted ${window._clipboard.length} node(s)`,'info');
  }

  function setNodeStatus(nodeId, status){
    const el=document.getElementById('nd-'+nodeId);
    if(!el) return;
    el.classList.remove('running','done-node','error-node');
    const st=el.querySelector('.fn-status');
    if(st){st.className='fn-status';st.classList.add(status);}
    if(status==='running') el.classList.add('running');
    else if(status==='success') el.classList.add('done-node');
    else if(status==='error') el.classList.add('error-node');
  }

  function clearNodeStatuses(){
    document.querySelectorAll('.flow-node').forEach(el=>{
      el.classList.remove('running','done-node','error-node');
      const st=el.querySelector('.fn-status');
      if(st) st.className='fn-status';
    });
  }

  return{renderAll,render,addNode,deleteNode,deleteSelected,toggleBreakpoint,
         updateSelectionClasses,setNodeStatus,clearNodeStatuses,autoLayout,
<<<<<<< HEAD
         copySelected,pasteClipboard,getNodeSummary,defaultConfig};
=======
         copySelected,pasteClipboard,getNodeSummary};
>>>>>>> origin/main
})();

// ════════════════════════════════════════════════════════════════════════════
// EDGE MANAGER
// ════════════════════════════════════════════════════════════════════════════
function getPortPos(nodeId, portName, portType){
  const el=document.getElementById('nd-'+nodeId);
  if(!el) return null;
  const ports=el.querySelectorAll(`.port.${portType}`);
  let p=Array.from(ports).find(x=>x.dataset.pname===portName)||ports[0];
  if(!p) return null;
  const pr=p.getBoundingClientRect(), wr=wrap().getBoundingClientRect();
  return{x:pr.left+pr.width/2-wr.left, y:pr.top+pr.height/2-wr.top};
}

function makeCurve(a,b){
  const dx=Math.max(Math.abs(b.x-a.x)*0.55,40);
  return`M ${a.x} ${a.y} C ${a.x+dx} ${a.y} ${b.x-dx} ${b.y} ${b.x} ${b.y}`;
}

function renderAllEdges(){
  const svg=svgEl();
  Array.from(svg.querySelectorAll('[data-eid]')).forEach(e=>e.remove());
  edges.forEach(e=>{
    const src=getPortPos(e.source,e.sourceHandle,'out');
    const tgt=getPortPos(e.target,e.targetHandle,'in');
    if(!src||!tgt) return;
    const g=document.createElementNS('http://www.w3.org/2000/svg','g');
    g.setAttribute('data-eid',e.id);
    const d=makeCurve(src,tgt);
    // Invisible hit area
    const hit=document.createElementNS('http://www.w3.org/2000/svg','path');
    hit.setAttribute('d',d);hit.setAttribute('stroke','transparent');hit.setAttribute('stroke-width','14');
    hit.setAttribute('fill','none');hit.setAttribute('pointer-events','stroke');
    hit.style.cursor='pointer'; hit.title='Click to delete';
    hit.addEventListener('click',()=>{
      pushUndo();
      edges=edges.filter(x=>x.id!==e.id);
      renderAllEdges();
    });
    // Visible path
    const path=document.createElementNS('http://www.w3.org/2000/svg','path');
<<<<<<< HEAD
    path.setAttribute('d',d);
    path.setAttribute('class','edge-path');
    path.setAttribute('fill','none');
    path.setAttribute('stroke','#4a5568');
    path.setAttribute('stroke-width','2');
=======
    path.setAttribute('d',d);path.className='edge-path';
>>>>>>> origin/main
    path.setAttribute('marker-end','url(#arrowhead)');
    path.setAttribute('pointer-events','none');
    g.appendChild(hit);g.appendChild(path);
    if(e.label){
      const mx=(src.x+tgt.x)/2, my=(src.y+tgt.y)/2;
      const bg=document.createElementNS('http://www.w3.org/2000/svg','rect');
      bg.setAttribute('x',mx-20);bg.setAttribute('y',my-9);
      bg.setAttribute('width',40);bg.setAttribute('height',14);
      bg.setAttribute('rx',3);bg.setAttribute('fill','#0f172a');
      bg.setAttribute('pointer-events','none');
      const txt=document.createElementNS('http://www.w3.org/2000/svg','text');
      txt.setAttribute('x',mx);txt.setAttribute('y',my+1);
<<<<<<< HEAD
      txt.setAttribute('class','edge-label');txt.setAttribute('text-anchor','middle');
=======
      txt.className='edge-label';txt.setAttribute('text-anchor','middle');
>>>>>>> origin/main
      txt.setAttribute('pointer-events','none');
      txt.textContent=e.label.length>10?e.label.slice(0,10)+'…':e.label;
      g.appendChild(bg);g.appendChild(txt);
    }
    svg.appendChild(g);
  });
}

function onPortDown(e){
  e.stopPropagation();
  const{nid,pname,ptype}=e.target.dataset;
  if(ptype==='out'){
    connectingFrom={nodeId:nid,portName:pname,portEl:e.target};
    wrap().classList.add('connecting');
    previewPath=document.createElementNS('http://www.w3.org/2000/svg','path');
    previewPath.setAttribute('fill','none');previewPath.setAttribute('stroke','#63b3ed');
    previewPath.setAttribute('stroke-width','2');previewPath.setAttribute('stroke-dasharray','6,3');
<<<<<<< HEAD
    previewPath.setAttribute('class','edge-preview');
=======
    previewPath.className='edge-preview';
>>>>>>> origin/main
    svgEl().appendChild(previewPath);
    const onMove=ev=>{
      if(!connectingFrom||!previewPath) return;
      const src=getPortPos(connectingFrom.nodeId,connectingFrom.portName,'out');
      if(!src) return;
      const r=wrap().getBoundingClientRect();
      const tgt={x:ev.clientX-r.left,y:ev.clientY-r.top};
      previewPath.setAttribute('d',makeCurve(src,tgt));
    };
    const onUp=ev=>{
      document.removeEventListener('mousemove',onMove);
      wrap().classList.remove('connecting');
      if(previewPath){previewPath.remove();previewPath=null;}
      const target=document.elementFromPoint(ev.clientX,ev.clientY);
      if(target&&target.classList.contains('port')&&target.dataset.ptype==='in'&&connectingFrom){
        finalizeEdge(connectingFrom,{nodeId:target.dataset.nid,portName:target.dataset.pname});
      }
      connectingFrom=null;
    };
    document.addEventListener('mousemove',onMove);
    document.addEventListener('mouseup',onUp,{once:true});
  } else if(ptype==='in'&&connectingFrom){
    finalizeEdge(connectingFrom,{nodeId:nid,portName:pname});
    connectingFrom=null;
  }
}

function finalizeEdge(from,to){
  if(from.nodeId===to.nodeId) return;
  const dup=edges.find(e=>e.source===from.nodeId&&e.target===to.nodeId&&
    e.sourceHandle===from.portName&&e.targetHandle===to.portName);
  if(dup) return;
  pushUndo();
  const label=from.portName!=='output'?from.portName:'';
  edges.push({id:'e-'+Date.now(),source:from.nodeId,sourceHandle:from.portName,
    target:to.nodeId,targetHandle:to.portName,label,condition:label});
  renderAllEdges();
  Canvas.updateMinimap();
}

// ════════════════════════════════════════════════════════════════════════════
// PALETTE
// ════════════════════════════════════════════════════════════════════════════
const Palette=(()=>{
  function build(){
    const el=document.getElementById('palette-scroll');
    el.innerHTML='';
    NODE_CATALOG.forEach(group=>{
      const g=document.createElement('div');
      g.className='pal-group';
      g.dataset.group=group.group;
      const hdr=document.createElement('div');
      hdr.className='pal-group-hdr';
      hdr.innerHTML=`<span class="arrow">▾</span><span>${group.group}</span>`;
      hdr.onclick=()=>{
        hdr.classList.toggle('collapsed');
        const ns=g.querySelector('.pal-nodes');
        ns.style.display=hdr.classList.contains('collapsed')?'none':'block';
      };
      g.appendChild(hdr);
      const ns=document.createElement('div');
      ns.className='pal-nodes';
      group.types.forEach(t=>{
        const n=document.createElement('div');
        n.className='pal-node';
        n.draggable=true;
        n.dataset.type=t.type;
        n.innerHTML=`<span class="pal-icon" style="color:${t.color||group.color}">${t.icon}</span><span>${t.label}</span>`;
        n.style.borderLeftColor=t.color||group.color;
        n.style.borderLeftWidth='3px';
        n.addEventListener('dragstart',ev=>ev.dataTransfer.setData('nodeType',t.type));
        ns.appendChild(n);
      });
      g.appendChild(ns);
      el.appendChild(g);
    });
    wrap().addEventListener('dragover',e=>e.preventDefault());
    wrap().addEventListener('drop',e=>{
      const type=e.dataTransfer.getData('nodeType');
      if(!type) return;
      const pos=Canvas.screenToCanvas(e.clientX,e.clientY);
      Nodes.addNode(type,pos.x,pos.y);
    });
  }
  function filter(q){
    q=q.toLowerCase();
    document.querySelectorAll('.pal-group').forEach(g=>{
      let anyVisible=false;
      g.querySelectorAll('.pal-node').forEach(n=>{
        const match=n.textContent.toLowerCase().includes(q)||n.dataset.type.toLowerCase().includes(q);
        n.style.display=match?'':'none';
        if(match) anyVisible=true;
      });
      g.style.display=(q&&!anyVisible)?'none':'';
      if(!q){g.querySelector('.pal-nodes').style.display='block';g.querySelector('.pal-group-hdr').classList.remove('collapsed');}
    });
  }
  return{build,filter};
})();

// ════════════════════════════════════════════════════════════════════════════
// INSPECTOR PANEL
// ════════════════════════════════════════════════════════════════════════════
<<<<<<< HEAD
const CAE_AGENT_TYPES=new Set([
  'cae_assistant','ansa_agent','ansa_coder_agent','animator_agent',
  'correlation_agent','rear_crash_expert','frontal_crash_expert',
  'model_study_agent','hpc_agent',
]);

const Inspector=(()=>{
  let currentNode=null;
  let _acfgData=null; // full agent definition fetched from API
=======
const Inspector=(()=>{
  let currentNode=null;
>>>>>>> origin/main

  function switchTab(t){
    currentInspectorTab=t;
    document.querySelectorAll('.itab').forEach(x=>x.classList.toggle('active',x.dataset.itab===t));
<<<<<<< HEAD
    document.getElementById('inspector-body')?.classList.toggle('acfg-mode', t==='agent-cfg');
=======
>>>>>>> origin/main
    if(currentNode) show(currentNode);
    else clear();
  }

<<<<<<< HEAD
  function _showAgentTab(node){
    const tabEl=document.getElementById('itab-agent-cfg');
    if(tabEl) tabEl.style.display=CAE_AGENT_TYPES.has(node.type)?'':'none';
  }

  function show(n){
    currentNode=n;
    _showAgentTab(n);
    // Auto-switch to Agent Config tab for CAE agent nodes
    if(CAE_AGENT_TYPES.has(n.type) && currentInspectorTab!=='agent-cfg'){
      currentInspectorTab='agent-cfg';
      document.querySelectorAll('.itab').forEach(x=>x.classList.toggle('active',x.dataset.itab==='agent-cfg'));
    }
    const body=document.getElementById('inspector-body');
    const tab=currentInspectorTab;
    body.classList.toggle('acfg-mode', tab==='agent-cfg');
    if(tab==='general') body.innerHTML=buildGeneral(n);
    else if(tab==='config') body.innerHTML=buildConfig(n);
    else if(tab==='agent-cfg'){ body.innerHTML='<div class="acfg-loading">⏳ Loading agent config…</div>'; loadAgentCfg(n); return; }
=======
  function show(n){
    currentNode=n;
    const body=document.getElementById('inspector-body');
    const tab=currentInspectorTab;
    if(tab==='general') body.innerHTML=buildGeneral(n);
    else if(tab==='config') body.innerHTML=buildConfig(n);
>>>>>>> origin/main
    else if(tab==='exec') body.innerHTML=buildExec(n);
    else if(tab==='output') body.innerHTML=buildOutput(n);
    populateSelects(n);
  }

  function clear(){
    currentNode=null;
<<<<<<< HEAD
    const body=document.getElementById('inspector-body');
    body.classList.remove('acfg-mode');
    body.innerHTML='<p class="no-sel">Select a node to inspect it</p>';
    const tabEl=document.getElementById('itab-agent-cfg');
    if(tabEl) tabEl.style.display='none';
=======
    document.getElementById('inspector-body').innerHTML='<p class="no-sel">Select a node to inspect it</p>';
>>>>>>> origin/main
  }

  function buildGeneral(n){
    const def=getNodeDef(n.type);
    return`
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px">
        <span style="font-size:28px">${def.icon}</span>
        <div><div style="font-weight:700;font-size:13px">${esc(n.label)}</div>
        <div style="font-size:11px;color:var(--text-muted)">${n.type}</div></div>
      </div>
      <div class="ifield"><label>Name / Label</label>
        <input id="ip-label" value="${esc(n.label)}" oninput="Inspector.updateLabel(this.value)"></div>
      <div class="ifield"><label>Node ID</label>
        <input value="${esc(n.id)}" readonly style="opacity:.5"></div>
      <div class="ifield"><label>Note / Description</label>
        <textarea id="ip-note" style="min-height:60px">${esc(n.note||'')}</textarea></div>
      <div class="ifield"><label>Color Tag</label>
        <input type="color" id="ip-color" value="${n.color||'#334155'}" oninput="Inspector.updateColor(this.value)"
          style="width:100%;height:30px;border-radius:4px;cursor:pointer"></div>
      <div class="isection">Connections</div>
      <div style="font-size:11px;color:var(--text-muted)">
        ${(()=>{
          const ins=edges.filter(e=>e.target===n.id);
          const outs=edges.filter(e=>e.source===n.id);
          return`<div>Incoming: <b style="color:var(--text-primary)">${ins.length}</b></div>
                 <div>Outgoing: <b style="color:var(--text-primary)">${outs.length}</b></div>`;
        })()}
      </div>
      <div class="isection">Ports</div>
      ${(()=>{
        const p=getPortDef(n.type);
        return`<div style="font-size:11px">
          <div style="margin-bottom:4px;color:var(--text-muted)">In: ${p.in.map(x=>`<span class="ibadge">${x}</span>`).join('')||'—'}</div>
          <div>Out: ${p.out.map(x=>`<span class="ibadge">${x}</span>`).join('')||'—'}</div>
        </div>`;
      })()}
      <div style="margin-top:12px">
        <button class="isave-btn" onclick="Inspector.save()">Save Changes</button>
      </div>`;
  }

  function buildConfig(n){
    const c=n.config||{};
    let fields='';
    switch(n.type){
      case'agent':case'planner_agent':case'research_agent':case'developer_agent':
      case'reviewer_agent':case'architect_agent':case'custom_agent':
        fields=`
          <div class="ifield"><label>Agent Definition</label>
            <select id="ip-agent_id"><option value="">Custom (use prompt below)</option></select></div>
          <div class="ifield"><label>System Prompt</label>
            <textarea id="ip-system_prompt">${esc(c.system_prompt||'')}</textarea></div>
          <div class="ifield"><label>Model Override</label>
            <select id="ip-model"><option value="">Default</option></select></div>
          <div class="ifield"><label>Temperature</label>
            <input type="range" id="ip-temperature" min="0" max="2" step="0.1" value="${c.temperature||0.7}"
              oninput="document.getElementById('ip-temp-val').textContent=this.value">
            <span id="ip-temp-val" style="font-size:11px;color:var(--text-muted)">${c.temperature||0.7}</span></div>`;
        break;
      case'llm':
        fields=`
          <div class="ifield"><label>Model</label><select id="ip-model"><option value="">Default</option></select></div>
          <div class="ifield"><label>System Prompt</label>
            <textarea id="ip-system_prompt">${esc(c.system_prompt||'')}</textarea></div>
          <div class="ifield"><label>Temperature</label>
            <input type="range" id="ip-temperature" min="0" max="2" step="0.1" value="${c.temperature||0.7}"
              oninput="document.getElementById('ip-temp-val').textContent=this.value">
            <span id="ip-temp-val" style="font-size:11px;color:var(--text-muted)">${c.temperature||0.7}</span></div>`;
        break;
      case'code':case'python_tool':case'custom_tool':
        fields=`<div class="ifield"><label>Python Code <small style="text-transform:none">(access <code>state</code> dict, set <code>result</code>)</small></label>
          <textarea id="ip-code" style="min-height:160px;font-family:'Courier New',monospace;font-size:11px">${esc(c.code||'# result = state.get("current_output","")') }</textarea></div>`;
        break;
      case'transform':
        fields=`<div class="ifield"><label>Transform Expression</label>
          <textarea id="ip-transform" style="font-family:monospace;font-size:11px">${esc(c.transform||'result = state.get("current_output","")') }</textarea></div>`;
        break;
      case'api_tool':
        fields=`
          <div class="ifield"><label>URL</label><input id="ip-url" value="${esc(c.url||'')}"></div>
          <div class="ifield"><label>Method</label>
            <select id="ip-method"><option${c.method==='GET'?' selected':''}>GET</option><option${c.method==='POST'?' selected':''}>POST</option>
            <option${c.method==='PUT'?' selected':''}>PUT</option><option${c.method==='DELETE'?' selected':''}>DELETE</option></select></div>
          <div class="ifield"><label>Headers (JSON)</label><textarea id="ip-headers">${esc(c.headers||'{}')}</textarea></div>
          <div class="ifield"><label>Body</label><textarea id="ip-body">${esc(c.body||'')}</textarea></div>
          <div class="ifield"><label>Timeout (s)</label><input type="number" id="ip-timeout" value="${c.timeout||30}"></div>`;
        break;
      case'database_tool':
        fields=`<div class="ifield"><label>SQL Query</label>
          <textarea id="ip-query" style="font-family:monospace">${esc(c.query||'SELECT * FROM ...')}</textarea></div>`;
        break;
      case'shell_tool':
        fields=`<div class="ifield"><label>Command</label>
          <input id="ip-command" value="${esc(c.command||'')}" style="font-family:monospace"></div>`;
        break;
      case'file_tool':
        fields=`
          <div class="ifield"><label>Operation</label>
            <select id="ip-operation">
              <option${c.operation==='read'?' selected':''}>read</option>
              <option${c.operation==='write'?' selected':''}>write</option>
              <option${c.operation==='list'?' selected':''}>list</option>
              <option${c.operation==='delete'?' selected':''}>delete</option></select></div>
          <div class="ifield"><label>Path</label><input id="ip-path" value="${esc(c.path||'')}"></div>
          <div class="ifield"><label>Content (for write)</label><textarea id="ip-content">${esc(c.content||'')}</textarea></div>`;
        break;
      case'search_tool':case'rag_retrieval':case'rag':
        fields=`
          <div class="ifield"><label>Query (template)</label><input id="ip-query" value="${esc(c.query||'{{current_output}}') }"></div>
          <div class="ifield"><label>Top-K</label><input type="number" id="ip-top_k" value="${c.top_k||5}" min="1" max="50"></div>
          <div class="ifield"><label>Workspace / Collection</label><input id="ip-workspace" value="${esc(c.workspace||'')}"></div>`;
        break;
      case'mcp_tool':case'mcp':
        fields=`
          <div class="ifield"><label>MCP Server</label>
            <select id="ip-server_id" onchange="Inspector.onMcpChange()"></select></div>
          <div class="ifield"><label>Tool</label>
            <select id="ip-tool_name"></select></div>
          <div class="ifield"><label>Args Template (JSON)</label>
            <textarea id="ip-args_template" style="font-family:monospace">${esc(typeof c.args_template==='string'?c.args_template:JSON.stringify(c.args_template||{},null,2)) }</textarea></div>`;
        break;
      case'memory_retrieve':
        fields=`<div class="ifield"><label>Memory Key</label><input id="ip-key" value="${esc(c.key||'')}"></div>`;
        break;
      case'memory_store':case'memory_update':
        fields=`
          <div class="ifield"><label>Memory Key</label><input id="ip-key" value="${esc(c.key||'')}"></div>
          <div class="ifield"><label>Value Template</label><input id="ip-value" value="${esc(c.value||'{{current_output}}') }"></div>`;
        break;
      case'memory_semantic':case'memory_episodic':
        fields=`
          <div class="ifield"><label>Query</label><input id="ip-query" value="${esc(c.query||'{{current_output}}') }"></div>
          <div class="ifield"><label>Top-K</label><input type="number" id="ip-top_k" value="${c.top_k||5}"></div>`;
        break;
      case'rag_context_builder':
        fields=`
          <div class="ifield"><label>Prefix</label><textarea id="ip-prefix" style="min-height:40px">${esc(c.prefix||'Context:\n')}</textarea></div>
          <div class="ifield"><label>Max Length</label><input type="number" id="ip-max_length" value="${c.max_length||2000}"></div>
          <div class="ifield"><label>Suffix</label><textarea id="ip-suffix" style="min-height:40px">${esc(c.suffix||'')}</textarea></div>`;
        break;
      case'condition':case'if_else':
        fields=`<div class="ifield"><label>Python Expression <small style="text-transform:none">(evaluates state dict)</small></label>
          <textarea id="ip-expression" style="font-family:monospace">${esc(c.expression||'True')}</textarea></div>`;
        break;
      case'switch':
        fields=`<div class="ifield"><label>Expression (returns case value)</label>
          <textarea id="ip-expression" style="font-family:monospace">${esc(c.expression||'state.get("current_output","")') }</textarea></div>`;
        break;
      case'router':
        fields=`<div class="ifield"><label>Routes (JSON: {"route_a": "condition_expr"})</label>
          <textarea id="ip-routes" style="font-family:monospace">${esc(typeof c.routes==='string'?c.routes:JSON.stringify(c.routes||{},null,2)) }</textarea></div>`;
        break;
      case'loop':
        fields=`
          <div class="ifield"><label>Continue Condition</label>
            <textarea id="ip-continue_condition" style="font-family:monospace">${esc(c.continue_condition||"state['loop_count'] < 3") }</textarea></div>
          <div class="ifield"><label>Max Iterations</label>
            <input type="number" id="ip-max_iterations" value="${c.max_iterations||10}" min="1" max="1000"></div>`;
        break;
      case'iterator':
        fields=`<div class="ifield"><label>Items Key (in state)</label>
          <input id="ip-items_key" value="${esc(c.items_key||'items')}"></div>`;
        break;
      case'approval':
        fields=`
          <div class="ifield"><label>Approval Message</label>
            <textarea id="ip-message">${esc(c.message||'Please review and approve.')}</textarea></div>
          <div class="ifield"><label>Timeout (minutes)</label>
            <input type="number" id="ip-timeout_minutes" value="${c.timeout_minutes||60}"></div>`;
        break;
      case'review':
        fields=`
          <div class="ifield"><label>Review Instructions</label>
            <textarea id="ip-instructions">${esc(c.instructions||'Please review the output.')}</textarea></div>
          <div class="ifield"><label>Timeout (minutes)</label>
            <input type="number" id="ip-timeout_minutes" value="${c.timeout_minutes||120}"></div>`;
        break;
      case'feedback':
        fields=`<div class="ifield"><label>Feedback Prompt</label>
          <textarea id="ip-prompt">${esc(c.prompt||'Please provide feedback:')}</textarea></div>`;
        break;
      case'manual_task':
        fields=`
          <div class="ifield"><label>Task Description</label>
            <textarea id="ip-description">${esc(c.description||'')}</textarea></div>
          <div class="ifield"><label>Assignee</label>
            <input id="ip-assignee" value="${esc(c.assignee||'')}"></div>`;
        break;
      case'webhook':
        fields=`
          <div class="ifield"><label>Path</label><input id="ip-path" value="${esc(c.path||'/webhook')}"></div>
          <div class="ifield"><label>Method</label>
            <select id="ip-method"><option>POST</option><option>GET</option></select></div>`;
        break;
      case'file_arrival':
        fields=`
          <div class="ifield"><label>Watch Path</label><input id="ip-path" value="${esc(c.path||'')}"></div>
          <div class="ifield"><label>Pattern</label><input id="ip-pattern" value="${esc(c.pattern||'*')}"></div>`;
        break;
      case'schedule_event':
        fields=`<div class="ifield"><label>Cron Expression</label>
          <input id="ip-cron" value="${esc(c.cron||'0 9 * * *')}" style="font-family:monospace">
          <div style="font-size:10px;color:var(--text-muted);margin-top:3px">min hour day month weekday</div></div>`;
        break;
      case'note':
        fields=`<div class="ifield"><label>Note Text</label>
          <textarea id="ip-text" style="min-height:120px">${esc(c.text||'')}</textarea></div>`;
        break;
<<<<<<< HEAD
      case'cae_assistant':case'ansa_agent':case'ansa_coder_agent':case'animator_agent':
      case'correlation_agent':case'rear_crash_expert':case'frontal_crash_expert':
      case'model_study_agent':case'hpc_agent':{
        const def=getNodeDef(n.type);
        const desc={
          cae_assistant:'Orchestrator — plans workflows, delegates to all specialist agents',
          ansa_agent:'ANSA pre-processing: geometry import, meshing, connections, deck export',
          ansa_coder_agent:'ANSA Python/MPython scripting, batch automation, parameterisation',
          animator_agent:'Post-processing: energy balance, fringe plots, animations',
          correlation_agent:'Test vs simulation correlation — CORA / ISO 18571 scoring',
          rear_crash_expert:'Rear crash regulatory: FMVSS 301, RCAR, ECE R32, AZT, pole',
          frontal_crash_expert:'Frontal crash regulatory: Euro NCAP FWRB/MPDB, IIHS, FMVSS 208',
          model_study_agent:'Sensitivity analysis, DoE, model validation, robustness studies',
          hpc_agent:'HPC/Linux infrastructure: SSH, Slurm/PBS/LSF, file transfer, GPU monitoring',
        }[n.type]||'';
        fields=`
          <div style="background:rgba(14,116,144,.12);border:1px solid #0e7490;border-radius:8px;padding:12px;margin-bottom:12px">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
              <span style="font-size:22px">${def.icon}</span>
              <div style="font-weight:700;font-size:13px;color:#22d3ee">${esc(def.label)}</div>
            </div>
            <div style="font-size:11px;color:var(--text-muted);line-height:1.5">${esc(desc)}</div>
          </div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:10px">
            This is a CAE agent node. Open the <strong style="color:#22d3ee">⚙ Agent</strong> tab to view and edit the full agent configuration including system prompt, tools, delegation, memory, and guardrails.
          </div>
          <button class="tb-btn" onclick="Inspector.switchTab('agent-cfg')"
            style="width:100%;background:#0e7490;border-color:#0e7490;color:#fff;justify-content:center">
            ⚙ Open Agent Config
          </button>
          <div class="ifield" style="margin-top:12px"><label>Model Override (workflow-level)</label>
            <select id="ip-model"><option value="">Use agent's configured model</option></select></div>
          <div class="ifield"><label>Temperature Override</label>
            <input type="range" id="ip-temperature" min="0" max="2" step="0.05" value="${c.temperature||0.1}"
              oninput="document.getElementById('ip-temp-val').textContent=parseFloat(this.value).toFixed(2)">
            <span id="ip-temp-val" style="font-size:11px;color:var(--text-muted)">${c.temperature??0.1}</span>
          </div>
          <div class="ifield"><label>Note</label>
            <textarea id="ip-note" style="min-height:50px">${esc(n.note||'')}</textarea></div>`;
        break;
      }
=======
>>>>>>> origin/main
      default: fields='<p style="font-size:12px;color:var(--text-muted)">No configuration for this node type.</p>';
    }
    return`${fields}<div style="margin-top:12px"><button class="isave-btn" onclick="Inspector.save()">Save Config</button></div>`;
  }

  function buildExec(n){
    const c=n.config||{};
    return`
      <div class="isection">Error Handling</div>
      <div class="ifield"><label>On Error</label>
        <select id="ip-on_error">
          <option${c.on_error==='continue'?' selected':''} value="continue">Continue</option>
          <option${c.on_error==='fail'?' selected':''} value="fail">Fail Workflow</option>
          <option${c.on_error==='route_error'?' selected':''} value="route_error">Route to Error Branch</option>
        </select></div>
      <div class="isection">Retry Policy</div>
      <div class="ifield"><label>Max Retries</label>
        <input type="number" id="ip-max_retries" value="${c.max_retries||0}" min="0" max="10"></div>
      <div class="ifield"><label>Retry Delay (s)</label>
        <input type="number" id="ip-retry_delay" value="${c.retry_delay||5}" min="1" max="300"></div>
      <div class="isection">Timeout</div>
      <div class="ifield"><label>Node Timeout (s, 0=unlimited)</label>
        <input type="number" id="ip-timeout" value="${c.timeout||0}" min="0"></div>
      <div style="margin-top:12px"><button class="isave-btn" onclick="Inspector.save()">Save Config</button></div>`;
  }

  function buildOutput(n){
    const runLog=window._lastRunLogs||[];
    const nodeLogs=runLog.filter(l=>l.node_id===n.id);
    if(!nodeLogs.length) return`<p class="no-sel">No execution data yet.<br>Run the workflow to see output.</p>`;
    const log=nodeLogs[nodeLogs.length-1];
    return`
      <div class="isection">Last Execution</div>
      <div style="margin-bottom:8px">
        <span class="run-status rs-${log.status||'success'}">${log.status||'?'}</span>
        <span style="font-size:10px;color:var(--text-muted);margin-left:8px">${log.latency_ms||0}ms</span>
      </div>
      <div class="ifield"><label>Output</label>
        <div style="background:var(--bg-base);padding:8px;border-radius:4px;font-family:monospace;font-size:11px;
          white-space:pre-wrap;word-break:break-all;max-height:160px;overflow:auto;color:#94a3b8">
          ${esc(log.output_data||'(empty)')}
        </div></div>
      ${log.error_msg?`<div class="ifield"><label>Error</label>
        <div style="background:#1a0a0a;padding:8px;border-radius:4px;font-family:monospace;font-size:11px;color:var(--danger);max-height:80px;overflow:auto">${esc(log.error_msg)}</div>
        </div>`:''}`;
  }

  function updateLabel(val){
    if(!currentNode) return;
    currentNode.label=val;
    const el=document.getElementById('nd-'+currentNode.id);
    if(el){
      const t=el.querySelector('.fn-title');
      if(t) t.textContent=val;
    }
  }
  function updateColor(val){
    if(!currentNode) return;
    currentNode.color=val;
    const el=document.getElementById('nd-'+currentNode.id);
    if(el) el.style.borderColor=val;
  }

  function populateSelects(n){
    const c=n.config||{};
    const modelSel=document.getElementById('ip-model');
    if(modelSel){
      availableModels.forEach(m=>{
        const o=document.createElement('option');
        o.value=m;o.textContent=m;if(m===c.model)o.selected=true;
        modelSel.appendChild(o);
      });
      if(!c.model) modelSel.value='';
    }
    const agSel=document.getElementById('ip-agent_id');
    if(agSel){
      availableAgents.forEach(a=>{
        const o=document.createElement('option');o.value=a.agent_id;o.textContent=a.name;
        if(a.agent_id===c.agent_id)o.selected=true;agSel.appendChild(o);
      });
    }
    const mcpSel=document.getElementById('ip-server_id');
    if(mcpSel){
      availableMcpServers.forEach(s=>{
        const o=document.createElement('option');o.value=s.server_id;o.textContent=s.name;
        if(s.server_id===c.server_id)o.selected=true;mcpSel.appendChild(o);
      });
      onMcpChange();
    }
  }

  function onMcpChange(){
    const sel=document.getElementById('ip-server_id');
    const toolSel=document.getElementById('ip-tool_name');
    if(!sel||!toolSel) return;
    const sid=sel.value;
    if(!currentNode) return;
    currentNode.config.server_id=sid;
    toolSel.innerHTML='<option>⏳ Loading…</option>';
    (async()=>{
      let tools=availableMcpTools[sid]||[];
      if(!tools.length){
        try{const d=await apiFetch(`/api/mcp/servers/${sid}/tools`);tools=Array.isArray(d)?d:[];}catch(_){}
      }
      toolSel.innerHTML='';
      if(tools.length){
        tools.forEach(t=>{
          const o=document.createElement('option');o.value=t.name;
          o.textContent=t.description?`${t.name} — ${t.description.slice(0,40)}`:t.name;
          if(t.name===currentNode.config.tool_name)o.selected=true;
          toolSel.appendChild(o);
        });
      } else {
        toolSel.innerHTML='<option value="">No tools — connect server in MCP Manager</option>';
      }
    })();
  }

  function save(){
    if(!currentNode) return;
    const g=id=>document.getElementById('ip-'+id);
    const v=id=>{const el=g(id);return el?el.value:undefined;};
    const n=currentNode;
    if(g('label')) n.label=v('label')||n.label;
    if(g('note')) n.note=v('note');

    const fields={
      agent:'system_prompt,model,agent_id,temperature',
      planner_agent:'system_prompt,model',research_agent:'system_prompt,model',
      developer_agent:'system_prompt,model',reviewer_agent:'system_prompt,model',
      architect_agent:'system_prompt,model',custom_agent:'system_prompt,model,agent_id',
<<<<<<< HEAD
      cae_assistant:'model,temperature',ansa_agent:'model,temperature',
      ansa_coder_agent:'model,temperature',animator_agent:'model,temperature',
      correlation_agent:'model,temperature',rear_crash_expert:'model,temperature',
      frontal_crash_expert:'model,temperature',model_study_agent:'model,temperature',
      hpc_agent:'model,temperature',
=======
>>>>>>> origin/main
      llm:'system_prompt,model,temperature',
      code:'code',python_tool:'code',custom_tool:'code',transform:'transform',
      api_tool:'url,method,headers,body,timeout',
      database_tool:'query',shell_tool:'command',
      file_tool:'operation,path,content',
      search_tool:'query,top_k,workspace',rag_retrieval:'query,top_k,workspace',rag:'query,top_k,workspace',
      mcp_tool:'server_id,tool_name,args_template',mcp:'server_id,tool_name,args_template',
      memory_retrieve:'key',memory_store:'key,value',memory_update:'key,value',
      memory_semantic:'query,top_k',memory_episodic:'query,top_k',
      rag_context_builder:'prefix,max_length,suffix',
      condition:'expression',if_else:'expression',switch:'expression',router:'routes',
      loop:'continue_condition,max_iterations',iterator:'items_key',
      approval:'message,timeout_minutes',review:'instructions,timeout_minutes',
      feedback:'prompt',manual_task:'description,assignee',
      webhook:'path,method',file_arrival:'path,pattern',schedule_event:'cron',
      note:'text',
    };
    const typeFields=(fields[n.type]||'').split(',').filter(Boolean);
    typeFields.forEach(f=>{
      if(v(f)!==undefined){
        let val=v(f);
        if(['temperature','top_k','max_iterations','timeout','timeout_minutes','max_retries','retry_delay','max_length'].includes(f))
          val=parseFloat(val)||0;
        n.config[f]=val;
      }
    });
    // Exec tab fields
    ['on_error','max_retries','retry_delay'].forEach(f=>{
      if(v(f)!==undefined) n.config[f]=v(f);
    });
    // Refresh node display
    const el=document.getElementById('nd-'+n.id);
    if(el){
      const b=el.querySelector('.fn-body');
      if(b) b.textContent=Nodes.getNodeSummary(n);
      if(n.color) el.style.borderColor=n.color;
    }
    notify('Config saved','ok');
  }

<<<<<<< HEAD
  // ── Agent Config tab: load + render ──────────────────────────────────
  async function loadAgentCfg(n){
    const agentId=n.type; // CAE agent type === agent_id
    try{
      const data=await apiFetch(`/api/agents/${agentId}`);
      _acfgData=data;
      const body=document.getElementById('inspector-body');
      if(body) body.innerHTML=buildAgentCfgForm(data,n);
      populateAgentCfgSelects(data);
    }catch(e){
      const body=document.getElementById('inspector-body');
      if(body) body.innerHTML=`<div class="acfg-loading" style="color:var(--danger)">⚠ ${e.message}<br><br><button class="tb-btn" onclick="Inspector.refreshAgentCfg()">⟳ Retry</button></div>`;
    }
  }

  function _sec(id,label,icon,content){
    return`<div class="acfg-section" onclick="Inspector._toggleSec('${id}')">
      <span>${icon}</span><span>${label}</span>
      <span class="arrow" id="arr-${id}">▾</span>
    </div>
    <div class="acfg-body" id="sec-${id}" style="max-height:999px">${content}</div>`;
  }

  function buildAgentCfgForm(d,n){
    const c=d||{};
    const rp=(c.role_playing||{});
    const fc=(c.focus||{});
    const tc=(c.tools_config||{});
    const co=(c.cooperation||{});
    const gr=(c.guardrails||{});
    const mc=(c.memory_config||{});

    const toneOpts=['professional','technical','casual','concise','detailed']
      .map(t=>`<option${rp.tone===t?' selected':''}>${t}</option>`).join('');
    const fmtOpts=['markdown','plain','json']
      .map(f=>`<option${c.output_format===f?' selected':''}>${f}</option>`).join('');
    const collabOpts=['supervisor','sequential','parallel','peer']
      .map(x=>`<option${co.collaboration_style===x?' selected':''}>${x}</option>`).join('');

    const allCats=['GENERAL','FILES','DATA','CAE','SHELL','SYSTEM','KNOWLEDGE','WORKFLOW','MCP'];
    const allowedCats=(tc.allowed_tool_categories||[]);
    const blockedCats=(tc.blocked_tool_categories||[]);
    const catChecks=allCats.map(cat=>`
      <div style="display:flex;align-items:center;gap:6px;margin-bottom:3px;font-size:11px">
        <input type="checkbox" id="acfg-cat-${cat}" ${allowedCats.includes(cat)?'checked':''}
          onchange="Inspector._syncCat('${cat}',this.checked)">
        <label for="acfg-cat-${cat}" style="cursor:pointer;color:var(--text-primary)">${cat}</label>
        ${blockedCats.includes(cat)?'<span style="color:var(--danger);font-size:9px">blocked</span>':''}
      </div>`).join('');

    const platToolsVal=(tc.platform_tools||[]).join(', ');
    const mcpServersVal=(tc.mcp_servers||[]).join(', ');
    const delegateVal=(co.delegate_to||[]).join(', ');
    const ltKeysVal=(mc.long_term_keys||[]).join(', ');
    const forbTopicsVal=(gr.forbidden_topics||[]).join('\n');
    const forbActionsVal=(gr.forbidden_actions||[]).join('\n');
    const customRulesVal=(gr.custom_rules||[]).join('\n');

    return`
<div style="padding:8px 10px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:8px">
  <span style="font-size:20px">${getNodeDef(n.type).icon}</span>
  <div>
    <div style="font-weight:700;font-size:13px;color:#22d3ee">${esc(c.name||n.type)}</div>
    <div style="font-size:10px;color:var(--text-muted)">${esc(c.description||'')}</div>
  </div>
</div>
<div style="overflow-y:auto;flex:1;padding:4px 10px 80px" id="acfg-scroll">

${_sec('identity','Identity','👤',`
  <div class="ifield"><label>Persona</label>
    <textarea id="acfg-persona" style="min-height:48px">${esc(rp.persona||'')}</textarea></div>
  <div class="ifield"><label>Tone</label>
    <select id="acfg-tone">${toneOpts}</select></div>
  <div class="ifield"><label>Language</label>
    <input id="acfg-language" value="${esc(rp.language||'English')}"></div>
`)}

${_sec('sysprompt','System Prompt','📜',`
  <div class="ifield">
    <textarea id="acfg-system_prompt" style="min-height:200px;font-family:monospace;font-size:11px;line-height:1.5">${esc(c.system_prompt||'')}</textarea>
  </div>
  <div style="font-size:10px;color:var(--text-muted);margin-top:-6px;margin-bottom:6px">
    ${(c.system_prompt||'').length} chars
  </div>
`)}

${_sec('model','Model & Execution','⚙',`
  <div class="ifield"><label>Model (blank = platform default)</label>
    <select id="acfg-model"><option value="">Default</option></select></div>
  <div class="ifield"><label>Temperature <span id="acfg-temp-val" style="color:var(--accent)">${c.temperature??0.7}</span></label>
    <input type="range" id="acfg-temperature" min="0" max="2" step="0.05" value="${c.temperature??0.7}"
      oninput="document.getElementById('acfg-temp-val').textContent=parseFloat(this.value).toFixed(2)">
  </div>
  <div class="ifield"><label>Max Iterations</label>
    <input type="number" id="acfg-max_iterations" value="${c.max_iterations||10}" min="1" max="100"></div>
  <div class="ifield"><label>Output Format</label>
    <select id="acfg-output_format">${fmtOpts}</select></div>
`)}

${_sec('tools','Tools & Permissions','🔧',`
  <div class="ifield"><label>Platform Tools (comma-separated)</label>
    <input id="acfg-platform_tools" value="${esc(platToolsVal)}" placeholder="call_agent, fs_read, …"></div>
  <div class="ifield"><label>MCP Server IDs (comma-separated)</label>
    <input id="acfg-mcp_servers" value="${esc(mcpServersVal)}" placeholder="server-uuid, …"></div>
  <div class="ifield"><label>Max Tools Per Request</label>
    <input type="number" id="acfg-max_tools_per_req" value="${tc.max_tools_per_req||20}" min="1" max="100"></div>
  <div class="isection" style="margin-top:8px">Allowed Tool Categories</div>
  ${catChecks}
  <div style="display:flex;gap:10px;margin-top:6px;font-size:11px">
    <label class="acfg-toggle"><input type="checkbox" id="acfg-allow_shell" ${tc.allow_shell?'checked':''}><span>Allow Shell</span></label>
    <label class="acfg-toggle"><input type="checkbox" id="acfg-allow_fs" ${tc.allow_filesystem?'checked':''}><span>Allow Filesystem</span></label>
    <label class="acfg-toggle"><input type="checkbox" id="acfg-allow_code" ${tc.allow_code_execution?'checked':''}><span>Allow Code Exec</span></label>
  </div>
`)}

${_sec('delegation','Delegation & Cooperation','🤝',`
  <div style="display:flex;gap:12px;margin-bottom:10px">
    <label class="acfg-toggle"><input type="checkbox" id="acfg-can_delegate" ${co.can_delegate?'checked':''}><span>Can Delegate</span></label>
    <label class="acfg-toggle"><input type="checkbox" id="acfg-can_be_delegated" ${co.can_be_delegated?'checked':''}><span>Accept Delegation</span></label>
    <label class="acfg-toggle"><input type="checkbox" id="acfg-share_memory" ${co.share_memory?'checked':''}><span>Share Memory</span></label>
  </div>
  <div class="ifield"><label>Delegate To (comma-separated agent IDs)</label>
    <input id="acfg-delegate_to" value="${esc(delegateVal)}" placeholder="ansa_agent, hpc_agent, …"></div>
  <div style="margin-top:4px;font-size:10px;color:var(--text-muted)">
    CAE agents: cae_assistant, ansa_agent, ansa_coder_agent, animator_agent,<br>
    correlation_agent, rear_crash_expert, frontal_crash_expert, model_study_agent, hpc_agent
  </div>
  <div class="ifield" style="margin-top:8px"><label>Collaboration Style</label>
    <select id="acfg-collaboration_style">${collabOpts}</select></div>
`)}

${_sec('memory','Memory Configuration','🧠',`
  <div style="display:flex;gap:12px;margin-bottom:10px">
    <label class="acfg-toggle"><input type="checkbox" id="acfg-mem_short" ${mc.short_term?'checked':''}><span>Short-Term</span></label>
    <label class="acfg-toggle"><input type="checkbox" id="acfg-mem_long" ${mc.long_term?'checked':''}><span>Long-Term</span></label>
    <label class="acfg-toggle"><input type="checkbox" id="acfg-mem_semantic" ${mc.semantic?'checked':''}><span>Semantic</span></label>
  </div>
  <div class="ifield"><label>Short-Term Window (messages)</label>
    <input type="number" id="acfg-short_term_window" value="${mc.short_term_window||20}" min="1" max="200"></div>
  <div class="ifield"><label>Long-Term Keys (comma-separated)</label>
    <input id="acfg-long_term_keys" value="${esc(ltKeysVal)}" placeholder="active_project, vehicle_program, …"></div>
`)}

${_sec('guardrails','Guardrails & Safety','🛡',`
  <div style="display:flex;gap:12px;margin-bottom:10px">
    <label class="acfg-toggle"><input type="checkbox" id="acfg-safe_mode" ${gr.safe_mode?'checked':''}><span>Safe Mode</span></label>
    <label class="acfg-toggle"><input type="checkbox" id="acfg-require_citations" ${gr.require_citations?'checked':''}><span>Require Citations</span></label>
  </div>
  <div class="ifield"><label>Max Response Tokens</label>
    <input type="number" id="acfg-max_response_tokens" value="${gr.max_response_tokens||4096}" min="256" max="32768"></div>
  <div class="ifield"><label>Forbidden Topics (one per line)</label>
    <textarea id="acfg-forbidden_topics" style="min-height:60px">${esc(forbTopicsVal)}</textarea></div>
  <div class="ifield"><label>Forbidden Actions (one per line)</label>
    <textarea id="acfg-forbidden_actions" style="min-height:60px">${esc(forbActionsVal)}</textarea></div>
  <div class="ifield"><label>Custom Rules (one per line)</label>
    <textarea id="acfg-custom_rules" style="min-height:80px">${esc(customRulesVal)}</textarea></div>
`)}

</div>
<div class="acfg-save-bar">
  <button class="acfg-refresh-btn" onclick="Inspector.refreshAgentCfg()" title="Reload from DB">⟳</button>
  <button class="acfg-save-btn" onclick="Inspector.saveAgentCfg()">💾 Save Agent Config</button>
</div>`;
  }

  function populateAgentCfgSelects(d){
    const modelSel=document.getElementById('acfg-model');
    if(modelSel){
      availableModels.forEach(m=>{
        const o=document.createElement('option');o.value=m;o.textContent=m;
        if(m===(d.model||''))o.selected=true;
        modelSel.appendChild(o);
      });
      if(!d.model) modelSel.value='';
    }
  }

  async function saveAgentCfg(){
    if(!currentNode||!CAE_AGENT_TYPES.has(currentNode.type)) return;
    const agentId=currentNode.type;
    const g=id=>document.getElementById(id);
    const v=id=>{const el=g(id);return el?el.value:undefined;};
    const chk=id=>{const el=g(id);return el?el.checked:false;};

    const allCats=['GENERAL','FILES','DATA','CAE','SHELL','SYSTEM','KNOWLEDGE','WORKFLOW','MCP'];
    const allowedCats=allCats.filter(c=>chk(`acfg-cat-${c}`));

    const payload={
      role_playing:{
        persona:v('acfg-persona')||'',
        tone:v('acfg-tone')||'professional',
        language:v('acfg-language')||'English',
      },
      system_prompt:v('acfg-system_prompt')||'',
      model:v('acfg-model')||'',
      temperature:parseFloat(v('acfg-temperature'))||0.7,
      max_iterations:parseInt(v('acfg-max_iterations'))||10,
      output_format:v('acfg-output_format')||'markdown',
      tools_config:{
        platform_tools:(v('acfg-platform_tools')||'').split(',').map(s=>s.trim()).filter(Boolean),
        mcp_servers:(v('acfg-mcp_servers')||'').split(',').map(s=>s.trim()).filter(Boolean),
        allowed_tool_categories:allowedCats,
        blocked_tool_categories:[],
        allow_shell:chk('acfg-allow_shell'),
        allow_filesystem:chk('acfg-allow_fs'),
        allow_code_execution:chk('acfg-allow_code'),
        max_tools_per_req:parseInt(v('acfg-max_tools_per_req'))||20,
      },
      cooperation:{
        can_delegate:chk('acfg-can_delegate'),
        can_be_delegated:chk('acfg-can_be_delegated'),
        share_memory:chk('acfg-share_memory'),
        delegate_to:(v('acfg-delegate_to')||'').split(',').map(s=>s.trim()).filter(Boolean),
        collaboration_style:v('acfg-collaboration_style')||'sequential',
      },
      memory_config:{
        short_term:chk('acfg-mem_short'),
        long_term:chk('acfg-mem_long'),
        semantic:chk('acfg-mem_semantic'),
        short_term_window:parseInt(v('acfg-short_term_window'))||20,
        long_term_keys:(v('acfg-long_term_keys')||'').split(',').map(s=>s.trim()).filter(Boolean),
      },
      guardrails:{
        safe_mode:chk('acfg-safe_mode'),
        require_citations:chk('acfg-require_citations'),
        max_response_tokens:parseInt(v('acfg-max_response_tokens'))||4096,
        forbidden_topics:(v('acfg-forbidden_topics')||'').split('\n').map(s=>s.trim()).filter(Boolean),
        forbidden_actions:(v('acfg-forbidden_actions')||'').split('\n').map(s=>s.trim()).filter(Boolean),
        custom_rules:(v('acfg-custom_rules')||'').split('\n').map(s=>s.trim()).filter(Boolean),
      },
    };
    try{
      await apiFetch(`/api/agents/${agentId}`,{method:'PUT',body:payload});
      // Also update the node's local config (model, temperature visible in workflow)
      currentNode.config.model=payload.model;
      currentNode.config.temperature=payload.temperature;
      notify(`Agent '${agentId}' saved ✓`,'ok');
    }catch(e){ notify('Save failed: '+e.message,'err'); }
  }

  function refreshAgentCfg(){
    if(currentNode) loadAgentCfg(currentNode);
  }

  function _toggleSec(id){
    const body=document.getElementById('sec-'+id);
    const arr=document.getElementById('arr-'+id);
    if(!body||!arr) return;
    const collapsed=body.style.maxHeight==='0px';
    body.style.maxHeight=collapsed?'999px':'0px';
    arr.textContent=collapsed?'▾':'▸';
  }

  function _syncCat(cat,checked){
    // just checkbox, payload assembled on save
  }

  return{switchTab,show,clear,save,updateLabel,updateColor,populateSelects,onMcpChange,
         saveAgentCfg,refreshAgentCfg,_toggleSec,_syncCat};
=======
  return{switchTab,show,clear,save,updateLabel,updateColor,populateSelects,onMcpChange};
>>>>>>> origin/main
})();

// ════════════════════════════════════════════════════════════════════════════
// UNDO / REDO
// ════════════════════════════════════════════════════════════════════════════
function pushUndo(){
  undoStack.push({nodes:JSON.stringify(nodes),edges:JSON.stringify(edges)});
  if(undoStack.length>50) undoStack.shift();
  redoStack.length=0;
}
function undo(){
  if(!undoStack.length) return;
  redoStack.push({nodes:JSON.stringify(nodes),edges:JSON.stringify(edges)});
  const state=undoStack.pop();
  nodes=JSON.parse(state.nodes); edges=JSON.parse(state.edges);
  selectedIds.clear(); Nodes.renderAll(); Inspector.clear();
  notify('Undo','info');
}
function redo(){
  if(!redoStack.length) return;
  undoStack.push({nodes:JSON.stringify(nodes),edges:JSON.stringify(edges)});
  const state=redoStack.pop();
  nodes=JSON.parse(state.nodes); edges=JSON.parse(state.edges);
  selectedIds.clear(); Nodes.renderAll(); Inspector.clear();
  notify('Redo','info');
}

// ════════════════════════════════════════════════════════════════════════════
// DEBUGGER
// ════════════════════════════════════════════════════════════════════════════
const Debugger=(()=>{
  const trace=[];

  function addTrace(event){
    trace.push(event);
    render();
    if(event.state_snapshot){
      document.getElementById('state-json').textContent=JSON.stringify(event.state_snapshot,null,2);
    }
  }

  function render(){
    const el=document.getElementById('debug-trace');
    el.innerHTML=trace.slice(-50).map(e=>{
      let cls='trace-item', icon='●', extra='';
      if(e.type==='node_start'){cls+=' ti-running';icon='▶';}
      else if(e.type==='node_done'){cls+=' ti-success';icon='✓';
        if(e.output) extra=`<div class="ti-output">${esc(e.output.slice(0,300))}</div>`;}
      else if(e.type==='node_error'){cls+=' ti-error';icon='✗';
        extra=`<div class="ti-output" style="color:var(--danger)">${esc(e.error||'')}</div>`;}
      else if(e.type==='breakpoint'){cls+=' ti-error';icon='🔴';}
      else if(e.type==='complete'){icon='■';}
      return`<div class="${cls}" onclick="Studio.highlightNode('${e.node_id||''}')">
        <div class="ti-name">${icon} ${esc(e.label||e.type)}</div>
        <div class="ti-meta">${e.node_type||''} ${e.latency_ms?`· ${e.latency_ms}ms`:''}</div>
        ${extra}
      </div>`;
    }).join('');
    el.scrollTop=el.scrollHeight;
  }

  function clearTrace(){trace.length=0;render();document.getElementById('debug-status').textContent='Cleared';}

  async function fullRun(){
    await Studio.runWorkflow(true);
  }

  async function stepRun(){
    notify('Step execution not yet implemented — use breakpoints with Run','info');
  }

  function clearBreakpoints(){
    breakpoints.clear();
    document.querySelectorAll('.flow-node.breakpoint').forEach(el=>{
      el.classList.remove('breakpoint');
      const btn=el.querySelector('.fn-icon-btn');
      if(btn) btn.textContent='⚪';
    });
    notify('All breakpoints cleared','info');
  }

  return{addTrace,render,clearTrace,fullRun,stepRun,clearBreakpoints};
})();

// ════════════════════════════════════════════════════════════════════════════
// MONITOR
// ════════════════════════════════════════════════════════════════════════════
const Monitor=(()=>{
  async function refresh(){
    if(!currentWorkflowId) return;
    try{
      const stats=await apiFetch(`/api/workflows/${currentWorkflowId}/metrics-summary`);
      renderMetrics(stats);
      const runs=await apiFetch(`/api/workflows/${currentWorkflowId}/runs?limit=20`);
      renderRuns(runs);
    }catch(e){notify('Monitor refresh failed','err');}
  }

  function renderMetrics(s){
    const el=document.getElementById('monitor-metrics');
    const rate=s.success_rate||0;
    el.innerHTML=`
      <div class="metric-card"><div class="metric-val">${s.total_runs||0}</div><div class="metric-label">Total Runs</div></div>
      <div class="metric-card"><div class="metric-val" style="color:var(--success)">${rate}%</div><div class="metric-label">Success Rate<div class="chart-bar"><div class="chart-bar-fill" style="width:${rate}%"></div></div></div></div>
      <div class="metric-card"><div class="metric-val">${s.avg_duration_ms||0}<span style="font-size:14px">ms</span></div><div class="metric-label">Avg Duration</div></div>
      <div class="metric-card"><div class="metric-val" style="color:var(--danger)">${s.failed_count||0}</div><div class="metric-label">Failed Runs</div></div>`;
    // Node stats
    const nsEl=document.getElementById('monitor-node-stats');
    if(s.node_stats&&s.node_stats.length){
      nsEl.innerHTML=s.node_stats.slice(0,8).map(n=>`
        <div class="run-row">
          <span>${esc(n.node_type)}</span>
          <span style="color:var(--text-muted)">${n.calls} calls</span>
          <span style="color:var(--accent)">${Math.round(n.avg_ms||0)}ms avg</span>
        </div>`).join('');
    } else {
      nsEl.innerHTML='<p style="font-size:11px;color:var(--text-muted);padding:8px">No node stats yet</p>';
    }
  }

  function renderRuns(runs){
    const el=document.getElementById('monitor-runs');
    if(!runs||!runs.length){el.innerHTML='<p style="font-size:11px;color:var(--text-muted);padding:8px">No runs yet</p>';return;}
    el.innerHTML=runs.map(r=>`
      <div class="run-row" onclick="Monitor.showRunDetail('${r.run_id}')">
        <span style="font-family:monospace;font-size:10px;color:var(--text-muted)">${r.run_id.slice(0,8)}…</span>
        <span class="run-status rs-${r.status==='success'?'success':r.status==='failed'?'failed':'running'}">${r.status||'?'}</span>
        <span style="font-size:10px;color:var(--text-muted)">${r.duration_ms||0}ms</span>
        <span style="font-size:10px;color:var(--text-muted)">${(r.started_at||'').slice(0,16)}</span>
      </div>`).join('');
  }

  async function showRunDetail(runId){
    window._lastRunLogs=await apiFetch(`/api/workflow-runs/${runId}/nodes`).catch(()=>[]);
    if(lastSelectedNode) Inspector.show(lastSelectedNode);
    Inspector.switchTab('output');
  }

  return{refresh,renderMetrics,renderRuns,showRunDetail};
})();

// ════════════════════════════════════════════════════════════════════════════
// TEMPLATES MANAGER
// ════════════════════════════════════════════════════════════════════════════
const TemplatesMgr=(()=>{
  let allTemplates=[];

  async function load(){
    try{allTemplates=await apiFetch('/api/workflow-templates');render(allTemplates);}
    catch(e){document.getElementById('templates-grid').innerHTML='<p style="padding:12px;color:var(--text-muted);font-size:12px">Failed to load templates</p>';}
  }

  function render(templates){
    const el=document.getElementById('templates-grid');
    if(!templates.length){el.innerHTML='<p style="padding:12px;color:var(--text-muted);font-size:12px">No templates found</p>';return;}
    el.innerHTML='<div class="tpl-grid">'+templates.map(t=>`
      <div class="tpl-card" onclick="TemplatesMgr.use('${t.template_id}')">
        <div class="tpl-name">${esc(t.name)}</div>
        <div class="tpl-desc">${esc(t.description||'')}</div>
        <div class="tpl-cat">${esc(t.category||'')}</div>
        <div>${(t.tags||[]).map(x=>`<span class="tpl-tag">${esc(x)}</span>`).join('')}</div>
      </div>`).join('')+'</div>';
  }

  function filter(q){
    if(!q){render(allTemplates);return;}
    q=q.toLowerCase();
    render(allTemplates.filter(t=>(t.name+t.description+t.category+(t.tags||[]).join()).toLowerCase().includes(q)));
  }

  async function use(templateId){
    const tpl=await apiFetch(`/api/workflow-templates/${templateId}`).catch(()=>null);
    if(!tpl) return notify('Template load failed','err');
    if(!confirm(`Load template "${tpl.name}" into canvas? This replaces current workflow.`)) return;
    const name=document.getElementById('wf-name').value.trim()||tpl.name;
    currentWorkflowId=null;
    nodes=(tpl.graph.nodes||[]).map(n=>({...n,x:n.position?.x||0,y:n.position?.y||0,config:n.config||{},color:n.color||'',group_id:'',collapsed:false,note:''}));
    edges=(tpl.graph.edges||[]).map(e=>({...e,label:e.label||'',condition:e.condition||''}));
    document.getElementById('wf-name').value=tpl.name;
    Nodes.renderAll();
    setTimeout(Canvas.fitView,80);
    Studio.switchTab('designer');
    notify(`Template loaded: ${tpl.name}`,'ok');
  }

  async function saveCurrentAsTemplate(){
    const name=prompt('Template name:',document.getElementById('wf-name').value+' Template');
    if(!name) return;
    const cat=prompt('Category (Agent/RAG/Automation/etc):','Automation')||'Automation';
    const graph=toJSON();
    try{
      await apiFetch('/api/workflow-templates',{method:'POST',body:{name,description:'',category:cat,graph}});
      notify('Template saved','ok');
      load();
    }catch(e){notify('Save failed','err');}
  }

  return{load,filter,use,saveCurrentAsTemplate};
})();

// ════════════════════════════════════════════════════════════════════════════
<<<<<<< HEAD
// CAE WORKFLOW LOADER
// ════════════════════════════════════════════════════════════════════════════
const CAE_WF_ID = 'wf-cae-default';

function _buildCAEGraph(){
  // Stable IDs (no timestamp) so saved graph edges are consistent on reload
  const mk=(id,type,label,x,y)=>({
    id,type,label,x,y,
    config:Nodes.defaultConfig(type),color:'',group_id:'cae',collapsed:false,note:''
  });
  const ass = mk('cae-orch', 'cae_assistant',      'CAE Assistant (CASS)',   500, 60);
  const an  = mk('cae-ansa', 'ansa_agent',          'ANSA Pre-processing',   60,  270);
  const ac  = mk('cae-acod', 'ansa_coder_agent',    'ANSA Coder',            220, 270);
  const anim= mk('cae-anim', 'animator_agent',      'Animator / Post-proc',  380, 270);
  const corr= mk('cae-corr', 'correlation_agent',   'Correlation',           540, 270);
  const ms  = mk('cae-ms',   'model_study_agent',   'Model Study',           700, 270);
  const hpc = mk('cae-hpc',  'hpc_agent',           'HPC Infrastructure',    860, 270);
  const rc  = mk('cae-rc',   'rear_crash_expert',   'Rear Crash Expert',     280, 470);
  const fc  = mk('cae-fc',   'frontal_crash_expert','Frontal Crash Expert',  520, 470);
  const mkE=(src,tgt)=>({
    id:`e-${src.id}-${tgt.id}`,source:src.id,sourceHandle:'result',
    target:tgt.id,targetHandle:'task',label:'delegates',condition:''
  });
  return {
    nodes:[ass,an,ac,anim,corr,ms,hpc,rc,fc],
    edges:[mkE(ass,an),mkE(ass,ac),mkE(ass,anim),mkE(ass,corr),
           mkE(ass,ms),mkE(ass,hpc),mkE(ass,rc),mkE(ass,fc)]
  };
}

async function loadCAEWorkflow(askConfirm=false){
  if(askConfirm && !confirm('Reset canvas to CAE Multi-Agent Workflow? Unsaved changes will be lost.')) return;

  // Try to load saved version from DB first (preserves user edits)
  try{
    const saved = await apiFetch(`/api/workflows/${CAE_WF_ID}`);
    if(saved && saved.graph){
      fromJSON(saved.graph);
      document.getElementById('wf-name').value = saved.name || 'CAE Multi-Agent Workflow';
      currentWorkflowId = CAE_WF_ID;
      setTimeout(Canvas.fitView, 80);
      switchTab('designer');
      notify('CAE Workflow loaded from saved state','ok');
      return;
    }
  }catch(_){}

  // Not in DB — generate defaults and save
  const graph = _buildCAEGraph();
  Studio.loadGraph({nodes:graph.nodes,edges:graph.edges,name:'CAE Multi-Agent Workflow'});
  currentWorkflowId = CAE_WF_ID;

  // Save to DB as the canonical CAE workflow
  try{
    await apiFetch('/api/workflows',{method:'POST',body:{
      workflow_id: CAE_WF_ID,
      name: 'CAE Multi-Agent Workflow',
      description: '9-agent CAE multi-agent workflow: CASS orchestrator + 8 specialist agents',
      graph: toJSON(),
      status: 'active',
    }});
    notify('CAE Workflow loaded — 9 agents, 8 delegation edges  (saved to library)','ok');
  }catch(e){
    notify('CAE Workflow loaded — 9 agents, 8 delegation edges','ok');
  }
}

// ════════════════════════════════════════════════════════════════════════════
=======
>>>>>>> origin/main
// VARIABLES MANAGER
// ════════════════════════════════════════════════════════════════════════════
const VarsMgr=(()=>{
  async function refresh(){
    const scope=document.getElementById('var-scope').value;
    const el=document.getElementById('vars-list');
    try{
      let items=[];
      if(scope==='secrets'){
        items=await apiFetch(`/api/workflow-secrets?workflow_id=${currentWorkflowId||''}`);
      } else {
        const wfId=scope==='global'?'':currentWorkflowId||'';
        items=await apiFetch(`/api/workflow-variables?workflow_id=${wfId}`);
      }
      if(!items.length){el.innerHTML='<p style="font-size:11px;color:var(--text-muted)">No items. Click + Add.</p>';return;}
      el.innerHTML=items.map(v=>`
        <div class="var-row">
          <span class="var-name" title="${esc(v.name)}">${esc(v.name)}</span>
          <span class="var-val" title="${scope==='secrets'?'••••••••':esc(v.value||'')}">
            ${scope==='secrets'?'••••••••':esc((v.value||'').slice(0,30))}</span>
          <span class="ibadge">${esc(v.var_type||v.secret_type||'')}</span>
          <button class="var-del" onclick="VarsMgr.del('${v.var_id||v.secret_id}','${scope}')">✕</button>
        </div>`).join('');
    }catch(e){el.innerHTML='<p style="color:var(--danger);font-size:11px">Load failed</p>';}
  }

  function showAdd(){
    const scope=document.getElementById('var-scope').value;
    const isSecret=scope==='secrets';
    const html=`
      <div class="modal-overlay" id="var-modal">
        <div class="modal-box">
          <div class="modal-hdr"><h3>Add ${isSecret?'Secret':'Variable'}</h3>
            <button class="modal-close" onclick="document.getElementById('var-modal').remove()">✕</button></div>
          <div class="modal-body">
            <div class="ifield"><label>Name</label><input id="vm-name" placeholder="MY_VAR_NAME"></div>
            <div class="ifield"><label>${isSecret?'Secret Value':'Value'}</label>
              <input id="vm-value" type="${isSecret?'password':'text'}" placeholder="${isSecret?'Paste secret here':'Value or {{template}}'}"></div>
            <div class="ifield"><label>Type</label>
              <select id="vm-type">
                ${isSecret?'<option>api_key</option><option>token</option><option>credential</option><option>password</option>'
                :'<option>string</option><option>number</option><option>boolean</option><option>json</option>'}
              </select></div>
            <div class="ifield"><label>Description</label><input id="vm-desc" placeholder="What is this for?"></div>
          </div>
          <div class="modal-footer">
            <button class="tb-btn" onclick="document.getElementById('var-modal').remove()">Cancel</button>
            <button class="tb-btn primary" onclick="VarsMgr.doAdd('${scope}')">Add</button>
          </div>
        </div>
      </div>`;
    document.body.insertAdjacentHTML('beforeend',html);
  }

  async function doAdd(scope){
    const name=document.getElementById('vm-name').value.trim();
    const value=document.getElementById('vm-value').value;
    const type=document.getElementById('vm-type').value;
    const desc=document.getElementById('vm-desc').value;
    if(!name) return notify('Name required','err');
    const wfId=scope==='global'?'':currentWorkflowId||'';
    try{
      if(scope==='secrets'){
        await apiFetch('/api/workflow-secrets',{method:'POST',body:{name,value,secret_type:type,workflow_id:wfId,description:desc}});
      } else {
        await apiFetch('/api/workflow-variables',{method:'POST',body:{name,value,var_type:type,workflow_id:wfId,scope,description:desc}});
      }
      document.getElementById('var-modal').remove();
      refresh(); notify('Added','ok');
    }catch(e){notify('Failed to add','err');}
  }

  async function del(id,scope){
    if(!confirm('Delete this item?')) return;
    const url=scope==='secrets'?`/api/workflow-secrets/${id}`:`/api/workflow-variables/${id}`;
    await apiFetch(url,{method:'DELETE'}).catch(()=>null);
    refresh(); notify('Deleted','ok');
  }

  document.addEventListener('change',e=>{if(e.target.id==='var-scope') refresh();});

  return{refresh,showAdd,doAdd,del};
})();

// ════════════════════════════════════════════════════════════════════════════
// VERSIONS MANAGER
// ════════════════════════════════════════════════════════════════════════════
const VersionsMgr=(()=>{
  async function refresh(){
    if(!currentWorkflowId){document.getElementById('versions-list').innerHTML='<p style="font-size:11px;color:var(--text-muted)">Save workflow first</p>';return;}
    const el=document.getElementById('versions-list');
    try{
      const vers=await apiFetch(`/api/workflows/${currentWorkflowId}/versions`);
      if(!vers.length){el.innerHTML='<p style="font-size:11px;color:var(--text-muted)">No versions yet. Click Save Version.</p>';return;}
      el.innerHTML=vers.map(v=>`
        <div class="ver-row">
          <div style="display:flex;align-items:center;justify-content:space-between">
            <div><span class="ver-num">v${v.version_number}</span>
              ${v.is_published?'<span class="ver-published">published</span>':''}
              <span style="font-size:10px;color:var(--text-muted);margin-left:8px">${esc(v.name||'')}</span>
            </div>
            <div style="display:flex;gap:4px">
              <button class="tb-btn" style="font-size:10px;padding:2px 6px" onclick="VersionsMgr.restore('${v.version_id}')">Restore</button>
              <button class="tb-btn" style="font-size:10px;padding:2px 6px" onclick="VersionsMgr.publish('${v.version_id}')">Publish</button>
            </div>
          </div>
          <div class="ver-meta">${esc(v.change_summary||'—')} · ${(v.created_at||'').slice(0,16)}</div>
        </div>`).join('');
    }catch(e){el.innerHTML='<p style="color:var(--danger);font-size:11px">Load failed</p>';}
  }

  async function createVersion(){
    if(!currentWorkflowId){await Studio.saveWorkflow();if(!currentWorkflowId)return;}
    const summary=prompt('Describe this version (optional):','');
    const graph=JSON.stringify(toJSON());
    const name=document.getElementById('wf-name').value;
    try{
      await apiFetch(`/api/workflows/${currentWorkflowId}/versions`,{method:'POST',
        body:{graph_json:graph,name,change_summary:summary||'Manual save'}});
      notify('Version saved','ok');
      refresh();
    }catch(e){notify('Version save failed','err');}
  }

  async function restore(versionId){
    if(!confirm('Restore this version? Current canvas will be replaced.')) return;
    try{
      await apiFetch(`/api/workflows/${currentWorkflowId}/versions/${versionId}/restore`,{method:'POST'});
      const wf=await apiFetch(`/api/workflows/${currentWorkflowId}`);
      fromJSON(wf.graph);
      document.getElementById('wf-name').value=wf.name;
      notify('Version restored','ok');
    }catch(e){notify('Restore failed','err');}
  }

  async function publish(versionId){
    try{
      await apiFetch(`/api/workflows/${currentWorkflowId}/versions/${versionId}/publish`,{method:'POST'});
      document.getElementById('version-badge').textContent='published';
      notify('Version published','ok');
      refresh();
    }catch(e){notify('Publish failed','err');}
  }

  return{refresh,createVersion,restore,publish};
})();

// ════════════════════════════════════════════════════════════════════════════
// SCHEDULE MANAGER
// ════════════════════════════════════════════════════════════════════════════
const ScheduleMgr=(()=>{
  async function refresh(){
    if(!currentWorkflowId){document.getElementById('schedule-list').innerHTML='<p style="font-size:11px;color:var(--text-muted)">Save workflow first</p>';return;}
    const el=document.getElementById('schedule-list');
    try{
      const scheds=await apiFetch(`/api/workflows/${currentWorkflowId}/schedules`);
      if(!scheds.length){el.innerHTML='<p style="font-size:11px;color:var(--text-muted)">No schedules. Click + Add.</p>';return;}
      el.innerHTML=scheds.map(s=>`
        <div class="sched-row">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <div>
              <div class="sched-name">${esc(s.name||'Schedule')}</div>
              <div class="sched-meta">${esc(s.schedule_type)} ${s.cron_expr?'· '+esc(s.cron_expr):''}</div>
              <div class="sched-meta">Next: ${(s.next_run||'—').slice(0,16)} · Runs: ${s.run_count||0}</div>
            </div>
            <div style="display:flex;gap:4px;align-items:center">
              <span class="toggle-sw ${s.is_active?'on':''}" onclick="ScheduleMgr.toggle('${s.schedule_id}',${!s.is_active})"
                title="${s.is_active?'Disable':'Enable'}">${s.is_active?'●':'○'}</span>
              <button class="tb-btn" style="font-size:10px;padding:2px 6px" onclick="ScheduleMgr.runNow('${s.schedule_id}')">▶ Now</button>
              <button class="tb-btn danger" style="font-size:10px;padding:2px 6px" onclick="ScheduleMgr.del('${s.schedule_id}')">✕</button>
            </div>
          </div>
        </div>`).join('');
    }catch(e){el.innerHTML='<p style="color:var(--danger);font-size:11px">Load failed</p>';}
  }

  function showAdd(){
    const html=`
      <div class="modal-overlay" id="sched-modal">
        <div class="modal-box">
          <div class="modal-hdr"><h3>Add Schedule</h3>
            <button class="modal-close" onclick="document.getElementById('sched-modal').remove()">✕</button></div>
          <div class="modal-body">
            <div class="ifield"><label>Schedule Name</label><input id="sm-name" value="Daily Run"></div>
            <div class="ifield"><label>Type</label>
              <select id="sm-type" onchange="ScheduleMgr.onTypeChange()">
                <option value="cron">Cron</option><option value="daily">Daily</option>
                <option value="weekly">Weekly</option><option value="monthly">Monthly</option>
                <option value="on_demand">On Demand</option>
              </select></div>
            <div class="ifield" id="sm-cron-row">
              <label>Cron Expression</label>
              <input id="sm-cron" value="0 9 * * 1-5" style="font-family:monospace">
              <div style="font-size:10px;color:var(--text-muted);margin-top:2px">min hour day month weekday · weekdays at 9am = <code>0 9 * * 1-5</code></div>
            </div>
            <div class="ifield"><label>Task Input (optional)</label>
              <textarea id="sm-input" placeholder='{"task":"Run workflow"}'></textarea></div>
          </div>
          <div class="modal-footer">
            <button class="tb-btn" onclick="document.getElementById('sched-modal').remove()">Cancel</button>
            <button class="tb-btn primary" onclick="ScheduleMgr.doAdd()">Add Schedule</button>
          </div>
        </div>
      </div>`;
    document.body.insertAdjacentHTML('beforeend',html);
  }

  function onTypeChange(){
    const t=document.getElementById('sm-type').value;
    document.getElementById('sm-cron-row').style.display=t==='cron'?'':'none';
  }

  async function doAdd(){
    if(!currentWorkflowId){await Studio.saveWorkflow();if(!currentWorkflowId)return;}
    const name=document.getElementById('sm-name').value;
    const type=document.getElementById('sm-type').value;
    const cron=document.getElementById('sm-cron').value;
    const input=document.getElementById('sm-input').value;
    try{
      let inputData={};
      if(input.trim()){try{inputData=JSON.parse(input);}catch(_){inputData={task:input};}}
      await apiFetch(`/api/workflows/${currentWorkflowId}/schedules`,{method:'POST',
        body:{name,schedule_type:type,cron_expr:type==='cron'?cron:'',input_data:inputData}});
      document.getElementById('sched-modal').remove();
      refresh(); notify('Schedule added','ok');
    }catch(e){notify('Add failed','err');}
  }

  async function toggle(id,active){
    await apiFetch(`/api/workflow-schedules/${id}/toggle`,{method:'PUT',body:{is_active:active}}).catch(()=>null);
    refresh();
  }

  async function del(id){
    if(!confirm('Delete this schedule?')) return;
    await apiFetch(`/api/workflow-schedules/${id}`,{method:'DELETE'}).catch(()=>null);
    refresh(); notify('Deleted','ok');
  }

  async function runNow(id){
    await apiFetch(`/api/workflow-schedules/${id}/trigger`,{method:'POST'}).catch(()=>null);
    notify('Triggered!','ok');
  }

  return{refresh,showAdd,onTypeChange,doAdd,toggle,del,runNow};
})();

// ════════════════════════════════════════════════════════════════════════════
// SERIALIZATION
// ════════════════════════════════════════════════════════════════════════════
function toJSON(){
  return{
    nodes:nodes.map(n=>({id:n.id,type:n.type,label:n.label,
      position:{x:n.x,y:n.y},config:n.config||{},
      color:n.color||'',group_id:n.group_id||'',collapsed:n.collapsed||false,note:n.note||''})),
    edges:edges.map(e=>({id:e.id,source:e.source,sourceHandle:e.sourceHandle||'output',
      target:e.target,targetHandle:e.targetHandle||'input',
      label:e.label||'',condition:e.condition||''})),
    viewport:{x:Canvas.getPan().x,y:Canvas.getPan().y,scale:Canvas.getScale()},
    groups:groups, sticky_notes:stickyNotes,
  };
}

function fromJSON(data){
  nodes=(data.nodes||[]).map(n=>({
    id:n.id,type:n.type,label:n.label,
    x:n.position?.x||n.x||0, y:n.position?.y||n.y||0,
    config:n.config||{},color:n.color||'',group_id:n.group_id||'',
    collapsed:n.collapsed||false,note:n.note||'',
  }));
  edges=(data.edges||[]).map(e=>({
<<<<<<< HEAD
    id:e.id,source:e.source,
    // Handle both camelCase (JS) and snake_case (Python API serialization)
    sourceHandle:e.sourceHandle||e.source_handle||'output',
    target:e.target,
    targetHandle:e.targetHandle||e.target_handle||'input',
=======
    id:e.id,source:e.source,sourceHandle:e.sourceHandle||'output',
    target:e.target,targetHandle:e.targetHandle||'input',
>>>>>>> origin/main
    label:e.label||'',condition:e.condition||'',
  }));
  if(data.viewport){Canvas.setPan({x:data.viewport.x||0,y:data.viewport.y||0});Canvas.setScale(data.viewport.scale||1);}
  groups=data.groups||[];
  stickyNotes=data.sticky_notes||[];
  Nodes.renderAll();
}

// ════════════════════════════════════════════════════════════════════════════
// API HELPERS
// ════════════════════════════════════════════════════════════════════════════
async function apiFetch(url,opts={}){
  const res=await fetch(url,{
    method:opts.method||'GET',
    headers:{'Content-Type':'application/json',...(opts.headers||{})},
    body:opts.body?JSON.stringify(opts.body):undefined,
  });
  if(!res.ok){const t=await res.text().catch(()=>'');throw new Error(t||res.statusText);}
  if(res.status===204) return null;
  return res.json();
}

async function loadMeta(){
  const[tools,agents,servers,models]=await Promise.all([
    apiFetch('/api/tools-list').catch(()=>[]),
    apiFetch('/api/agents-list').catch(()=>[]),
    apiFetch('/api/mcp/servers-list').catch(()=>[]),
    apiFetch('/api/models-list').catch(()=>[]),
  ]);
  availableTools=Array.isArray(tools)?tools:[];
  availableAgents=Array.isArray(agents)?agents:[];
  availableMcpServers=Array.isArray(servers)?servers:[];
  availableModels=Array.isArray(models)?models:[];
}

// ════════════════════════════════════════════════════════════════════════════
// MAIN STUDIO CONTROLLER
// ════════════════════════════════════════════════════════════════════════════
const Studio=(()=>{
  let activeTab='designer';

  function switchTab(tab){
    activeTab=tab;
    document.querySelectorAll('.stab').forEach(t=>t.classList.toggle('active',t.dataset.tab===tab));
    document.querySelectorAll('.tab-content').forEach(c=>c.classList.toggle('active',c.id==='tab-'+tab));
    if(tab==='monitor'){Monitor.refresh();}
    else if(tab==='templates'){TemplatesMgr.load();}
    else if(tab==='variables'){VarsMgr.refresh();}
    else if(tab==='versions'){VersionsMgr.refresh();}
    else if(tab==='schedule'){ScheduleMgr.refresh();}
  }

  function newWorkflow(){
<<<<<<< HEAD
    if(!confirm('Create a blank workflow? (The CAE workflow is saved in the library — use Load to get it back.)')) return;
    nodes=[];
    edges=[];
    currentWorkflowId=null; undoStack.length=0; redoStack.length=0;
    document.getElementById('wf-name').value='New Workflow';
    document.getElementById('version-badge').textContent='v1 · draft';
    Nodes.renderAll(); Nodes.clearNodeStatuses(); Inspector.clear();
    setTimeout(Canvas.fitView,60);
    setStatus('Blank canvas — drag node types from the palette to get started');
=======
    if(!confirm('Start a new workflow? Unsaved changes will be lost.')) return;
    nodes=[{id:'n-start',type:'start',label:'Start',x:100,y:220,config:{},color:'',group_id:'',collapsed:false,note:''},
           {id:'n-end',type:'end',label:'End',x:560,y:220,config:{},color:'',group_id:'',collapsed:false,note:''}];
    edges=[{id:'e-start',source:'n-start',sourceHandle:'output',target:'n-end',targetHandle:'input',label:'',condition:''}];
    currentWorkflowId=null; undoStack.length=0; redoStack.length=0;
    document.getElementById('wf-name').value='My Workflow';
    document.getElementById('version-badge').textContent='v1 · draft';
    Nodes.renderAll(); Nodes.clearNodeStatuses(); Inspector.clear();
    setTimeout(Canvas.fitView,60);
    setStatus('New workflow');
>>>>>>> origin/main
  }

  async function saveWorkflow(){
    const name=document.getElementById('wf-name').value.trim()||'Untitled';
    const graph=toJSON();
    const payload={
      workflow_id:currentWorkflowId||('wf-'+Date.now()),
      name,description:'',graph,status:'draft',
    };
    currentWorkflowId=payload.workflow_id;
    try{
      await apiFetch('/api/workflows',{method:'POST',body:payload});
      setStatus(`Saved: ${name}`);
      notify(`Workflow saved: ${name}`,'ok');
    }catch(e){setStatus('Save failed: '+e.message);notify('Save failed: '+e.message,'err');}
  }

  async function showLoad(){
    try{
      const list=await apiFetch('/api/workflows');
      const html=`
        <div class="modal-overlay" id="load-modal">
          <div class="modal-box">
            <div class="modal-hdr"><h3>Load Workflow</h3>
              <button class="modal-close" onclick="document.getElementById('load-modal').remove()">✕</button></div>
            <div class="modal-body" style="padding:0">
              ${list.length?list.map(w=>`
                <div style="padding:10px 16px;cursor:pointer;border-bottom:1px solid var(--border);transition:background .1s"
                     onmouseover="this.style.background='var(--bg-hover)'" onmouseout="this.style.background=''"
                     onclick="Studio.loadWorkflow('${w.workflow_id}');document.getElementById('load-modal').remove()">
                  <div style="font-weight:600;font-size:13px">${esc(w.name)}</div>
                  <div style="font-size:11px;color:var(--text-muted)">${(w.updated_at||w.created_at||'').slice(0,16)}</div>
                </div>`).join('')
              :'<p style="padding:20px;color:var(--text-muted);text-align:center;font-size:13px">No saved workflows</p>'}
            </div>
          </div>
        </div>`;
      document.body.insertAdjacentHTML('beforeend',html);
    }catch(e){notify('Load list failed: '+e.message,'err');}
  }

  async function loadWorkflow(wfId){
    try{
      const wf=await apiFetch(`/api/workflows/${wfId}`);
      currentWorkflowId=wf.workflow_id;
      document.getElementById('wf-name').value=wf.name;
      document.getElementById('version-badge').textContent=`v${wf.current_version||1} · ${wf.status||'draft'}`;
      fromJSON(wf.graph);
      setTimeout(Canvas.fitView,60);
      setStatus(`Loaded: ${wf.name}`);
      notify(`Loaded: ${wf.name}`,'ok');
    }catch(e){notify('Load error: '+e.message,'err');}
  }

  async function runWorkflow(debugRun=false){
    const task=prompt('Task / input for this workflow:','Analyze and summarize');
    if(!task) return;
    await saveWorkflow();
    setStatus('Running…');
    Nodes.clearNodeStatuses();
    Debugger.clearTrace();
    if(debugRun) switchTab('debugger');
    document.getElementById('debug-status').textContent='Running…';

    try{
      const bps=[...breakpoints];
      const res=await fetch('/api/workflows/'+currentWorkflowId+'/run',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({task,breakpoints:bps}),
      });
      if(!res.ok) throw new Error(await res.text());
      const reader=res.body?.getReader();
      const decoder=new TextDecoder();
      while(reader){
        const{done,value}=await reader.read();
        if(done) break;
        const text=decoder.decode(value);
        const lines=text.split('\n').filter(l=>l.startsWith('data:'));
        for(const line of lines){
          try{
            const evt=JSON.parse(line.slice(5));
            if(evt.type==='node_start') Nodes.setNodeStatus(evt.node_id,'running');
            else if(evt.type==='node_done'){Nodes.setNodeStatus(evt.node_id,'success');Debugger.addTrace(evt);}
            else if(evt.type==='node_error'){Nodes.setNodeStatus(evt.node_id,'error');Debugger.addTrace(evt);}
            else if(evt.type==='breakpoint') Debugger.addTrace(evt);
            else if(evt.type==='complete'){
              setStatus('Run complete ✓');
              document.getElementById('debug-status').textContent='Completed · '+(evt.errors?.length||0)+' error(s)';
              Debugger.addTrace(evt);
              notify('Workflow completed: '+(evt.errors?.length?`${evt.errors.length} error(s)`:'Success'),evt.errors?.length?'err':'ok');
            }
          }catch(_){}
        }
      }
    }catch(e){
      setStatus('Run failed: '+e.message);
      notify('Run failed: '+e.message,'err');
      document.getElementById('debug-status').textContent='Failed';
    }
  }

  function toggleDebug(){
    debugMode=!debugMode;
    document.getElementById('btn-debug').classList.toggle('active',debugMode);
    if(debugMode) switchTab('debugger');
    notify(debugMode?'Debug mode ON':'Debug mode OFF','info');
  }

  function highlightNode(nodeId){
    if(!nodeId) return;
    document.querySelectorAll('.flow-node').forEach(el=>el.style.outline='');
    const el=document.getElementById('nd-'+nodeId);
    if(el){
      el.style.outline='2px solid var(--accent)';
      setTimeout(()=>{if(el) el.style.outline='';},2000);
    }
  }

  function addStickyNote(){
    const pos=Canvas.screenToCanvas(wrap().clientWidth/2,wrap().clientHeight/2);
    const note={id:'sn-'+Date.now(),x:pos.x,y:pos.y,text:'📝 Note',width:160,height:80};
    stickyNotes.push(note);
    renderStickyNote(note);
  }

  function renderStickyNote(note){
    const el=document.createElement('div');
    el.className='sticky-note'; el.id='sn-'+note.id;
    el.style.left=note.x+'px'; el.style.top=note.y+'px';
    el.style.width=note.width+'px'; el.style.height=note.height+'px';
    el.innerHTML=`<button class="sn-close" onclick="this.parentElement.remove()">✕</button>
      <textarea onchange="Studio.updateStickyNote('${note.id}',this.value)">${esc(note.text)}</textarea>`;
    el.addEventListener('mousedown',e=>{
      if(e.target.tagName==='TEXTAREA'||e.target.tagName==='BUTTON') return;
      e.stopPropagation();
      const s={x:e.clientX-note.x*Canvas.getScale(),y:e.clientY-note.y*Canvas.getScale()};
      const onMove=ev=>{
        note.x=(ev.clientX-s.x)/Canvas.getScale();
        note.y=(ev.clientY-s.y)/Canvas.getScale();
        el.style.left=note.x+'px'; el.style.top=note.y+'px';
      };
      document.addEventListener('mousemove',onMove);
      document.addEventListener('mouseup',()=>document.removeEventListener('mousemove',onMove),{once:true});
    });
    nodeLayer().appendChild(el);
  }

  function updateStickyNote(id,text){
    const n=stickyNotes.find(x=>x.id===id);
    if(n) n.text=text;
  }

  async function showExport(){
    const graph=toJSON();
    const data={name:document.getElementById('wf-name').value,workflow_id:currentWorkflowId,graph,exported_at:new Date().toISOString()};
    const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
    const url=URL.createObjectURL(blob);
    const a=document.createElement('a');a.href=url;a.download=`workflow-${Date.now()}.json`;a.click();
    URL.revokeObjectURL(url);
    notify('Workflow exported','ok');
  }

  function showImport(){
    const html=`
      <div class="modal-overlay" id="import-modal">
        <div class="modal-box">
          <div class="modal-hdr"><h3>Import Workflow</h3>
            <button class="modal-close" onclick="document.getElementById('import-modal').remove()">✕</button></div>
          <div class="modal-body">
            <div class="ifield"><label>JSON File</label>
              <input type="file" id="import-file" accept=".json" style="color:var(--text-primary)"></div>
            <div class="ifield"><label>Or Paste JSON</label>
              <textarea id="import-json" style="min-height:120px;font-family:monospace;font-size:11px" placeholder='{"nodes":[],"edges":[]}'></textarea></div>
          </div>
          <div class="modal-footer">
            <button class="tb-btn" onclick="document.getElementById('import-modal').remove()">Cancel</button>
            <button class="tb-btn primary" onclick="Studio.doImport()">Import</button>
          </div>
        </div>
      </div>`;
    document.body.insertAdjacentHTML('beforeend',html);
    document.getElementById('import-file').onchange=e=>{
      const f=e.target.files[0];if(!f) return;
      const r=new FileReader();r.onload=ev=>document.getElementById('import-json').value=ev.target.result;
      r.readAsText(f);
    };
  }

  async function doImport(){
    const raw=document.getElementById('import-json').value.trim();
    if(!raw) return notify('Paste JSON first','err');
    try{
      const data=JSON.parse(raw);
      const graph=data.graph||data;
      fromJSON(graph);
      if(data.name) document.getElementById('wf-name').value=data.name;
      currentWorkflowId=null;
      document.getElementById('import-modal').remove();
      setTimeout(Canvas.fitView,60);
      notify('Workflow imported','ok');
    }catch(e){notify('Import failed: '+e.message,'err');}
  }

  async function createVersion(){
    await VersionsMgr.createVersion();
  }

<<<<<<< HEAD
  function loadGraph(data){
    fromJSON({nodes:data.nodes||[],edges:data.edges||[]});
    if(data.name) document.getElementById('wf-name').value=data.name;
    currentWorkflowId=null;
    setTimeout(Canvas.fitView,80);
    switchTab('designer');
  }

  return{switchTab,newWorkflow,saveWorkflow,showLoad,loadWorkflow,runWorkflow,
         toggleDebug,highlightNode,addStickyNote,updateStickyNote,
         showExport,showImport,doImport,createVersion,loadGraph};
=======
  return{switchTab,newWorkflow,saveWorkflow,showLoad,loadWorkflow,runWorkflow,
         toggleDebug,highlightNode,addStickyNote,updateStickyNote,
         showExport,showImport,doImport,createVersion};
>>>>>>> origin/main
})();

// ════════════════════════════════════════════════════════════════════════════
// CANVAS SELECTION (rubber-band)
// ════════════════════════════════════════════════════════════════════════════
(()=>{
  let selStart=null, selBox=null;
  const sb=document.getElementById('select-box');
  wrap().addEventListener('mousedown',e=>{
    if(e.button!==0) return;
    if(e.altKey||e.target.closest('.flow-node')||e.target.closest('.port')||e.target.closest('.sticky-note')) return;
    if(e.target===wrap()||e.target.id==='grid-cvs'||e.target.id==='node-layer'||e.target.tagName==='svg'){
      // Click on empty canvas — clear selection
      if(!e.shiftKey){
        selectedIds.clear();
        Nodes.updateSelectionClasses();
        Inspector.clear();
      }
      // Rubber-band selection
      const r=wrap().getBoundingClientRect();
      selStart={x:e.clientX-r.left,y:e.clientY-r.top};
      sb.style.display='block';sb.style.left=selStart.x+'px';sb.style.top=selStart.y+'px';
      sb.style.width='0';sb.style.height='0';
      const onMove=ev=>{
        if(!selStart) return;
        const cx=ev.clientX-r.left, cy=ev.clientY-r.top;
        const x=Math.min(selStart.x,cx), y=Math.min(selStart.y,cy);
        const w=Math.abs(cx-selStart.x), h=Math.abs(cy-selStart.y);
        sb.style.left=x+'px';sb.style.top=y+'px';sb.style.width=w+'px';sb.style.height=h+'px';
      };
      const onUp=ev=>{
        if(!selStart){document.removeEventListener('mousemove',onMove);return;}
        const cx=ev.clientX-r.left, cy=ev.clientY-r.top;
        const bx=Math.min(selStart.x,cx), by=Math.min(selStart.y,cy);
        const bw=Math.abs(cx-selStart.x), bh=Math.abs(cy-selStart.y);
        if(bw>5&&bh>5){
          selectedIds.clear();
          nodes.forEach(n=>{
            const sc=Canvas.canvasToScreen(n.x,n.y);
            if(sc.x>=bx&&sc.x<=bx+bw&&sc.y>=by&&sc.y<=by+bh) selectedIds.add(n.id);
          });
          Nodes.updateSelectionClasses();
          if(selectedIds.size===1){
            const n=nodes.find(x=>x.id===[...selectedIds][0]);
            if(n) Inspector.show(n);
          }
        }
        sb.style.display='none';selStart=null;
        document.removeEventListener('mousemove',onMove);
      };
      document.addEventListener('mousemove',onMove);
      document.addEventListener('mouseup',onUp,{once:true});
    }
  });
})();

// ════════════════════════════════════════════════════════════════════════════
// KEYBOARD SHORTCUTS
// ════════════════════════════════════════════════════════════════════════════
document.addEventListener('keydown',e=>{
  const tag=document.activeElement.tagName;
  if(tag==='INPUT'||tag==='TEXTAREA'||tag==='SELECT') return;
  if(e.ctrlKey||e.metaKey){
    if(e.key==='s'){e.preventDefault();Studio.saveWorkflow();}
    else if(e.key==='n'){e.preventDefault();Studio.newWorkflow();}
    else if(e.key==='z'){e.preventDefault();undo();}
    else if(e.key==='y'||e.key==='Z'){e.preventDefault();redo();}
    else if(e.key==='c'){e.preventDefault();Nodes.copySelected();}
    else if(e.key==='v'){e.preventDefault();Nodes.pasteClipboard();}
    else if(e.key==='a'){e.preventDefault();nodes.forEach(n=>selectedIds.add(n.id));Nodes.updateSelectionClasses();}
    else if(e.key==='d'){e.preventDefault();Nodes.copySelected();Nodes.pasteClipboard();}
  }
  else if(e.key==='Delete'||e.key==='Backspace') Nodes.deleteSelected();
  else if(e.key==='+') Canvas.zoomIn();
  else if(e.key==='-') Canvas.zoomOut();
  else if(e.key==='f'||e.key==='F') Canvas.fitView();
  else if(e.key==='F5'){e.preventDefault();Studio.runWorkflow();}
  else if(e.key==='Escape'){selectedIds.clear();Nodes.updateSelectionClasses();Inspector.clear();}
});

// ════════════════════════════════════════════════════════════════════════════
// PANEL RESIZE
// ════════════════════════════════════════════════════════════════════════════
(()=>{
  function makeResizable(handleId, panelId, side){
    const handle=document.getElementById(handleId);
    const panel=document.getElementById(panelId);
    if(!handle||!panel) return;
    handle.addEventListener('mousedown',e=>{
      e.preventDefault();
      const startX=e.clientX, startW=panel.offsetWidth;
      const onMove=ev=>{
        const dx=side==='right'?startX-ev.clientX:ev.clientX-startX;
        const newW=Math.max(160,Math.min(440,startW+dx));
        panel.style.width=newW+'px';
        Canvas.drawGrid();renderAllEdges();
      };
      const onUp=()=>{document.removeEventListener('mousemove',onMove);};
      document.addEventListener('mousemove',onMove);
      document.addEventListener('mouseup',onUp,{once:true});
    });
  }
  makeResizable('left-resize','left-panel','left');
  makeResizable('right-resize','right-panel','right');
})();

// ════════════════════════════════════════════════════════════════════════════
// NOTIFICATIONS
// ════════════════════════════════════════════════════════════════════════════
function notify(msg,type='info'){
  const el=document.createElement('div');
  el.className=`notif ${type}`;
  el.textContent=msg;
  document.getElementById('notify').appendChild(el);
  setTimeout(()=>el.remove(),3500);
}

// ════════════════════════════════════════════════════════════════════════════
// UTILITIES
// ════════════════════════════════════════════════════════════════════════════
function setStatus(msg){document.getElementById('status-bar').textContent=msg;}
function esc(s){return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}

// ════════════════════════════════════════════════════════════════════════════
// INIT
// ════════════════════════════════════════════════════════════════════════════
document.addEventListener('DOMContentLoaded',async()=>{
  try{
    Canvas.initPanZoom();
    Palette.build();
<<<<<<< HEAD
    await loadMeta();
    // Load CAE workflow from DB (or generate + save on first run)
    await loadCAEWorkflow(false);
    TemplatesMgr.load();
    setStatus('CAE Multi-Agent Workflow Studio — select a node to inspect or edit its configuration');
=======
    // Default starter workflow
    nodes=[
      {id:'n-start',type:'start',label:'Start',x:80,y:200,config:{},color:'',group_id:'',collapsed:false,note:''},
      {id:'n-agent',type:'agent',label:'AI Agent',x:320,y:200,config:{system_prompt:'You are a helpful AI assistant.',model:'',agent_id:'',temperature:0.7},color:'',group_id:'',collapsed:false,note:''},
      {id:'n-end',type:'end',label:'End',x:570,y:200,config:{},color:'',group_id:'',collapsed:false,note:''},
    ];
    edges=[
      {id:'e-1',source:'n-start',sourceHandle:'output',target:'n-agent',targetHandle:'input',label:'',condition:''},
      {id:'e-2',source:'n-agent',sourceHandle:'output',target:'n-end',targetHandle:'input',label:'',condition:''},
    ];
    Nodes.renderAll();
    setTimeout(Canvas.fitView,80);
    await loadMeta();
    TemplatesMgr.load();
    setStatus('Enterprise Workflow Studio ready — drag nodes from the left panel');
    notify('Enterprise Workflow Studio loaded','ok');
>>>>>>> origin/main
  }catch(err){
    console.error('Studio init error:',err);
    setStatus('Init error: '+err.message);
  }
});
</script>
</body>
</html>"""


# ─── NiceGUI page ─────────────────────────────────────────────────────────────

def _require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


@ui.page("/workflow-studio")
async def workflow_studio_page():
<<<<<<< HEAD
    """Embedded workflow studio inside nav bar (accessible directly too)."""
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("workflows"):
        return
    nav_bar("workflows")
    ui.add_head_html("""<style>
    body { overflow: hidden !important; }
    #wf-studio-frame {
        position: fixed;
        left: 0; right: 0; bottom: 0;
        width: 100%; border: none;
        z-index: 10;
        top: 52px;
    }
    </style>""")
    ui.add_body_html("""
<iframe id="wf-studio-frame" src="/workflow-studio-editor?embedded=1"
        allow="clipboard-read; clipboard-write"></iframe>
<script>
(function(){
  function fit(){
    var hdr = document.querySelector('.q-header');
    var fr  = document.getElementById('wf-studio-frame');
    if(!hdr || !fr) return;
    var top = hdr.getBoundingClientRect().bottom;
    fr.style.top    = top + 'px';
    fr.style.height = (window.innerHeight - top) + 'px';
  }
  fit();
  setTimeout(fit, 100);
  setTimeout(fit, 400);
  window.addEventListener('resize', fit);
})();
</script>
""")
=======
    if not _require_auth():
        return
    ui.navigate.to("/workflow-studio-editor")
>>>>>>> origin/main


# ─── FastAPI routes ────────────────────────────────────────────────────────────

def register_studio_routes(fastapi_app):
    from fastapi import HTTPException
    from fastapi.responses import StreamingResponse
    from pydantic import BaseModel
    import asyncio, json as _json

    # ── Serve the studio HTML ──────────────────────────────────────────────
    @fastapi_app.get("/workflow-studio-editor", response_class=HTMLResponse)
    async def studio_editor():
        return HTMLResponse(STUDIO_HTML)

    # ── Workflow CRUD (extended) ───────────────────────────────────────────
    @fastapi_app.get("/api/workflows")
    async def list_workflows_s():
        from workflows.storage import workflow_storage
        return await workflow_storage.list_all()

    @fastapi_app.get("/api/workflows/{workflow_id}")
    async def get_workflow_s(workflow_id: str):
        from workflows.storage import workflow_storage
        wf = await workflow_storage.get(workflow_id)
        if not wf:
            raise HTTPException(404, "Not found")
        return _json.loads(wf.model_dump_json())

    @fastapi_app.post("/api/workflows")
    async def save_workflow_s(request: Request):
        from workflows.storage import workflow_storage
        from workflows.models import Workflow, WorkflowGraph
        data = await request.json()
        graph = WorkflowGraph.model_validate(data.get("graph", {"nodes": [], "edges": []}))
        wf = Workflow(
            workflow_id=data.get("workflow_id", str(uuid.uuid4())),
            name=data.get("name", "Untitled"),
            description=data.get("description", ""),
            graph=graph, status=data.get("status", "draft"),
        )
        wid = await workflow_storage.save(wf, user_id=1)
        # Log audit
        await _audit(wid, "saved", details={"name": wf.name})
        return {"workflow_id": wid, "status": "saved"}

    @fastapi_app.delete("/api/workflows/{workflow_id}")
    async def delete_workflow_s(workflow_id: str):
        from workflows.storage import workflow_storage
        await workflow_storage.delete(workflow_id)
        return {"status": "deleted"}

    @fastapi_app.post("/api/workflows/{workflow_id}/run")
    async def run_workflow_s(workflow_id: str, request: Request):
        from workflows.storage import workflow_storage
        from workflows.executor import workflow_executor
        from workflows.variables import variable_manager
        from workflows.monitor import workflow_monitor
        import time as _time

        data = await request.json()
        task = data.get("task", "")
        bps = set(data.get("breakpoints", []))
        wf = await workflow_storage.get(workflow_id)
        if not wf:
            raise HTTPException(404, "Workflow not found")

        variables = await variable_manager.load_all_for_execution(workflow_id)
        session_ctx = {"session_id": "api", "user_id": 1, "workspace": "default", "role": "admin"}
        run_id = str(uuid.uuid4())
        t0 = _time.monotonic()

        # Register run in DB
        async with __import__('database.init_db', fromlist=['get_connection']).get_connection() as db:
            await db.execute(
                "INSERT INTO workflow_runs (run_id, workflow_id, session_id, user_id, status, input_data, output_data) VALUES (?,?,?,?,?,?,?)",
                (run_id, workflow_id, "api", 1, "running", _json.dumps({"task": task}), "{}"),
            )
            await db.commit()

        async def event_stream():
            final_status = "success"
            try:
                async for event in workflow_executor.stream_execute(wf, task, session_ctx, variables=variables, run_id=run_id, breakpoints=bps):
                    yield f"data: {_json.dumps(event)}\n\n"
                    if event.get("type") == "complete":
                        final_status = event.get("status", "success")
            except Exception as e:
                yield f"data: {_json.dumps({'type':'error','message':str(e)})}\n\n"
                final_status = "failed"
            finally:
                duration_ms = int((_time.monotonic() - t0) * 1000)
                await workflow_monitor.record_run_completion(workflow_id, run_id, final_status, duration_ms, len(wf.graph.nodes))

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    # ── Versions ──────────────────────────────────────────────────────────
    @fastapi_app.get("/api/workflows/{workflow_id}/versions")
    async def list_versions(workflow_id: str):
        from workflows.versioning import workflow_versioning
        return await workflow_versioning.list_versions(workflow_id)

    @fastapi_app.post("/api/workflows/{workflow_id}/versions")
    async def create_version(workflow_id: str, request: Request):
        from workflows.versioning import workflow_versioning
        data = await request.json()
        vid = await workflow_versioning.create_version(
            workflow_id=workflow_id,
            graph_json=data.get("graph_json", "{}"),
            name=data.get("name", ""),
            change_summary=data.get("change_summary", ""),
            created_by=1,
        )
        return {"version_id": vid}

    @fastapi_app.post("/api/workflows/{workflow_id}/versions/{version_id}/restore")
    async def restore_version(workflow_id: str, version_id: str):
        from workflows.versioning import workflow_versioning
        ok = await workflow_versioning.restore_version(workflow_id, version_id)
        if not ok:
            raise HTTPException(404, "Version not found")
        return {"status": "restored"}

    @fastapi_app.post("/api/workflows/{workflow_id}/versions/{version_id}/publish")
    async def publish_version(workflow_id: str, version_id: str):
        from workflows.versioning import workflow_versioning
        await workflow_versioning.publish_version(workflow_id, version_id)
        return {"status": "published"}

    # ── Templates ─────────────────────────────────────────────────────────
    @fastapi_app.get("/api/workflow-templates")
    async def list_templates(category: str = ""):
        from workflows.templates import template_manager
        return await template_manager.list_templates(category)

    @fastapi_app.post("/api/workflow-templates")
    async def create_template(request: Request):
        from workflows.templates import template_manager
        data = await request.json()
        graph = data.get("graph", {})
        tid = await template_manager.create_template(
            name=data.get("name", "Template"),
            description=data.get("description", ""),
            category=data.get("category", "general"),
            graph_json=_json.dumps(graph),
            tags=data.get("tags", []),
        )
        return {"template_id": tid}

    @fastapi_app.get("/api/workflow-templates/{template_id}")
    async def get_template(template_id: str):
        from workflows.templates import template_manager
        tpl = await template_manager.get_template(template_id)
        if not tpl:
            raise HTTPException(404, "Not found")
        return tpl

    @fastapi_app.delete("/api/workflow-templates/{template_id}")
    async def delete_template(template_id: str):
        from workflows.templates import template_manager
        await template_manager.delete_template(template_id)
        return {"status": "deleted"}

    # ── Variables ─────────────────────────────────────────────────────────
    @fastapi_app.get("/api/workflow-variables")
    async def list_variables(workflow_id: str = ""):
        from workflows.variables import variable_manager
        return await variable_manager.list_variables(workflow_id)

    @fastapi_app.post("/api/workflow-variables")
    async def create_variable(request: Request):
        from workflows.variables import variable_manager
        data = await request.json()
        vid = await variable_manager.set_variable(
            name=data["name"], value=data.get("value", ""),
            var_type=data.get("var_type", "string"),
            workflow_id=data.get("workflow_id", ""),
            scope=data.get("scope", "workflow"),
            description=data.get("description", ""),
        )
        return {"var_id": vid}

    @fastapi_app.delete("/api/workflow-variables/{var_id}")
    async def delete_variable(var_id: str):
        from workflows.variables import variable_manager
        await variable_manager.delete_variable(var_id)
        return {"status": "deleted"}

    # ── Secrets ───────────────────────────────────────────────────────────
    @fastapi_app.get("/api/workflow-secrets")
    async def list_secrets(workflow_id: str = ""):
        from workflows.variables import variable_manager
        return await variable_manager.list_secrets_safe(workflow_id)

    @fastapi_app.post("/api/workflow-secrets")
    async def create_secret(request: Request):
        from workflows.variables import variable_manager
        data = await request.json()
        sid = await variable_manager.set_secret(
            name=data["name"], plaintext_value=data.get("value", ""),
            secret_type=data.get("secret_type", "api_key"),
            workflow_id=data.get("workflow_id", ""),
            description=data.get("description", ""),
        )
        return {"secret_id": sid}

    @fastapi_app.delete("/api/workflow-secrets/{secret_id}")
    async def delete_secret(secret_id: str):
        from workflows.variables import variable_manager
        await variable_manager.delete_secret(secret_id)
        return {"status": "deleted"}

    # ── Schedules ─────────────────────────────────────────────────────────
    @fastapi_app.get("/api/workflows/{workflow_id}/schedules")
    async def list_schedules(workflow_id: str):
        from workflows.scheduler import workflow_scheduler
        return await workflow_scheduler.list_schedules(workflow_id)

    @fastapi_app.post("/api/workflows/{workflow_id}/schedules")
    async def create_schedule(workflow_id: str, request: Request):
        from workflows.scheduler import workflow_scheduler
        data = await request.json()
        sid = await workflow_scheduler.create_schedule(
            workflow_id=workflow_id, name=data.get("name", ""),
            schedule_type=data.get("schedule_type", "cron"),
            cron_expr=data.get("cron_expr", ""),
            input_data=data.get("input_data", {}),
        )
        return {"schedule_id": sid}

    @fastapi_app.put("/api/workflow-schedules/{schedule_id}/toggle")
    async def toggle_schedule(schedule_id: str, request: Request):
        from workflows.scheduler import workflow_scheduler
        data = await request.json()
        await workflow_scheduler.toggle_schedule(schedule_id, data.get("is_active", True))
        return {"status": "updated"}

    @fastapi_app.delete("/api/workflow-schedules/{schedule_id}")
    async def delete_schedule(schedule_id: str):
        from workflows.scheduler import workflow_scheduler
        await workflow_scheduler.delete_schedule(schedule_id)
        return {"status": "deleted"}

    @fastapi_app.post("/api/workflow-schedules/{schedule_id}/trigger")
    async def trigger_schedule(schedule_id: str):
        from workflows.scheduler import workflow_scheduler
        await workflow_scheduler.trigger_now(schedule_id)
        return {"status": "triggered"}

    # ── Monitor ───────────────────────────────────────────────────────────
    @fastapi_app.get("/api/workflows/{workflow_id}/metrics-summary")
    async def workflow_metrics_summary(workflow_id: str, days: int = 30):
        from workflows.monitor import workflow_monitor
        return await workflow_monitor.get_workflow_stats(workflow_id, days)

    @fastapi_app.get("/api/workflows/{workflow_id}/runs")
    async def list_runs(workflow_id: str, limit: int = 50):
        from workflows.monitor import workflow_monitor
        return await workflow_monitor.list_runs(workflow_id, limit)

    @fastapi_app.get("/api/workflow-runs/{run_id}")
    async def get_run(run_id: str):
        from workflows.monitor import workflow_monitor
        detail = await workflow_monitor.get_run_details(run_id)
        if not detail:
            raise HTTPException(404, "Run not found")
        return detail

    @fastapi_app.get("/api/workflow-runs/{run_id}/nodes")
    async def get_run_node_logs(run_id: str):
        from workflows.monitor import workflow_monitor
        return await workflow_monitor.get_node_logs(run_id)

    @fastapi_app.get("/api/workflow-metrics/platform-summary")
    async def platform_metrics(days: int = 7):
        from workflows.monitor import workflow_monitor
        return await workflow_monitor.get_platform_summary(days)

    # ── Audit log helper ──────────────────────────────────────────────────
    async def _audit(workflow_id: str, action: str, details: dict | None = None):
        try:
            from database.init_db import get_connection
            audit_id = str(uuid.uuid4())
            async with get_connection() as db:
                await db.execute(
                    "INSERT INTO workflow_audit (audit_id, workflow_id, action, user_id, username, details) VALUES (?,?,?,?,?,?)",
                    (audit_id, workflow_id, action, 1, "admin", _json.dumps(details or {})),
                )
                await db.commit()
        except Exception:
            pass

    @fastapi_app.get("/api/workflows/{workflow_id}/audit")
    async def workflow_audit_log(workflow_id: str):
        from database.init_db import get_connection
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM workflow_audit WHERE workflow_id=? ORDER BY timestamp DESC LIMIT 100",
                (workflow_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ── Models list ───────────────────────────────────────────────────────
    @fastapi_app.get("/api/models-list")
    async def models_list():
        from models.ollama_client import ollama_client
        try:
            return await ollama_client.list_models()
        except Exception:
            return ["llama3.2", "llama3.1", "mistral", "codellama"]
