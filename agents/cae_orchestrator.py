"""
CAE Expert Orchestrator — Multi-agent supervisor for CAE automation.

Workflow
--------
  PLAN      → LLM decomposes the task into ordered sub-tasks (ansa / animator)
  EXECUTE   → Runs each sub-agent sequentially, capturing results
  EVALUATE  → LLM grades each result; replans/reassigns on failure
  SYNTHESIZE→ Final engineering report assembled from all results

Live execution state is stored in _cae_execution_states so the /cae
panel can display real-time progress without blocking the LLM loop.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional

from loguru import logger

from agents.state import AgentState

# ── Live state (polled by /cae panel) ─────────────────────────────────────────
_cae_execution_states: dict[str, dict] = {}

_MAX_RETRIES       = 2
_PLAN_RETRIES      = 2

# ─────────────────────────────────────────────────────────────────────────────
# System prompts
# ─────────────────────────────────────────────────────────────────────────────

_PLANNER_SYSTEM = """\
You are a CAE (Computer-Aided Engineering) expert orchestrator.
Decompose the given task into a precise, ordered sequence of sub-tasks.

Each sub-task must be assigned to exactly one of:
  "ansa"     — ANSA pre/post-processing (model setup, meshing, BCs, connections, analysis deck)
  "animator" — Post-processing & animation (result extraction, animation, report plots)

Respond ONLY with valid JSON in this exact schema — no prose, no markdown fences:
{
  "goal": "<one-sentence summary of the overall task>",
  "subtasks": [
    {
      "id": "1",
      "agent": "ansa",
      "task": "<detailed task instruction for the sub-agent>",
      "expected_output": "<what a successful result looks like>",
      "priority": 1
    }
  ]
}

Rules:
- Order sub-tasks by dependency (prerequisites first).
- Be specific — each sub-agent sees only its own task description.
- Reference ANSA module categories (e.g., ANSA mesh, ANSA BCs, ANSA solver deck).
- No more than 8 sub-tasks total.
"""

_EVALUATOR_SYSTEM = """\
You are a CAE quality assessor. Evaluate whether a sub-agent result satisfies the requirement.
Respond ONLY with valid JSON — no prose:
{
  "success": true,
  "confidence": 0.9,
  "reason": "<brief explanation>",
  "retry_guidance": "<if failed: a different approach to try>"
}
"""

_SYNTHESIZER_SYSTEM = """\
You are a senior CAE engineer writing a final engineering summary.
Consolidate the sub-agent results into a clear, structured Markdown report.
Use: ## Goal, ## Execution Summary (table of sub-tasks + status), ## Key Results, ## Next Steps.
Be technical and precise.
"""


# ─────────────────────────────────────────────────────────────────────────────
# Data structures
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class SubTaskRecord:
    id:              str
    agent:           str
    task:            str
    expected_output: str
    priority:        int  = 1
    status:          str  = "pending"   # pending|running|evaluating|done|failed|replanning
    result:          str  = ""
    evaluation:      dict = field(default_factory=dict)
    retries:         int  = 0
    error:           str  = ""
    started_at:      float = 0.0
    finished_at:     float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


# ─────────────────────────────────────────────────────────────────────────────
# State helpers
# ─────────────────────────────────────────────────────────────────────────────

def _set_state(session_id: str, update: dict) -> None:
    if session_id not in _cae_execution_states:
        _cae_execution_states[session_id] = {}
    _cae_execution_states[session_id].update(update)
    _cae_execution_states[session_id]["updated_at"] = time.time()


def get_cae_state(session_id: str) -> dict:
    """Return the live execution state for the given session (read-only copy)."""
    return dict(_cae_execution_states.get(session_id, {}))


def list_cae_sessions() -> list[dict]:
    """Return a summary list of all CAE sessions (for the left sidebar)."""
    rows = []
    for sid, st in _cae_execution_states.items():
        rows.append({
            "session_id": sid,
            "goal":       st.get("goal", "")[:60],
            "status":     st.get("status", "unknown"),
            "started_at": st.get("started_at", 0),
            "updated_at": st.get("updated_at", 0),
        })
    return sorted(rows, key=lambda r: r["started_at"], reverse=True)


# ─────────────────────────────────────────────────────────────────────────────
# Main orchestrator node
# ─────────────────────────────────────────────────────────────────────────────

async def cae_orchestrator_node(state: AgentState) -> dict:
    """LangGraph node — CAE multi-agent supervisor."""
    from models.ollama_client import ollama_client
    from models.model_router import model_router

    task       = state.get("task", "")
    session_id = state.get("session_id") or str(uuid.uuid4())
    model      = state.get("preferred_model") or model_router.route(task, hint="cae")

    logger.info(f"[cae_orchestrator] session={session_id[:8]} task='{task[:80]}' model={model}")

    _set_state(session_id, {
        "status":          "planning",
        "goal":            task[:300],
        "plan":            [],
        "current_subtask": -1,
        "final_response":  "",
        "started_at":      time.time(),
        "model":           model,
        "session_id":      session_id,
    })

    # ── PHASE 1: PLAN ────────────────────────────────────────────────────────
    subtasks = await _build_plan(task, model, ollama_client)
    _set_state(session_id, {
        "status": "executing",
        "plan":   [s.to_dict() for s in subtasks],
    })
    logger.info(f"[cae_orchestrator] plan: {len(subtasks)} subtask(s)")

    # ── PHASE 2: EXECUTE + EVALUATE ─────────────────────────────────────────
    all_results: list[dict] = []
    base_sub_state = dict(state)

    for i, st in enumerate(subtasks):
        _set_state(session_id, {
            "current_subtask": i,
            "plan":            [s.to_dict() for s in subtasks],
        })

        for attempt in range(_MAX_RETRIES + 1):
            st.status     = "running"
            st.started_at = time.time()
            _sync_plan(session_id, subtasks)

            logger.info(
                f"[cae_orchestrator] subtask {st.id} attempt={attempt} "
                f"agent={st.agent} task='{st.task[:60]}'"
            )

            try:
                sub_state       = {**base_sub_state, "task": st.task, "tool_results": []}
                st.result       = await _run_sub_agent(st.agent, sub_state)
            except Exception as exc:
                st.result = f"[Sub-agent error: {exc}]"
                logger.warning(f"[cae_orchestrator] subtask {st.id} raised: {exc}")

            # Evaluate result
            st.status = "evaluating"
            _sync_plan(session_id, subtasks)

            evaluation   = await _evaluate(st, model, ollama_client)
            st.evaluation  = evaluation
            st.finished_at = time.time()

            if evaluation.get("success", False):
                st.status = "done"
                _sync_plan(session_id, subtasks)
                logger.info(f"[cae_orchestrator] subtask {st.id} ✓ done")
                break
            else:
                st.retries = attempt + 1
                if attempt < _MAX_RETRIES:
                    guidance = evaluation.get("retry_guidance", "")
                    st.task   = f"{st.task}\n\n[RETRY {attempt + 1}: {guidance}]"
                    st.status = "replanning"
                    _sync_plan(session_id, subtasks)
                    logger.info(f"[cae_orchestrator] subtask {st.id} replanning…")
                else:
                    st.status = "failed"
                    st.error  = evaluation.get("reason", "Max retries exceeded")
                    _sync_plan(session_id, subtasks)
                    logger.warning(f"[cae_orchestrator] subtask {st.id} ✗ failed")

        all_results.append({
            "id":     st.id,
            "agent":  st.agent,
            "task":   st.task,
            "result": st.result,
            "status": st.status,
        })

    # ── PHASE 3: SYNTHESIZE ──────────────────────────────────────────────────
    _set_state(session_id, {"status": "synthesizing"})

    synthesis_prompt = _synthesis_prompt(task, subtasks, all_results)
    from agents.agent_definition import apply_training_overlay
    _cae_system = await apply_training_overlay(
        state.get("preferred_agent", "") or "cae_orchestrator", _SYNTHESIZER_SYSTEM
    )
    final_response   = await ollama_client.chat(
        [{"role": "user", "content": synthesis_prompt}],
        model=model, system=_cae_system, temperature=0.3,
    )
    final_response = _strip_think(final_response) or final_response or "Done."

    _set_state(session_id, {
        "status":         "done",
        "final_response": final_response,
        "plan":           [s.to_dict() for s in subtasks],
    })

    existing = list(state.get("tool_results") or [])
    return {
        "final_response": final_response,
        "cae_plan":       [s.to_dict() for s in subtasks],
        "tool_results":   existing + [
            {"call": f"subtask_{r['id']}:{r['agent']}", "result": r["result"][:300]}
            for r in all_results
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

async def _build_plan(task: str, model: str, ollama_client) -> list[SubTaskRecord]:
    """Ask the planner LLM to decompose the task into sub-tasks."""
    for attempt in range(_PLAN_RETRIES + 1):
        raw = await ollama_client.chat(
            [{"role": "user", "content": f"Decompose this CAE task:\n\n{task}"}],
            model=model, system=_PLANNER_SYSTEM, temperature=0.1,
        )
        data = _parse_json(raw)
        if data and isinstance(data.get("subtasks"), list) and data["subtasks"]:
            return [
                SubTaskRecord(
                    id              = str(s.get("id", i + 1)),
                    agent           = s.get("agent", "ansa"),
                    task            = s.get("task", ""),
                    expected_output = s.get("expected_output", ""),
                    priority        = s.get("priority", i + 1),
                )
                for i, s in enumerate(data["subtasks"])
            ]
        logger.warning(f"[cae_orchestrator] plan parse failed (attempt {attempt}): {raw[:200]}")

    # Fallback: single ansa task
    return [SubTaskRecord(
        id="1", agent="ansa", task=task,
        expected_output="Task completed successfully", priority=1,
    )]


async def _run_sub_agent(agent_type: str, sub_state: AgentState) -> str:
    """Dispatch to the correct sub-agent and return its final_response."""
    if agent_type == "ansa":
        from agents.ansa_agent import ansa_agent_node
        result = await ansa_agent_node(sub_state)
    elif agent_type == "animator":
        from agents.animator_agent import animator_agent_node
        result = await animator_agent_node(sub_state)
    else:
        from agents.researcher import researcher_node
        result = await researcher_node(sub_state)
    return result.get("final_response", "")


async def _evaluate(
    st: SubTaskRecord,
    model: str,
    ollama_client,
) -> dict:
    """LLM-grade the sub-task result; fall back to heuristic if parse fails."""
    prompt = (
        f"Subtask: {st.task[:400]}\n"
        f"Expected: {st.expected_output[:200]}\n"
        f"Result: {st.result[:600]}\n\nEvaluate."
    )
    try:
        raw  = await ollama_client.chat(
            [{"role": "user", "content": prompt}],
            model=model, system=_EVALUATOR_SYSTEM, temperature=0.0,
        )
        data = _parse_json(raw)
        if data and "success" in data:
            return data
    except Exception as exc:
        logger.warning(f"[cae_orchestrator] evaluation LLM error: {exc}")

    # Heuristic: flag common error keywords
    r = st.result.lower()
    ok = not any(kw in r for kw in ("[error", "dynamic call error", "exception", "traceback", "failed"))
    return {
        "success":       ok,
        "confidence":    0.5,
        "reason":        "heuristic — no error keywords found" if ok else "result contains error indicators",
        "retry_guidance": "Try a different ANSA API method or check input parameters",
    }


def _sync_plan(session_id: str, subtasks: list[SubTaskRecord]) -> None:
    _set_state(session_id, {"plan": [s.to_dict() for s in subtasks]})


def _synthesis_prompt(task: str, subtasks: list, results: list) -> str:
    lines = [f"**Original task:** {task}\n", "**Sub-task results:**\n"]
    for r in results:
        icon = "✓" if r["status"] == "done" else "✗"
        lines.append(
            f"{icon} [{r['agent'].upper()}] {r['task'][:150]}\n"
            f"   Result: {r['result'][:400]}\n"
        )
    lines.append("\nWrite the final engineering summary report.")
    return "\n".join(lines)


def _parse_json(text: str) -> Optional[dict]:
    text = _strip_think(text).strip()
    for candidate in [
        text,
        re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text, re.DOTALL),
        re.search(r"\{[\s\S]*\}", text),
    ]:
        if candidate is None:
            continue
        s = candidate.group(1) if hasattr(candidate, "group") else candidate
        try:
            return json.loads(s)
        except Exception:
            pass
    return None


def _strip_think(text: str) -> str:
    if not text or "<think>" not in text:
        return text
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
