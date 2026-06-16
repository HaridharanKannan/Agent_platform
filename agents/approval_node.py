"""Human approval node: pause graph execution and wait for human decision."""

from __future__ import annotations

import uuid
import json
from datetime import datetime, timezone

from loguru import logger
from langgraph.types import interrupt

from agents.state import AgentState
from database.init_db import get_connection


async def approval_node(state: AgentState) -> dict:
    """
    If the current action requires approval, interrupt the graph and
    record the pending request. On resume, the decision flows in via
    Command(resume=...).
    """
    if not state.get("requires_approval", False):
        return {"approved": True, "approval_decision": "auto_approved"}

    pending_tool = state.get("pending_tool", "unknown")
    pending_args = state.get("pending_args", {})
    session_id = state.get("session_id", "")
    user_id = state.get("user_id", 0)
    thread_id = state.get("thread_id", "")

    request_id = str(uuid.uuid4())

    # Persist the approval request so the UI can display it
    await _save_approval_request(
        request_id=request_id,
        thread_id=thread_id,
        session_id=session_id,
        user_id=user_id,
        action_type=pending_tool,
        action_data=pending_args,
        description=_describe(pending_tool, pending_args),
    )

    logger.info(f"[Approval] Waiting for human decision. request_id={request_id}")

    # Pause execution — resumes when the UI calls graph.ainvoke(Command(resume=decision))
    decision: str = interrupt({
        "request_id": request_id,
        "type": "approval_request",
        "tool": pending_tool,
        "args": pending_args,
        "description": _describe(pending_tool, pending_args),
    })

    approved = decision == "approve"
    await _resolve_approval_request(request_id, decision)

    logger.info(f"[Approval] Decision={decision} for request_id={request_id}")

    return {
        "approved": approved,
        "approval_decision": decision,
        "requires_approval": False,
    }


def _describe(tool: str, args: dict) -> str:
    """Human-readable description of the pending action."""
    if tool == "shell_execute":
        return f"Execute shell command: `{args.get('command', '')}`"
    if tool == "fs_delete":
        return f"Delete file: `{args.get('path', '')}`"
    if tool == "db_execute":
        return f"Run SQL: `{args.get('sql', '')}`"
    return f"Execute tool `{tool}` with args: {json.dumps(args)[:200]}"


async def _save_approval_request(
    request_id: str,
    thread_id: str,
    session_id: str,
    user_id: int,
    action_type: str,
    action_data: dict,
    description: str,
) -> None:
    async with get_connection() as db:
        await db.execute(
            """INSERT INTO approval_requests
               (request_id, thread_id, session_id, user_id, action_type, action_data, description)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                request_id,
                thread_id,
                session_id,
                user_id,
                action_type,
                json.dumps(action_data),
                description,
            ),
        )
        await db.commit()


async def _resolve_approval_request(request_id: str, decision: str) -> None:
    async with get_connection() as db:
        await db.execute(
            """UPDATE approval_requests
               SET status = ?, resolved_at = ?
               WHERE request_id = ?""",
            (decision, datetime.now(timezone.utc).isoformat(), request_id),
        )
        await db.commit()


async def get_pending_approvals(session_id: str) -> list[dict]:
    async with get_connection() as db:
        cur = await db.execute(
            """SELECT request_id, thread_id, action_type, action_data, description, created_at
               FROM approval_requests
               WHERE session_id = ? AND status = 'pending'
               ORDER BY created_at DESC""",
            (session_id,),
        )
        rows = await cur.fetchall()
    result = []
    for r in rows:
        try:
            data = json.loads(r["action_data"])
        except Exception:
            data = {}
        result.append({
            "request_id": r["request_id"],
            "thread_id": r["thread_id"],
            "action_type": r["action_type"],
            "action_data": data,
            "description": r["description"],
            "created_at": r["created_at"],
        })
    return result
