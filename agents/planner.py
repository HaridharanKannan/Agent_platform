"""
Planner agent — analyzes the task, produces an execution plan, and
optionally routes to a custom agent if one matches the task domain.
Respects building blocks if a planner agent_id is specified in config.
"""

from __future__ import annotations

import json

from loguru import logger

from agents.state import AgentState
from models.ollama_client import ollama_client
from models.model_router import model_router

PLANNER_SYSTEM = """You are a planning agent in an AI platform. Your job is to:
1. Analyze the user's task
2. Determine the task type: "research", "coding", "document", or "general"
3. Break it into clear steps
4. Identify which tools may be needed
5. Identify if a custom agent_id should handle this (leave blank if none)

Respond ONLY with valid JSON in this exact format:
{
  "task_type": "research|coding|document|general",
  "steps": ["step 1", "step 2"],
  "tools_needed": ["tool_name"],
  "reasoning": "brief explanation",
  "agent_id": "",
  "requires_code": false,
  "requires_search": false
}"""


async def planner_node(state: AgentState) -> dict:
    task = state.get("task", "")
    logger.info(f"[Planner] task='{task[:80]}'")

    # Fast path: keyword classifier — no LLM call needed for clear cases
    fast_type = _fast_classify(task)
    if fast_type:
        logger.debug(f"[Planner] fast-classified as '{fast_type}' (no LLM)")
        plan = {
            "task_type": fast_type,
            "steps": ["Execute task"],
            "tools_needed": [],
            "reasoning": "keyword match",
            "agent_id": "",
            "requires_code": fast_type == "coding",
            "requires_search": fast_type == "research",
        }
        return {
            "plan": plan,
            "task_type": fast_type,
            "next_agent": fast_type,
            "iteration_count": state.get("iteration_count", 0) + 1,
        }

    # Slow path: LLM planner for genuinely ambiguous tasks
    planner_config = state.get("plan", {}).get("_planner_config")
    if planner_config:
        system = planner_config.get("system_prompt") or PLANNER_SYSTEM
        model = planner_config.get("model") or model_router.route(task, hint="general")
    else:
        system = PLANNER_SYSTEM
        model = model_router.route(task, hint="general")

    messages = [{"role": "user", "content": f"Plan this task: {task}"}]
    raw = await ollama_client.chat(messages, model=model, system=system)
    plan = _parse_plan(raw, task)
    task_type = plan.get("task_type", "general")

    next_agent = task_type
    if plan.get("agent_id"):
        next_agent = "custom"

    return {
        "plan": plan,
        "task_type": task_type,
        "next_agent": next_agent,
        "iteration_count": state.get("iteration_count", 0) + 1,
    }


# Keyword sets for instant classification (no LLM needed)
_CODING_KW = {
    "code", "function", "class", "def ", "bug", "error", "debug", "python",
    "script", "implement", "program", "algorithm", "api", "fix ", "refactor",
    "import", "module", "syntax", "compile", "run ", "execute", "test",
}
_RESEARCH_KW = {
    "what is", "what are", "why is", "why does", "how does", "how do",
    "explain", "describe", "tell me", "research", "find out", "look up",
    "define", "meaning of", "difference between", "compare",
}
_DOCUMENT_KW = {
    "document", "pdf", "summarize", "summary", "analyse", "analyze",
    "extract", "file", "read the", "in this file", "from the document",
    "paragraph", "section",
}


def _fast_classify(task: str) -> str:
    """
    Returns task type via keyword match or '' if genuinely ambiguous.
    Runs in < 1 ms — no model inference.
    """
    lower = task.lower()
    # Score each category
    scores = {
        "coding":   sum(1 for kw in _CODING_KW   if kw in lower),
        "research": sum(1 for kw in _RESEARCH_KW  if kw in lower),
        "document": sum(1 for kw in _DOCUMENT_KW  if kw in lower),
    }
    best_type, best_score = max(scores.items(), key=lambda x: x[1])
    if best_score == 0:
        # No keywords matched — send to researcher (most general)
        return "research"
    # If two categories tie, defer to LLM for clarity
    tied = [t for t, s in scores.items() if s == best_score]
    if len(tied) > 1:
        return ""   # ambiguous — use LLM
    return best_type


def _parse_plan(raw: str, task: str) -> dict:
    text = raw.strip()
    if "```" in text:
        lines, in_block, json_lines = text.split("\n"), False, []
        for line in lines:
            if line.startswith("```"):
                in_block = not in_block
                continue
            if in_block or line.strip().startswith("{"):
                json_lines.append(line)
        text = "\n".join(json_lines)

    try:
        start, end = text.find("{"), text.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
    except json.JSONDecodeError:
        pass

    task_type = model_router.get_task_type(task)
    return {
        "task_type": task_type,
        "steps": ["Analyze task", "Execute", "Respond"],
        "tools_needed": [],
        "reasoning": "Fallback plan",
        "agent_id": "",
        "requires_code": "code" in task.lower(),
        "requires_search": any(w in task.lower() for w in ["find", "search", "what", "how"]),
    }
