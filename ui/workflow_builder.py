"""
n8n-style visual workflow builder.

Served as a standalone full-screen page at /workflow-editor (FastAPI HTMLResponse).
The NiceGUI nav bar's "Workflows" link navigates directly to this URL —
no iframe, no height-collapse issues.
"""

from __future__ import annotations

import json
import uuid

from fastapi import Request
from fastapi.responses import HTMLResponse
from nicegui import ui, app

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
# ─── Full-page canvas HTML ────────────────────────────────────────────────────

FLOW_EDITOR_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Workflow Builder — AI Agent Platform</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:'Inter',system-ui,sans-serif}
html,body{width:100%;height:100%;overflow:hidden}
body{background:#1a1a2e;color:#e2e8f0;display:flex;flex-direction:column}
#toolbar{background:#16213e;border-bottom:1px solid #2d3748;padding:0 16px;display:flex;align-items:center;gap:10px;height:52px;flex-shrink:0;flex-wrap:nowrap;overflow-x:auto}
#toolbar .title{font-weight:700;font-size:15px;color:#90cdf4;white-space:nowrap}
.tb-btn{background:#2d3748;color:#e2e8f0;border:none;padding:6px 14px;border-radius:6px;cursor:pointer;font-size:13px;display:flex;align-items:center;gap:5px;transition:background .15s}
.tb-btn:hover{background:#4a5568}
.tb-btn.primary{background:#3182ce}.tb-btn.primary:hover{background:#2b6cb0}
.tb-btn.success{background:#276749}.tb-btn.success:hover{background:#22543d}
.tb-btn.danger{background:#742a2a}.tb-btn.danger:hover{background:#63171b}
#wf-name-input{background:#2d3748;border:1px solid #4a5568;color:#e2e8f0;padding:5px 10px;border-radius:6px;font-size:14px;width:220px}
#wf-name-input:focus{outline:none;border-color:#63b3ed}
.sep{width:1px;height:24px;background:#2d3748;margin:0 4px}
#status{margin-left:auto;font-size:12px;color:#a0aec0}
.run-output{background:#0d1117;border:1px solid #2d3748;border-radius:6px;padding:8px 12px;font-size:12px;max-width:360px;max-height:80px;overflow:auto;display:none}

#main{display:flex;flex:1;overflow:hidden;min-height:0}
#palette{width:200px;background:#0f172a;border-right:1px solid #2d3748;overflow-y:auto;padding:12px 8px;flex-shrink:0}
#palette h3{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:#718096;margin:0 4px 10px}
.pal-group{margin-bottom:16px}
.pal-group-label{font-size:10px;font-weight:600;color:#4a5568;text-transform:uppercase;letter-spacing:.06em;margin:0 4px 6px;display:block}
.pal-node{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:8px 12px;margin-bottom:6px;cursor:grab;font-size:13px;display:flex;align-items:center;gap:8px;transition:border-color .15s,transform .1s;user-select:none}
.pal-node:hover{border-color:#63b3ed;transform:translateX(2px)}
.pal-node:active{cursor:grabbing}
.pal-icon{font-size:16px;width:22px;text-align:center}

#canvas-wrap{flex:1;position:relative;overflow:hidden;background:#1a1a2e;cursor:default}
#canvas-wrap.connecting{cursor:crosshair}
#grid-canvas{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none}
#svg-layer{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none;overflow:visible}
#node-layer{position:absolute;top:0;left:0}

.flow-node{position:absolute;background:#1e293b;border:2px solid #334155;border-radius:10px;min-width:160px;cursor:move;user-select:none;transition:border-color .15s,box-shadow .15s}
.flow-node.selected{border-color:#63b3ed;box-shadow:0 0 0 3px rgba(99,179,237,.25)}
.flow-node.running{border-color:#f6ad55;animation:pulse 1s infinite}
.flow-node.done{border-color:#68d391}
.flow-node.error-node{border-color:#fc8181}
@keyframes pulse{0%,100%{box-shadow:0 0 0 0 rgba(246,173,85,.4)}50%{box-shadow:0 0 0 6px rgba(246,173,85,0)}}
.fn-header{padding:8px 12px;border-radius:8px 8px 0 0;display:flex;align-items:center;gap:8px;font-weight:600;font-size:13px}
.fn-body{padding:6px 12px 10px;font-size:12px;color:#94a3b8;max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fn-delete{margin-left:auto;background:none;border:none;color:#a0aec0;cursor:pointer;font-size:14px;padding:2px 4px;border-radius:4px;line-height:1}
.fn-delete:hover{background:#742a2a;color:#fc8181}

.port{position:absolute;width:14px;height:14px;border-radius:50%;background:#2d3748;border:2px solid #4a5568;cursor:pointer;transition:background .15s,border-color .15s;z-index:10}
.port:hover,.port.active{background:#3182ce;border-color:#63b3ed}
.port.out{right:-8px}.port.in{left:-8px}
.port-label{position:absolute;font-size:10px;color:#718096;white-space:nowrap}
.port-label.out-label{right:10px}.port-label.in-label{left:10px}

#config-panel{width:280px;background:#0f172a;border-left:1px solid #2d3748;display:flex;flex-direction:column;flex-shrink:0}
#config-panel h3{font-size:13px;font-weight:700;padding:14px 16px 10px;border-bottom:1px solid #2d3748;color:#90cdf4}
#config-inner{flex:1;overflow-y:auto;padding:12px}
.cfg-group{margin-bottom:14px}
.cfg-label{font-size:11px;font-weight:600;color:#718096;text-transform:uppercase;letter-spacing:.06em;margin-bottom:5px;display:block}
.cfg-input,.cfg-select,.cfg-textarea{background:#1e293b;border:1px solid #334155;color:#e2e8f0;padding:7px 10px;border-radius:6px;font-size:13px;width:100%;transition:border-color .15s}
.cfg-input:focus,.cfg-select:focus,.cfg-textarea:focus{outline:none;border-color:#63b3ed}
.cfg-select option{background:#1e293b}
.cfg-textarea{resize:vertical;min-height:80px;font-family:monospace;font-size:12px}
.cfg-save-btn{background:#3182ce;color:#fff;border:none;padding:8px;border-radius:6px;cursor:pointer;width:100%;font-size:13px;font-weight:600;margin-top:6px;transition:background .15s}
.cfg-save-btn:hover{background:#2b6cb0}
.no-selection{color:#4a5568;font-size:13px;text-align:center;padding-top:40px}

edge path{fill:none;stroke:#4a5568;stroke-width:2.5;transition:stroke .15s}
edge path:hover,edge.selected path{stroke:#63b3ed}
edge path.preview{stroke:#63b3ed;stroke-dasharray:6,4;opacity:.7}
</style>
</head>
<body>
<!-- Toolbar -->
<div id="toolbar">
  <a href="/dashboard" style="color:#90cdf4;text-decoration:none;font-size:13px;display:flex;align-items:center;gap:4px;white-space:nowrap;margin-right:4px">← Platform</a>
  <div class="sep"></div>
  <span class="title">⚡ Workflow Builder</span>
  <input id="wf-name-input" type="text" placeholder="Workflow name…" value="My Workflow" style="background:#2d3748;border:1px solid #4a5568;color:#e2e8f0;padding:5px 10px;border-radius:6px;font-size:13px;width:180px">
  <div class="sep"></div>
  <button class="tb-btn" onclick="WF.newWorkflow()">📄 New</button>
  <button class="tb-btn primary" onclick="WF.saveWorkflow()">💾 Save</button>
  <button class="tb-btn" onclick="WF.showLoad()">📂 Load</button>
  <button class="tb-btn success" onclick="WF.runWorkflow()">▶ Run</button>
  <div class="sep"></div>
  <button class="tb-btn" onclick="WF.zoomIn()">+</button>
  <button class="tb-btn" onclick="WF.zoomOut()">−</button>
  <button class="tb-btn" onclick="WF.fitView()">⊡</button>
  <div class="sep"></div>
  <div id="run-output" class="run-output"></div>
  <span id="status" style="margin-left:auto;font-size:12px;color:#a0aec0;white-space:nowrap">Ready</span>
</div>

<div id="main">
  <!-- Node Palette -->
  <div id="palette">
    <h3>Node Types</h3>
    <div class="pal-group">
      <span class="pal-group-label">Flow</span>
      <div class="pal-node" draggable="true" data-type="start"><span class="pal-icon">▶</span>Start</div>
      <div class="pal-node" draggable="true" data-type="end"><span class="pal-icon">■</span>End</div>
      <div class="pal-node" draggable="true" data-type="condition"><span class="pal-icon">⚡</span>Condition</div>
    </div>
    <div class="pal-group">
      <span class="pal-group-label">AI</span>
      <div class="pal-node" draggable="true" data-type="agent"><span class="pal-icon">🤖</span>Agent</div>
      <div class="pal-node" draggable="true" data-type="llm"><span class="pal-icon">💬</span>LLM Call</div>
      <div class="pal-node" draggable="true" data-type="rag"><span class="pal-icon">🔍</span>RAG Search</div>
    </div>
    <div class="pal-group">
      <span class="pal-group-label">Tools</span>
      <div class="pal-node" draggable="true" data-type="tool"><span class="pal-icon">🔧</span>Platform Tool</div>
      <div class="pal-node" draggable="true" data-type="mcp"><span class="pal-icon">🔌</span>MCP Tool</div>
      <div class="pal-node" draggable="true" data-type="code"><span class="pal-icon">📝</span>Code</div>
    </div>
    <div class="pal-group">
      <span class="pal-group-label">Data</span>
      <div class="pal-node" draggable="true" data-type="memory"><span class="pal-icon">🧠</span>Memory</div>
      <div class="pal-node" draggable="true" data-type="approval"><span class="pal-icon">✋</span>Approval</div>
    </div>
  </div>

  <!-- Canvas -->
  <div id="canvas-wrap">
    <canvas id="grid-canvas"></canvas>
    <svg id="svg-layer" xmlns="http://www.w3.org/2000/svg"></svg>
    <div id="node-layer"></div>
  </div>

  <!-- Config Panel -->
  <div id="config-panel">
    <h3>⚙ Node Config</h3>
    <div id="config-inner"><p class="no-selection">Select a node to configure it</p></div>
  </div>
</div>

<script>
// ════════════════════════════════════════════════════════════════════════
// FLOW EDITOR CORE
// ════════════════════════════════════════════════════════════════════════

const NODE_DEFS = {
  start:    {label:'Start',    icon:'▶',  color:'#276749', ports:{out:['output']},                    in:[],        out:['output']},
  end:      {label:'End',      icon:'■',  color:'#742a2a', ports:{in:['input']},                      in:['input'], out:[]},
  agent:    {label:'Agent',    icon:'🤖', color:'#2b4c8c', ports:{in:['input'],out:['output']},        in:['input'], out:['output']},
  llm:      {label:'LLM Call', icon:'💬', color:'#44337a', ports:{in:['input'],out:['output']},        in:['input'], out:['output']},
  tool:     {label:'Tool',     icon:'🔧', color:'#7b341e', ports:{in:['input'],out:['output','error']},in:['input'], out:['output','error']},
  mcp:      {label:'MCP Tool', icon:'🔌', color:'#065666', ports:{in:['input'],out:['output','error']},in:['input'], out:['output','error']},
  rag:      {label:'RAG',      icon:'🔍', color:'#1d4044', ports:{in:['input'],out:['output']},        in:['input'], out:['output']},
  memory:   {label:'Memory',   icon:'🧠', color:'#521b41', ports:{in:['input'],out:['output']},        in:['input'], out:['output']},
  approval: {label:'Approval', icon:'✋', color:'#744210', ports:{in:['input'],out:['approved','rejected']}, in:['input'], out:['approved','rejected']},
  condition:{label:'Condition',icon:'⚡', color:'#2d3748', ports:{in:['input'],out:['true','false']},  in:['input'], out:['true','false']},
  code:     {label:'Code',     icon:'📝', color:'#1a365d', ports:{in:['input'],out:['output']},        in:['input'], out:['output']},
};

const DEFAULT_CONFIGS = {
  agent:    {system_prompt:'You are a helpful AI assistant.', model:'', tools:[], agent_id:''},
  llm:      {model:'', system_prompt:'', temperature:0.7},
  tool:     {tool_name:'', args_template:'{}'},
  mcp:      {server_id:'', tool_name:'', args_template:'{}'},
  rag:      {top_k:5, workspace:''},
  memory:   {operation:'read', key:'my_memory'},
  approval: {message:'Please review and approve this step.'},
  condition:{expression:'state.get("current_output") != ""'},
  code:     {code:'# state dict is available\n# set result variable to output\nresult = state.get("current_output","")'},
  start:    {},
  end:      {},
};

const WF = (() => {
  let nodes = [];
  let edges = [];
  let selectedNodeId = null;
  let connectingFrom = null; // {nodeId, portName, portEl}
  let previewEdge = null;
  let pan = {x:0, y:0};
  let scale = 1;
  let isDraggingNode = false;
  let isDraggingCanvas = false;
  let lastMouse = {x:0, y:0};
  let currentWorkflowId = null;
  let availableTools = [];
  let availableAgents = [];
  let availableMcpServers = [];
  let availableMcpTools = {};
  let availableModels = [];

  const wrap = document.getElementById('canvas-wrap');
  const svgLayer = document.getElementById('svg-layer');
  const nodeLayer = document.getElementById('node-layer');
  const statusEl = document.getElementById('status');
  const configInner = document.getElementById('config-inner');
  const nameInput = document.getElementById('wf-name-input');
  const runOutput = document.getElementById('run-output');

  // ── Coordinate helpers ─────────────────────────────────────────────
  function screenToCanvas(sx, sy) {
    const r = wrap.getBoundingClientRect();
    return {
      x: (sx - r.left - pan.x) / scale,
      y: (sy - r.top - pan.y) / scale,
    };
  }
  function canvasToScreen(cx, cy) {
    return { x: cx * scale + pan.x, y: cy * scale + pan.y };
  }

  // ── Grid background ────────────────────────────────────────────────
  function drawGrid() {
    const c = document.getElementById('grid-canvas');
    c.width = wrap.clientWidth;
    c.height = wrap.clientHeight;
    const ctx = c.getContext('2d');
    const step = 24 * scale;
    const ox = pan.x % step;
    const oy = pan.y % step;
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.strokeStyle = 'rgba(255,255,255,0.04)';
    ctx.lineWidth = 1;
    for (let x = ox; x < c.width; x += step) {
      ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,c.height); ctx.stroke();
    }
    for (let y = oy; y < c.height; y += step) {
      ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(c.width,y); ctx.stroke();
    }
  }

  // ── Node rendering ─────────────────────────────────────────────────
  function renderAllNodes() {
    nodeLayer.innerHTML = '';
    nodes.forEach(renderNode);
    applyTransform();
  }

  function renderNode(n) {
    const def = NODE_DEFS[n.type] || NODE_DEFS.agent;
    const el = document.createElement('div');
    el.className = 'flow-node' + (selectedNodeId === n.id ? ' selected' : '');
    el.id = 'node-' + n.id;
    el.style.left = n.x + 'px';
    el.style.top = n.y + 'px';

    // Header
    const hdr = document.createElement('div');
    hdr.className = 'fn-header';
    hdr.style.background = def.color + '99';
    hdr.innerHTML = `<span>${def.icon}</span><span>${n.label}</span>`;
    const delBtn = document.createElement('button');
    delBtn.className = 'fn-delete';
    delBtn.innerHTML = '✕';
    delBtn.onclick = (e) => { e.stopPropagation(); deleteNode(n.id); };
    hdr.appendChild(delBtn);
    el.appendChild(hdr);

    // Body (show config summary)
    const body = document.createElement('div');
    body.className = 'fn-body';
    body.textContent = getNodeSummary(n);
    el.appendChild(body);

    // Input ports (left side)
    def.in.forEach((portName, i) => {
      const port = document.createElement('div');
      port.className = 'port in';
      port.style.top = (36 + i * 24) + 'px';
      port.title = portName;
      port.dataset.nodeId = n.id;
      port.dataset.portName = portName;
      port.dataset.portType = 'in';
      port.addEventListener('mousedown', onPortMouseDown);
      el.appendChild(port);
    });

    // Output ports (right side)
    def.out.forEach((portName, i) => {
      const port = document.createElement('div');
      port.className = 'port out';
      port.style.top = (36 + i * 24) + 'px';
      port.title = portName;
      port.dataset.nodeId = n.id;
      port.dataset.portName = portName;
      port.dataset.portType = 'out';

      const lbl = document.createElement('span');
      lbl.className = 'port-label out-label';
      lbl.style.top = (36 + i * 24) + 'px';
      lbl.style.right = '14px';
      lbl.textContent = portName !== 'output' ? portName : '';
      el.appendChild(lbl);

      port.addEventListener('mousedown', onPortMouseDown);
      el.appendChild(port);
    });

    // Node click → select
    el.addEventListener('mousedown', (e) => {
      if (e.target.classList.contains('port') || e.target.classList.contains('fn-delete')) return;
      e.stopPropagation();
      startDragNode(n.id, e);
    });
    el.addEventListener('click', (e) => {
      if (e.target.classList.contains('port') || e.target.classList.contains('fn-delete')) return;
      selectNode(n.id);
    });

    nodeLayer.appendChild(el);
  }

  function getNodeSummary(n) {
    const cfg = n.config || {};
    if (n.type === 'agent') return cfg.system_prompt ? cfg.system_prompt.slice(0,40)+'…' : 'No prompt set';
    if (n.type === 'llm') return `Model: ${cfg.model || 'default'}`;
    if (n.type === 'tool') return cfg.tool_name || 'No tool selected';
    if (n.type === 'mcp') return cfg.tool_name ? `${cfg.tool_name}` : 'No tool selected';
    if (n.type === 'condition') return cfg.expression ? cfg.expression.slice(0,35)+'…' : '';
    if (n.type === 'code') return 'Custom code';
    if (n.type === 'memory') return `${cfg.operation || 'read'}: ${cfg.key || 'key'}`;
    if (n.type === 'rag') return `top_k: ${cfg.top_k || 5}`;
    if (n.type === 'approval') return cfg.message ? cfg.message.slice(0,40) : '';
    return '';
  }

  function applyTransform() {
    nodeLayer.style.transform = `translate(${pan.x}px,${pan.y}px) scale(${scale})`;
    nodeLayer.style.transformOrigin = '0 0';
    drawGrid();
    renderAllEdges();
  }

  // ── Edge rendering ─────────────────────────────────────────────────
  function renderAllEdges() {
    // Clear old edges (keep preview)
    Array.from(svgLayer.querySelectorAll('g[data-edge-id]')).forEach(e => e.remove());
    edges.forEach(renderEdge);
  }

  function renderEdge(e) {
    const src = getPortPosition(e.source, e.sourceHandle, 'out');
    const tgt = getPortPosition(e.target, e.targetHandle, 'in');
    if (!src || !tgt) return;
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    g.setAttribute('data-edge-id', e.id);

    const deleteEdge = () => {
      edges = edges.filter(x => x.id !== e.id);
      renderAllEdges();
    };

    // Visible path (no pointer events — hit area handles clicks)
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', makeCurve(src, tgt));
    path.setAttribute('stroke', '#4a5568');
    path.setAttribute('stroke-width', '2.5');
    path.setAttribute('fill', 'none');
    path.setAttribute('pointer-events', 'none');
    g.appendChild(path);

    // Wide invisible hit area — overrides parent pointer-events:none so clicks land here
    const hitArea = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    hitArea.setAttribute('d', makeCurve(src, tgt));
    hitArea.setAttribute('stroke', 'transparent');
    hitArea.setAttribute('stroke-width', '14');
    hitArea.setAttribute('fill', 'none');
    hitArea.setAttribute('pointer-events', 'stroke');
    hitArea.style.cursor = 'pointer';
    hitArea.title = 'Click to delete edge';
    hitArea.addEventListener('click', deleteEdge);
    g.appendChild(hitArea);

    if (e.label) {
      const mx = (src.x + tgt.x) / 2, my = (src.y + tgt.y) / 2;
      const txt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      txt.setAttribute('x', mx); txt.setAttribute('y', my - 6);
      txt.setAttribute('fill', '#a0aec0'); txt.setAttribute('font-size', '11');
      txt.setAttribute('text-anchor', 'middle');
      txt.textContent = e.label;
      g.appendChild(txt);
    }
    svgLayer.appendChild(g);
  }

  function makeCurve(a, b) {
    const dx = Math.abs(b.x - a.x) * 0.6;
    return `M ${a.x} ${a.y} C ${a.x+dx} ${a.y} ${b.x-dx} ${b.y} ${b.x} ${b.y}`;
  }

  function getPortPosition(nodeId, portName, portType) {
    const el = document.getElementById('node-' + nodeId);
    if (!el) return null;
    const ports = el.querySelectorAll(`.port.${portType}`);
    let port = Array.from(ports).find(p => p.dataset.portName === portName) || ports[0];
    if (!port) return null;
    const pr = port.getBoundingClientRect();
    const wr = wrap.getBoundingClientRect();
    return {
      x: pr.left + pr.width/2 - wr.left,
      y: pr.top + pr.height/2 - wr.top,
    };
  }

  // ── Drag nodes ─────────────────────────────────────────────────────
  let dragNodeId = null, dragStart = null, nodeStart = null;

  function startDragNode(nodeId, e) {
    dragNodeId = nodeId;
    isDraggingNode = true;
    dragStart = {x: e.clientX, y: e.clientY};
    const n = nodes.find(x => x.id === nodeId);
    nodeStart = {x: n.x, y: n.y};
    document.addEventListener('mousemove', onDragNode);
    document.addEventListener('mouseup', stopDragNode, {once:true});
  }

  function onDragNode(e) {
    if (!dragNodeId) return;
    const n = nodes.find(x => x.id === dragNodeId);
    if (!n) return;
    const dx = (e.clientX - dragStart.x) / scale;
    const dy = (e.clientY - dragStart.y) / scale;
    n.x = nodeStart.x + dx;
    n.y = nodeStart.y + dy;
    const el = document.getElementById('node-' + dragNodeId);
    if (el) { el.style.left = n.x+'px'; el.style.top = n.y+'px'; }
    renderAllEdges();
  }

  function stopDragNode() {
    document.removeEventListener('mousemove', onDragNode);
    dragNodeId = null; isDraggingNode = false;
  }

  // ── Canvas pan ─────────────────────────────────────────────────────
  wrap.addEventListener('mousedown', (e) => {
    if (e.button === 1 || (e.button === 0 && e.altKey)) {
      isDraggingCanvas = true;
      lastMouse = {x: e.clientX, y: e.clientY};
      document.addEventListener('mousemove', onPan);
      document.addEventListener('mouseup', () => {
        isDraggingCanvas = false;
        document.removeEventListener('mousemove', onPan);
      }, {once:true});
    } else if (e.target === wrap || e.target.id === 'grid-canvas' || e.target.id === 'node-layer') {
      selectedNodeId = null;
      renderAllNodes();
      showConfig(null);
    }
  });

  function onPan(e) {
    if (!isDraggingCanvas) return;
    pan.x += e.clientX - lastMouse.x;
    pan.y += e.clientY - lastMouse.y;
    lastMouse = {x: e.clientX, y: e.clientY};
    applyTransform();
  }

  wrap.addEventListener('wheel', (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    const r = wrap.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    pan.x = mx - (mx - pan.x) * factor;
    pan.y = my - (my - pan.y) * factor;
    scale = Math.max(0.2, Math.min(2.5, scale * factor));
    applyTransform();
  }, {passive:false});

  // ── Port connections ────────────────────────────────────────────────
  let previewPath = null;

  function onPortMouseDown(e) {
    e.stopPropagation();
    const {nodeId, portName, portType} = e.target.dataset;
    if (portType === 'out') {
      connectingFrom = {nodeId, portName, portEl: e.target};
      wrap.classList.add('connecting');
      previewPath = document.createElementNS('http://www.w3.org/2000/svg','path');
      previewPath.setAttribute('fill','none');
      previewPath.setAttribute('stroke','#63b3ed');
      previewPath.setAttribute('stroke-width','2.5');
      previewPath.setAttribute('stroke-dasharray','6,4');
      svgLayer.appendChild(previewPath);
      document.addEventListener('mousemove', onDrawEdge);
      document.addEventListener('mouseup', onDropEdge, {once:true});
    } else if (portType === 'in' && connectingFrom) {
      // Finalize connection
      finalizeEdge(connectingFrom, {nodeId, portName});
    }
  }

  function onDrawEdge(e) {
    if (!connectingFrom || !previewPath) return;
    const src = getPortPosition(connectingFrom.nodeId, connectingFrom.portName, 'out');
    if (!src) return;
    const r = wrap.getBoundingClientRect();
    const tgt = {x: e.clientX - r.left, y: e.clientY - r.top};
    previewPath.setAttribute('d', makeCurve(src, tgt));
  }

  function onDropEdge(e) {
    document.removeEventListener('mousemove', onDrawEdge);
    wrap.classList.remove('connecting');
    if (previewPath) { previewPath.remove(); previewPath = null; }
    // Check if dropped on an input port
    const target = document.elementFromPoint(e.clientX, e.clientY);
    if (target && target.classList.contains('port') && target.dataset.portType === 'in' && connectingFrom) {
      finalizeEdge(connectingFrom, {nodeId: target.dataset.nodeId, portName: target.dataset.portName});
    }
    connectingFrom = null;
  }

  function finalizeEdge(from, to) {
    if (from.nodeId === to.nodeId) return;
    // Prevent duplicate
    const dup = edges.find(e => e.source===from.nodeId && e.target===to.nodeId &&
                                 e.sourceHandle===from.portName && e.targetHandle===to.portName);
    if (dup) return;
    const label = from.portName !== 'output' ? from.portName : '';
    edges.push({
      id: 'e-' + Date.now(),
      source: from.nodeId,
      sourceHandle: from.portName,
      target: to.nodeId,
      targetHandle: to.portName,
      label,
      condition: label,
    });
    connectingFrom = null;
    renderAllEdges();
  }

  // ── Drop from palette ───────────────────────────────────────────────
  document.querySelectorAll('.pal-node').forEach(el => {
    el.addEventListener('dragstart', e => {
      e.dataTransfer.setData('nodeType', el.dataset.type);
    });
  });

  wrap.addEventListener('dragover', e => e.preventDefault());
  wrap.addEventListener('drop', e => {
    const type = e.dataTransfer.getData('nodeType');
    if (!type) return;
    const pos = screenToCanvas(e.clientX, e.clientY);
    addNode(type, pos.x, pos.y);
  });

  function addNode(type, x, y) {
    const def = NODE_DEFS[type] || NODE_DEFS.agent;
    const n = {
      id: 'n-' + Date.now(),
      type,
      label: def.label,
      x: x - 80,
      y: y - 30,
      config: JSON.parse(JSON.stringify(DEFAULT_CONFIGS[type] || {})),
    };
    nodes.push(n);
    renderNode(n);
    applyTransform();
    selectNode(n.id);
    setStatus(`Added: ${def.label}`);
  }

  function deleteNode(nodeId) {
    nodes = nodes.filter(n => n.id !== nodeId);
    edges = edges.filter(e => e.source !== nodeId && e.target !== nodeId);
    if (selectedNodeId === nodeId) { selectedNodeId = null; showConfig(null); }
    renderAllNodes();
  }

  // ── Selection & config panel ────────────────────────────────────────
  function selectNode(nodeId) {
    selectedNodeId = nodeId;
    document.querySelectorAll('.flow-node').forEach(el => el.classList.remove('selected'));
    const el = document.getElementById('node-' + nodeId);
    if (el) el.classList.add('selected');
    const n = nodes.find(x => x.id === nodeId);
    showConfig(n);
  }

  function showConfig(n) {
    if (!n) { configInner.innerHTML = '<p class="no-selection">Select a node to configure it</p>'; return; }
    const fields = buildConfigFields(n);
    configInner.innerHTML = `
      <div class="cfg-group">
        <label class="cfg-label">Label</label>
        <input class="cfg-input" id="cfg-label" value="${escHtml(n.label)}">
      </div>
      ${fields}
      <button class="cfg-save-btn" onclick="WF.saveNodeConfig('${n.id}')">Save Config</button>
    `;
    // Populate selects after render
    populateSelects(n);
  }

  function buildConfigFields(n) {
    const c = n.config || {};
    switch (n.type) {
      case 'agent': return `
        <div class="cfg-group"><label class="cfg-label">Agent</label>
          <select class="cfg-select" id="cfg-agent_id"><option value="">Custom (below)</option></select></div>
        <div class="cfg-group"><label class="cfg-label">System Prompt</label>
          <textarea class="cfg-textarea" id="cfg-system_prompt">${escHtml(c.system_prompt||'')}</textarea></div>
        <div class="cfg-group"><label class="cfg-label">Model Override</label>
          <select class="cfg-select" id="cfg-model"><option value="">Default</option></select></div>`;
      case 'llm': return `
        <div class="cfg-group"><label class="cfg-label">Model</label>
          <select class="cfg-select" id="cfg-model"></select></div>
        <div class="cfg-group"><label class="cfg-label">System Prompt</label>
          <textarea class="cfg-textarea" id="cfg-system_prompt">${escHtml(c.system_prompt||'')}</textarea></div>
        <div class="cfg-group"><label class="cfg-label">Temperature</label>
          <input class="cfg-input" id="cfg-temperature" type="number" step="0.1" min="0" max="2" value="${c.temperature||0.7}"></div>`;
      case 'tool': return `
        <div class="cfg-group"><label class="cfg-label">Tool</label>
          <select class="cfg-select" id="cfg-tool_name"></select></div>
        <div class="cfg-group"><label class="cfg-label">Args (JSON)</label>
          <textarea class="cfg-textarea" id="cfg-args_template">${escHtml(typeof c.args_template==='string'?c.args_template:JSON.stringify(c.args_template||{}))}</textarea></div>`;
      case 'mcp': return `
        <div class="cfg-group"><label class="cfg-label">MCP Server</label>
          <select class="cfg-select" id="cfg-server_id" onchange="WF.onMcpServerChange('${n.id}')"></select></div>
        <div class="cfg-group"><label class="cfg-label">Tool</label>
          <select class="cfg-select" id="cfg-mcp_tool_name"></select></div>
        <div class="cfg-group"><label class="cfg-label">Args Template (JSON)</label>
          <textarea class="cfg-textarea" id="cfg-args_template">${escHtml(typeof c.args_template==='string'?c.args_template:JSON.stringify(c.args_template||{}))}</textarea></div>`;
      case 'rag': return `
        <div class="cfg-group"><label class="cfg-label">Top-K</label>
          <input class="cfg-input" id="cfg-top_k" type="number" value="${c.top_k||5}"></div>
        <div class="cfg-group"><label class="cfg-label">Workspace</label>
          <input class="cfg-input" id="cfg-workspace" value="${escHtml(c.workspace||'')}"></div>`;
      case 'memory': return `
        <div class="cfg-group"><label class="cfg-label">Operation</label>
          <select class="cfg-select" id="cfg-operation">
            <option value="read"${c.operation==='read'?' selected':''}>Read</option>
            <option value="write"${c.operation==='write'?' selected':''}>Write</option>
          </select></div>
        <div class="cfg-group"><label class="cfg-label">Memory Key</label>
          <input class="cfg-input" id="cfg-key" value="${escHtml(c.key||'')}"></div>`;
      case 'approval': return `
        <div class="cfg-group"><label class="cfg-label">Approval Message</label>
          <textarea class="cfg-textarea" id="cfg-message">${escHtml(c.message||'')}</textarea></div>`;
      case 'condition': return `
        <div class="cfg-group"><label class="cfg-label">Expression <small>(Python, access 'state' dict)</small></label>
          <textarea class="cfg-textarea" id="cfg-expression">${escHtml(c.expression||'True')}</textarea></div>`;
      case 'code': return `
        <div class="cfg-group"><label class="cfg-label">Python Code <small>(access 'state' dict, set 'result')</small></label>
          <textarea class="cfg-textarea" style="min-height:140px;font-family:monospace" id="cfg-code">${escHtml(c.code||'')}</textarea></div>`;
      default: return '';
    }
  }

  function populateSelects(n) {
    const c = n.config || {};
    // Model selects (llm node and agent node override)
    const modelSel = document.getElementById('cfg-model');
    if (modelSel) {
      if (!modelSel.querySelector('option[value=""]'))  {
        const def = document.createElement('option');
        def.value = ''; def.textContent = 'Default'; modelSel.prepend(def);
      }
      availableModels.forEach(m => {
        const opt = document.createElement('option');
        opt.value = m; opt.textContent = m;
        if (m === c.model) opt.selected = true;
        modelSel.appendChild(opt);
      });
      if (!c.model) modelSel.value = '';
    }
    // Agent select
    const agSel = document.getElementById('cfg-agent_id');
    if (agSel) {
      availableAgents.forEach(a => {
        const opt = document.createElement('option');
        opt.value = a.agent_id; opt.textContent = a.name;
        if (a.agent_id === c.agent_id) opt.selected = true;
        agSel.appendChild(opt);
      });
    }
    // Tool select
    const toolSel = document.getElementById('cfg-tool_name');
    if (toolSel) {
      availableTools.forEach(t => {
        const opt = document.createElement('option');
        opt.value = t.name; opt.textContent = `${t.name}`;
        if (t.name === c.tool_name) opt.selected = true;
        toolSel.appendChild(opt);
      });
    }
    // MCP server select — populate servers, then trigger async tool fetch
    const mcpSel = document.getElementById('cfg-server_id');
    if (mcpSel) {
      // Always add a blank first option
      const blank = document.createElement('option');
      blank.value = ''; blank.textContent = '— select server —';
      mcpSel.appendChild(blank);
      availableMcpServers.forEach(s => {
        const opt = document.createElement('option');
        opt.value = s.server_id; opt.textContent = s.name;
        if (s.server_id === c.server_id) opt.selected = true;
        mcpSel.appendChild(opt);
      });
      // Trigger tool population (with live-refresh fallback)
      onMcpServerChange(n.id);
    }
  }

  function saveNodeConfig(nodeId) {
    const n = nodes.find(x => x.id === nodeId);
    if (!n) return;
    const labelEl = document.getElementById('cfg-label');
    if (labelEl) n.label = labelEl.value;

    const collect = (id) => {
      const el = document.getElementById('cfg-' + id);
      return el ? el.value : undefined;
    };

    switch (n.type) {
      case 'agent':
        n.config.system_prompt = collect('system_prompt') || '';
        n.config.model = collect('model') || '';
        n.config.agent_id = collect('agent_id') || '';
        break;
      case 'llm':
        n.config.model = collect('model') || '';
        n.config.system_prompt = collect('system_prompt') || '';
        n.config.temperature = parseFloat(collect('temperature') || '0.7');
        break;
      case 'tool':
        n.config.tool_name = collect('tool_name') || '';
        try { n.config.args_template = JSON.parse(collect('args_template') || '{}'); } catch(e){}
        break;
      case 'mcp':
        n.config.server_id = collect('server_id') || '';
        n.config.tool_name = collect('mcp_tool_name') || '';
        try { n.config.args_template = JSON.parse(collect('args_template') || '{}'); } catch(e){}
        break;
      case 'rag':
        n.config.top_k = parseInt(collect('top_k') || '5');
        n.config.workspace = collect('workspace') || '';
        break;
      case 'memory':
        n.config.operation = collect('operation') || 'read';
        n.config.key = collect('key') || '';
        break;
      case 'approval':
        n.config.message = collect('message') || '';
        break;
      case 'condition':
        n.config.expression = collect('expression') || 'True';
        break;
      case 'code':
        n.config.code = collect('code') || '';
        break;
    }

    renderAllNodes();
    setStatus('Config saved');
  }

  function onMcpServerChange(nodeId) {
    const serverSel = document.getElementById('cfg-server_id');
    const toolSel  = document.getElementById('cfg-mcp_tool_name');
    if (!serverSel || !toolSel) return;
    const serverId = serverSel.value;

    const n = nodes.find(x => x.id === nodeId);
    if (n) n.config.server_id = serverId;
    const savedTool = n?.config?.tool_name || '';

    if (!serverId) {
      toolSel.innerHTML = '<option value="">— select a server first —</option>';
      return;
    }

    toolSel.innerHTML = '<option value="">⏳ Loading tools…</option>';

    const populate = (tools) => {
      toolSel.innerHTML = '';
      if (tools.length) {
        tools.forEach(t => {
          const opt = document.createElement('option');
          opt.value = t.name;
          opt.textContent = t.description ? `${t.name} — ${t.description.slice(0,50)}` : t.name;
          if (t.name === savedTool) opt.selected = true;
          toolSel.appendChild(opt);
        });
        availableMcpTools[serverId] = tools;
      } else {
        toolSel.innerHTML = '<option value="">No tools found — connect server in MCP Manager</option>';
      }
    };

    (async () => {
      // Tier 1: local JS cache (populated by loadMeta)
      let tools = availableMcpTools[serverId] || [];
      if (tools.length) { populate(tools); return; }

      // Tier 2: DB cache via API
      try {
        const data = await fetch(`/api/mcp/servers/${serverId}/tools`).then(r => r.json());
        tools = Array.isArray(data) ? data : [];
      } catch(_) {}
      if (tools.length) { populate(tools); return; }

      // Tier 3: live refresh from the connected MCP server
      try {
        const data = await fetch(`/api/mcp/servers/${serverId}/refresh-tools`).then(r => r.json());
        tools = Array.isArray(data) ? data : [];
      } catch(_) {}
      populate(tools);
    })();
  }

  // ── Serialization ───────────────────────────────────────────────────
  function toJSON() {
    return {
      nodes: nodes.map(n => ({
        id: n.id, type: n.type, label: n.label,
        position: {x: n.x, y: n.y}, config: n.config,
      })),
      edges: edges.map(e => ({
        id: e.id, source: e.source, sourceHandle: e.sourceHandle || 'output',
        target: e.target, targetHandle: e.targetHandle || 'input',
        label: e.label || '', condition: e.condition || '',
      })),
    };
  }

  function fromJSON(data) {
    nodes = (data.nodes || []).map(n => ({
      id: n.id, type: n.type, label: n.label,
      x: n.position?.x || 0, y: n.position?.y || 0,
      config: n.config || {},
    }));
    edges = (data.edges || []).map(e => ({
      id: e.id, source: e.source, sourceHandle: e.sourceHandle || 'output',
      target: e.target, targetHandle: e.targetHandle || 'input',
      label: e.label || '', condition: e.condition || '',
    }));
    renderAllNodes();
  }

  // ── Zoom controls ───────────────────────────────────────────────────
  function zoomIn() { scale = Math.min(2.5, scale * 1.2); applyTransform(); }
  function zoomOut() { scale = Math.max(0.2, scale / 1.2); applyTransform(); }
  function fitView() {
    if (!nodes.length) { pan={x:0,y:0}; scale=1; applyTransform(); return; }
    const xs = nodes.map(n=>n.x), ys = nodes.map(n=>n.y);
    const minX=Math.min(...xs)-40, minY=Math.min(...ys)-40;
    const maxX=Math.max(...xs)+220, maxY=Math.max(...ys)+100;
    const w=wrap.clientWidth, h=wrap.clientHeight;
    scale = Math.min(2, Math.min(w/(maxX-minX), h/(maxY-minY))) * 0.9;
    pan = {x: (w-(maxX+minX)*scale)/2, y: (h-(maxY+minY)*scale)/2};
    applyTransform();
  }

  // ── API calls ───────────────────────────────────────────────────────
  async function loadMeta() {
    try {
      const [tools, agents, servers, models] = await Promise.all([
        fetch('/api/tools-list').then(r=>r.json()).catch(()=>[]),
        fetch('/api/agents-list').then(r=>r.json()).catch(()=>[]),
        fetch('/api/mcp/servers-list').then(r=>r.json()).catch(()=>[]),
        fetch('/api/models-list').then(r=>r.json()).catch(()=>[]),
      ]);
      availableTools = Array.isArray(tools) ? tools : [];
      availableAgents = Array.isArray(agents) ? agents : [];
      availableMcpServers = Array.isArray(servers) ? servers : [];
      availableModels = Array.isArray(models) ? models : [];
      // Load MCP tools per server (uses the new per-server endpoint)
      for (const s of availableMcpServers) {
        try {
          const t = await fetch(`/api/mcp/servers/${s.server_id}/tools`).then(r=>r.json());
          availableMcpTools[s.server_id] = Array.isArray(t) ? t : [];
        } catch(_) {}
      }
    } catch(e) { console.warn('loadMeta error:', e); }
  }

  async function saveWorkflow() {
    const name = nameInput.value.trim() || 'Untitled';
    const graph = toJSON();
    const payload = {
      workflow_id: currentWorkflowId || ('wf-' + Date.now()),
      name, description: '', graph,
    };
    currentWorkflowId = payload.workflow_id;
    try {
      const res = await fetch('/api/workflows', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(await res.text());
      setStatus(`Saved: ${name}`);
    } catch(e) { setStatus('Save failed: ' + e.message); }
  }

  async function showLoad() {
    try {
      const list = await fetch('/api/workflows').then(r=>r.json());
      const html = list.map(w =>
        `<div style="padding:8px;cursor:pointer;border-bottom:1px solid #2d3748;hover:background:#2d3748"
              onclick="WF.loadWorkflow('${w.workflow_id}');document.getElementById('load-modal').remove()">
          <b>${escHtml(w.name)}</b><br>
          <small style="color:#718096">${w.updated_at?.slice(0,16)||''}</small>
        </div>`
      ).join('') || '<p style="color:#718096;padding:8px">No saved workflows</p>';

      const modal = document.createElement('div');
      modal.id = 'load-modal';
      modal.style.cssText='position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);background:#1e293b;border:1px solid #334155;border-radius:12px;width:360px;max-height:480px;overflow-y:auto;z-index:1000;box-shadow:0 20px 60px #000a';
      modal.innerHTML = `<div style="padding:14px 16px;border-bottom:1px solid #2d3748;display:flex;justify-content:space-between;align-items:center">
        <b>Load Workflow</b>
        <button onclick="this.closest('#load-modal').remove()" style="background:none;border:none;color:#a0aec0;cursor:pointer;font-size:18px">✕</button>
      </div>${html}`;
      document.body.appendChild(modal);
    } catch(e) { setStatus('Load failed: ' + e.message); }
  }

  async function loadWorkflow(wfId) {
    try {
      const wf = await fetch(`/api/workflows/${wfId}`).then(r=>r.json());
      nameInput.value = wf.name;
      currentWorkflowId = wf.workflow_id;
      fromJSON(wf.graph);
      setStatus(`Loaded: ${wf.name}`);
    } catch(e) { setStatus('Load error: ' + e.message); }
  }

  async function runWorkflow() {
    const task = prompt('Enter task / input for this workflow:', 'Summarize the latest documents');
    if (!task) return;
    await saveWorkflow();
    setStatus('Running…');
    runOutput.style.display = 'block';
    runOutput.textContent = '⏳ Running…';

    // Highlight start node
    const startNode = nodes.find(n => n.type === 'start');
    if (startNode) {
      const el = document.getElementById('node-' + startNode.id);
      if (el) el.classList.add('running');
    }

    try {
      const res = await fetch('/api/workflows/' + currentWorkflowId + '/run', {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({task}),
      });
      if (!res.ok) throw new Error(await res.text());

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let output = '';
      while (reader) {
        const {done, value} = await reader.read();
        if (done) break;
        const text = decoder.decode(value);
        const lines = text.split('\n').filter(l => l.startsWith('data:'));
        for (const line of lines) {
          try {
            const evt = JSON.parse(line.slice(5));
            if (evt.type === 'node_start') {
              const el = document.getElementById('node-' + evt.node_id);
              if (el) { el.classList.remove('done','error-node'); el.classList.add('running'); }
              runOutput.textContent = `▶ ${evt.label}…`;
            } else if (evt.type === 'node_done') {
              const el = document.getElementById('node-' + evt.node_id);
              if (el) { el.classList.remove('running'); el.classList.add('done'); }
              output = evt.output;
            } else if (evt.type === 'node_error') {
              const el = document.getElementById('node-' + evt.node_id);
              if (el) { el.classList.remove('running'); el.classList.add('error-node'); }
            } else if (evt.type === 'complete') {
              output = evt.final_output;
              runOutput.textContent = '✓ ' + (output||'Done').slice(0,200);
              setStatus('Run complete');
            }
          } catch(_) {}
        }
      }
    } catch(e) {
      runOutput.textContent = '✗ Error: ' + e.message;
      setStatus('Run failed');
    }
    // Clear running state
    nodes.forEach(n => {
      const el = document.getElementById('node-' + n.id);
      if (el) el.classList.remove('running');
    });
  }

  function newWorkflow() {
    nodes = []; edges = [];
    currentWorkflowId = null;
    nameInput.value = 'My Workflow';
    renderAllNodes();
    setStatus('New workflow');
  }

  // ── Utils ────────────────────────────────────────────────────────────
  function setStatus(msg) { statusEl.textContent = msg; }
  function escHtml(s) {
    return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }

  // ── Init ─────────────────────────────────────────────────────────────
  function init() {
    try {
      // Verify DOM elements are present
      if (!wrap || !svgLayer || !nodeLayer) {
        console.error('WF: Required DOM elements not found — aborting init');
        document.body.innerHTML += '<div style="color:red;padding:20px">Error: Canvas DOM elements not found. Please reload.</div>';
        return;
      }

      // Default starter template
      nodes = [
        {id:'n-1',type:'start', label:'Start',    x:80,  y:220, config:{}},
        {id:'n-2',type:'agent', label:'AI Agent',  x:310, y:220, config:{system_prompt:'You are a helpful assistant.',model:'',agent_id:''}},
        {id:'n-3',type:'end',   label:'End',       x:560, y:220, config:{}},
      ];
      edges = [
        {id:'e-1',source:'n-1',sourceHandle:'output',target:'n-2',targetHandle:'input',label:'',condition:''},
        {id:'e-2',source:'n-2',sourceHandle:'output',target:'n-3',targetHandle:'input',label:'',condition:''},
      ];

      renderAllNodes();
      // Brief delay for layout to settle before fitView
      setTimeout(() => { fitView(); drawGrid(); }, 80);
      loadMeta();
      window.addEventListener('resize', () => { drawGrid(); renderAllEdges(); });
      setStatus('Ready — drag nodes from the left palette');
    } catch(err) {
      console.error('WF init error:', err);
      setStatus('Init error: ' + err.message);
    }
  }

  return {
    init, newWorkflow, saveWorkflow, showLoad, loadWorkflow, runWorkflow,
    zoomIn, zoomOut, fitView,
    saveNodeConfig, onMcpServerChange,
    toJSON, fromJSON,
  };
})();

// Use DOMContentLoaded instead of load — fires as soon as HTML is parsed
document.addEventListener('DOMContentLoaded', function() {
  try {
    WF.init();
  } catch(e) {
    console.error('WF startup error:', e);
    document.getElementById('status').textContent = 'Startup error: ' + e.message;
  }
});
</script>
</body>
</html>
"""


# ─── NiceGUI wrapper page ─────────────────────────────────────────────────────

def _require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


@ui.page("/workflows")
async def workflows_page():
<<<<<<< HEAD
    """Workflow landing page with guide — launches the full-screen canvas editor."""
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("workflows"):
        return

    try:
        nav_bar("workflows")
    except Exception:
        pass

    with ui.column().classes("w-full p-6 gap-4"):
        ui.label("Workflow Builder").classes("text-2xl font-bold text-gray-800")
        ui.label(
            "Design multi-agent pipelines visually — drag nodes, connect them, and run."
        ).classes("text-sm text-gray-500 -mt-2")

        _help("Workflow Builder", [
            "Workflows chain multiple agents and tools into automated multi-step pipelines.",
            "Step 1: Drag nodes from the left palette onto the canvas — start with a Start node and End node.",
            "Step 2: Drag an edge from one node's output port to the next node's input port to connect them.",
            "Step 3: Click a node to configure it in the right panel (select model, enter system prompt, etc.).",
            "Step 4: Click 'Run' to execute the workflow and watch nodes light up as they complete.",
            "Step 5: Save the workflow with a name — it will appear in the Workflow list on the dashboard.",
        ], tips=[
            "Use Condition nodes to branch the workflow based on agent output (e.g. 'if error → retry node').",
            "Approval nodes pause the workflow and wait for a human to approve before continuing.",
            "Start simple: Start → Agent → End. Add complexity only once the basic flow works.",
        ])

        ui.button(
            "Open Workflow Editor", icon="open_in_new",
            on_click=lambda: ui.navigate.to("/workflow-studio-editor"),
        ).classes("bg-blue-600 text-white").props("dense")
=======
    """Redirect /workflows → Enterprise Workflow Studio."""
    if not _require_auth():
        return
    ui.navigate.to("/workflow-studio-editor")
>>>>>>> origin/main


# ─── FastAPI routes for workflow editor (registered in app.py) ────────────────

def register_workflow_routes(fastapi_app):
    from fastapi.responses import StreamingResponse
    import asyncio
    import json as _json

    @fastapi_app.get("/workflow-editor", response_class=HTMLResponse)
    async def workflow_editor_page():
        return HTMLResponse(FLOW_EDITOR_HTML)

    @fastapi_app.get("/api/workflows")
    async def list_workflows(request: Request):
        from workflows.storage import workflow_storage
        token = request.headers.get("authorization", "").replace("Bearer ", "")
        # For browser requests from iframe, use session cookie or skip auth
        return await workflow_storage.list_all()

    @fastapi_app.get("/api/workflows/{workflow_id}")
    async def get_workflow(workflow_id: str):
        from workflows.storage import workflow_storage
        wf = await workflow_storage.get(workflow_id)
        if not wf:
            from fastapi import HTTPException
            raise HTTPException(404, "Not found")
        return _json.loads(wf.model_dump_json())

    @fastapi_app.post("/api/workflows")
    async def save_workflow(request: Request):
        from workflows.storage import workflow_storage
        from workflows.models import Workflow, WorkflowGraph
        data = await request.json()
        graph_data = data.get("graph", {"nodes": [], "edges": []})
        graph = WorkflowGraph.model_validate(graph_data)
        wf = Workflow(
            workflow_id=data.get("workflow_id", str(uuid.uuid4())),
            name=data.get("name", "Untitled"),
            description=data.get("description", ""),
            graph=graph,
        )
        wid = await workflow_storage.save(wf, user_id=1)
        return {"workflow_id": wid, "status": "saved"}

    @fastapi_app.delete("/api/workflows/{workflow_id}")
    async def delete_workflow(workflow_id: str):
        from workflows.storage import workflow_storage
        await workflow_storage.delete(workflow_id)
        return {"status": "deleted"}

    @fastapi_app.post("/api/workflows/{workflow_id}/run")
    async def run_workflow(workflow_id: str, request: Request):
        from workflows.storage import workflow_storage
        from workflows.executor import workflow_executor

        data = await request.json()
        task = data.get("task", "")
        wf = await workflow_storage.get(workflow_id)
        if not wf:
            from fastapi import HTTPException
            raise HTTPException(404, "Workflow not found")

        session_ctx = {"session_id": "api", "user_id": 1, "workspace": "default", "role": "admin"}

        async def event_stream():
            async for event in workflow_executor.stream_execute(wf, task, session_ctx):
                yield f"data: {_json.dumps(event)}\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    @fastapi_app.get("/api/tools-list")
    async def tools_list():
        from tools.registry import tool_registry
        return tool_registry.list_tools()

    @fastapi_app.get("/api/agents-list")
    async def agents_list():
        from database.init_db import get_connection
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT agent_id, name FROM agent_definitions WHERE is_active=1"
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    @fastapi_app.get("/api/mcp/servers")
    async def mcp_servers_list():
        from mcp.registry import mcp_registry
        return await mcp_registry.list_servers()

    @fastapi_app.get("/api/mcp/servers/{server_id}/tools")
    async def mcp_server_tools(server_id: str):
        from mcp.registry import mcp_registry
        return await mcp_registry.get_cached_tools(server_id)
