"""
Agent Handoff Formatter — structured context passing between agents.

Replaces raw context blobs with:
  {
    "task":            str,
    "constraints":     [],
    "inputs":          [],
    "memory":          [],
    "knowledge":       [],
    "tool_outputs":    [],
    "expected_output": str,
  }
"""

from __future__ import annotations

import json
import re
from typing import Any

_CONSTRAINT_KW = re.compile(
    r"\b(?:must|never|always|only|require|required|mandatory|forbidden|limit|not allowed)\b",
    re.IGNORECASE,
)


def format_agent_handoff(
    task: str,
    memory_context: dict,
    tool_results: list[dict],
    rag_docs: list[dict],
    constraints: list[str] | None = None,
    expected_output: str = "",
) -> dict:
    """Build structured handoff payload for agent-to-agent context passing."""
    return {
        "task":            task,
        "constraints":     constraints if constraints is not None else _extract_constraints(memory_context),
        "inputs":          [],
        "memory":          _extract_memory(memory_context),
        "knowledge":       _extract_knowledge(rag_docs),
        "tool_outputs":    _compact_tool_outputs(tool_results),
        "expected_output": expected_output,
    }


def handoff_to_prompt(handoff: dict) -> str:
    """Render a structured handoff as a compact prompt section."""
    lines: list[str] = [f"TASK: {handoff.get('task', '')}"]

    if handoff.get("constraints"):
        lines.append("CONSTRAINTS:")
        lines += [f"  - {c}" for c in handoff["constraints"]]

    if handoff.get("memory"):
        lines.append("RELEVANT MEMORY:")
        lines += [f"  • {m}" for m in handoff["memory"]]

    if handoff.get("knowledge"):
        lines.append("KNOWLEDGE:")
        lines += [f"  • {k}" for k in handoff["knowledge"][:5]]

    if handoff.get("tool_outputs"):
        lines.append("TOOL OUTPUTS:")
        for t in handoff["tool_outputs"]:
            lines.append(f"  [{t.get('tool', '')}] {t.get('summary', '')[:200]}")

    if handoff.get("expected_output"):
        lines.append(f"EXPECTED OUTPUT: {handoff['expected_output']}")

    return "\n".join(lines)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_constraints(ctx: dict) -> list[str]:
    # Structured format (HIGH/EXTREME mode already has "constraints" key)
    if isinstance(ctx, dict) and "constraints" in ctx:
        return list(ctx["constraints"])[:10]
    constraints: list[str] = []
    raw = json.dumps(ctx, default=str) if isinstance(ctx, dict) else str(ctx)
    for line in raw.splitlines():
        if _CONSTRAINT_KW.search(line) and 10 < len(line.strip()) < 300:
            constraints.append(line.strip()[:200])
    return constraints[:10]


def _extract_memory(ctx: dict) -> list[str]:
    items: list[str] = []
    if not isinstance(ctx, dict):
        return items
    for layer in ("semantic", "episodic", "facts", "decisions"):
        data = ctx.get(layer, [])
        if isinstance(data, list):
            for entry in data[:3]:
                text = (
                    entry.get("content", entry.get("task", ""))
                    if isinstance(entry, dict)
                    else str(entry)
                )
                if text:
                    items.append(str(text)[:200])
    return [i for i in items if i][:10]


def _extract_knowledge(docs: list[dict]) -> list[str]:
    return [str(d.get("content", ""))[:300] for d in (docs or [])[:5] if d.get("content")]


def _compact_tool_outputs(results: list[dict]) -> list[dict]:
    return [
        {"tool": str(r.get("call", ""))[:100], "summary": str(r.get("result", ""))[:300]}
        for r in (results or [])[:10]
    ]
