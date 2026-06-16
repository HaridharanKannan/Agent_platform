"""Coder agent: generate, explain, and review code."""

from __future__ import annotations

from loguru import logger

from agents.state import AgentState
from models.ollama_client import ollama_client
from models.model_router import model_router

CODER_SYSTEM = """You are an expert software engineer. When given a coding task:
1. Write clean, well-structured code
2. Add brief comments for non-obvious logic only
3. Include usage examples when helpful
4. Explain your implementation choices concisely
5. Default to Python unless another language is specified

Format code in proper markdown code blocks with language tags."""

CODE_REVIEW_SYSTEM = """You are a senior code reviewer. Analyze the provided code for:
1. Correctness and logic errors
2. Security vulnerabilities (SQL injection, XSS, path traversal, etc.)
3. Performance issues
4. Code style and readability
5. Missing error handling

Provide specific, actionable feedback."""


async def coder_node(state: AgentState) -> dict:
    task = state.get("task", "")
    plan = state.get("plan", {})
    logger.info(f"[Coder] task='{task[:80]}'")

    model = state.get("preferred_model") or model_router.route(task, hint="coding")

    # Check if this is a review or generation task
    task_lower = task.lower()
    if any(w in task_lower for w in ["review", "check", "audit", "analyze"]):
        system = CODE_REVIEW_SYSTEM
    else:
        system = CODER_SYSTEM

<<<<<<< HEAD
    from agents.agent_definition import apply_training_overlay
    _agent_id = state.get("preferred_agent", "") or "coder"
    system = await apply_training_overlay(_agent_id, system)

=======
>>>>>>> origin/main
    # Include plan context if available
    plan_context = ""
    if plan.get("steps"):
        steps = "\n".join(f"- {s}" for s in plan["steps"])
        plan_context = f"\nExecution plan:\n{steps}\n\n"

    messages = [{"role": "user", "content": f"{plan_context}Task: {task}"}]
    response = await ollama_client.chat(messages, model=model, system=system)

    # Extract code blocks
    code = _extract_code(response)

    return {
        "generated_code": code,
        "final_response": response,
    }


def _extract_code(text: str) -> str:
    """Extract first code block from markdown response."""
    lines = text.split("\n")
    in_block = False
    code_lines = []
    for line in lines:
        if line.startswith("```") and not in_block:
            in_block = True
            continue
        if line.startswith("```") and in_block:
            break
        if in_block:
            code_lines.append(line)
    return "\n".join(code_lines)
