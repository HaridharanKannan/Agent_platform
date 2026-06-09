"""
Admin REST API
==============
All endpoints require Super Admin or Admin role.
Provides user CRUD, bulk operations, role management,
API key lifecycle, session control, quota management, and audit export.
"""

from __future__ import annotations

import csv
import io
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ── Shared auth dependency (injected by app.py) ───────────────────────

def _require_admin(session: dict) -> dict:
    if session.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return session


def _require_super_admin(session: dict) -> dict:
    if session.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super Admin access required")
    return session


# ================================================================== #
# USER MANAGEMENT                                                       #
# ================================================================== #

class UserCreateRequest(BaseModel):
    username: str
    password: str
    email: str
    full_name: str = ""
    department: str = ""
    designation: str = ""
    role: str = "viewer"
    is_active: bool = True
    expiry_date: Optional[str] = None
    api_access: bool = False
    agent_access: bool = True
    workflow_access: bool = True


class UserUpdateRequest(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    expiry_date: Optional[str] = None


class PasswordResetRequest(BaseModel):
    new_password: str


class BulkUserRequest(BaseModel):
    user_ids: list[int]
    action: str  # "enable" | "disable" | "delete" | "assign_role"
    role: Optional[str] = None


@router.get("/users")
async def list_users(
    search: str = Query(""),
    role: str = Query(""),
    status: str = Query(""),
    limit: int = Query(100),
    offset: int = Query(0),
    session=Depends(lambda: None),  # replaced by app.py injector
):
    from database.init_db import get_connection
    conditions, params = [], []
    if search:
        conditions.append("(u.username LIKE ? OR u.email LIKE ? OR u.full_name LIKE ?)")
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]
    if role:
        conditions.append("u.role = ?")
        params.append(role)
    if status == "active":
        conditions.append("u.is_active = 1")
    elif status == "inactive":
        conditions.append("u.is_active = 0")
    elif status == "locked":
        conditions.append("u.locked_until > datetime('now')")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    async with get_connection() as db:
        cur = await db.execute(
            f"""SELECT u.id, u.username, u.email, u.full_name, u.department,
                       u.designation, u.role, u.is_active, u.created_at,
                       u.last_login, u.org_id, u.locked_until, u.failed_attempts,
                       (SELECT COUNT(*) FROM api_keys ak WHERE ak.user_id = u.id AND ak.is_active = 1) as api_key_count,
                       (SELECT COUNT(*) FROM sessions s WHERE s.user_id = u.id AND s.is_active = 1) as active_sessions
                FROM users u {where}
                ORDER BY u.created_at DESC
                LIMIT ? OFFSET ?""",
            params + [limit, offset],
        )
        rows = await cur.fetchall()
        count_cur = await db.execute(
            f"SELECT COUNT(*) as cnt FROM users u {where}", params
        )
        total = (await count_cur.fetchone())["cnt"]
    return {"users": [dict(r) for r in rows], "total": total}


@router.post("/users")
async def create_user(req: UserCreateRequest, session=Depends(lambda: None)):
    from auth.auth import auth_manager
    from auth.password_policy import validate_password, record_password
    from audit.audit_logger import audit_logger

    valid, errors = validate_password(req.password)
    if not valid:
        raise HTTPException(status_code=400, detail={"errors": errors})

    try:
        user = await auth_manager.create_user(
            username=req.username,
            email=req.email,
            password=req.password,
            role=req.role,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Save extended fields
    from database.init_db import get_connection
    async with get_connection() as db:
        await db.execute(
            """UPDATE users SET full_name=?, department=?, designation=?,
               is_active=?, expiry_date=? WHERE id=?""",
            (req.full_name, req.department, req.designation,
             int(req.is_active), req.expiry_date, user["id"]),
        )
        await db.commit()

    # Record password in history
    from auth.auth import auth_manager as am
    u = await am.get_user_by_username(req.username)
    if u:
        await record_password(u["id"], u.get("password_hash", ""))

    # Seed default quota
    from auth.rbac import rbac_engine
    await rbac_engine.upsert_quota(user["id"])

    await audit_logger.log(
        action_type="user.create",
        user_id=session.get("user_id", 0) if session else 0,
        username=session.get("username", "system") if session else "system",
        result="success",
        action_data={"target_user": req.username, "role": req.role},
        resource_type="user",
        resource_id=str(user["id"]),
    )
    return user


@router.get("/users/{user_id}")
async def get_user(user_id: int, session=Depends(lambda: None)):
    from auth.auth import auth_manager
    user = await auth_manager.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/users/{user_id}")
async def update_user(user_id: int, req: UserUpdateRequest, session=Depends(lambda: None)):
    from auth.auth import auth_manager
    from audit.audit_logger import audit_logger
    from database.init_db import get_connection

    before = await auth_manager.get_user_by_id(user_id)
    if not before:
        raise HTTPException(status_code=404, detail="User not found")

    fields: dict = {}
    if req.email is not None:
        fields["email"] = req.email
    if req.full_name is not None:
        fields["full_name"] = req.full_name
    if req.department is not None:
        fields["department"] = req.department
    if req.designation is not None:
        fields["designation"] = req.designation
    if req.role is not None:
        fields["role"] = req.role
    if req.is_active is not None:
        fields["is_active"] = int(req.is_active)
    if req.expiry_date is not None:
        fields["expiry_date"] = req.expiry_date

    if fields:
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        async with get_connection() as db:
            await db.execute(
                f"UPDATE users SET {set_clause}, updated_at = datetime('now') WHERE id = ?",
                list(fields.values()) + [user_id],
            )
            await db.commit()

    await audit_logger.log(
        action_type="user.update",
        user_id=session.get("user_id", 0) if session else 0,
        username=session.get("username", "system") if session else "system",
        result="success",
        action_data={"fields": list(fields.keys())},
        resource_type="user",
        resource_id=str(user_id),
        before_value=json.dumps({k: before.get(k) for k in fields}),
        after_value=json.dumps(fields),
    )
    return {"status": "updated"}


@router.delete("/users/{user_id}")
async def delete_user(user_id: int, session=Depends(lambda: None)):
    from auth.auth import auth_manager
    from audit.audit_logger import audit_logger

    caller_id = session.get("user_id", 0) if session else 0
    if user_id == caller_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")

    user = await auth_manager.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await auth_manager.delete_user(user_id)
    await audit_logger.log(
        action_type="user.delete",
        user_id=caller_id,
        username=session.get("username", "system") if session else "system",
        result="success",
        action_data={"deleted_user": user.get("username")},
        resource_type="user",
        resource_id=str(user_id),
    )
    return {"status": "deleted"}


@router.post("/users/{user_id}/reset-password")
async def reset_password(user_id: int, req: PasswordResetRequest, session=Depends(lambda: None)):
    from auth.auth import auth_manager
    from auth.password_policy import validate_password, record_password, check_password_history
    from audit.audit_logger import audit_logger

    valid, errors = validate_password(req.new_password)
    if not valid:
        raise HTTPException(status_code=400, detail={"errors": errors})

    not_reused = await check_password_history(user_id, req.new_password)
    if not not_reused:
        raise HTTPException(status_code=400, detail="Password was recently used. Choose a different password.")

    await auth_manager.change_password(user_id, req.new_password)
    # Get new hash for history
    user = await auth_manager.get_user_by_id(user_id)
    if user:
        from database.init_db import get_connection
        async with get_connection() as db:
            cur = await db.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,))
            row = await cur.fetchone()
        if row:
            await record_password(user_id, row["password_hash"])

    await audit_logger.log(
        action_type="user.password_reset",
        user_id=session.get("user_id", 0) if session else 0,
        username=session.get("username", "system") if session else "system",
        result="success",
        resource_type="user",
        resource_id=str(user_id),
    )
    return {"status": "password reset"}


@router.post("/users/{user_id}/unlock")
async def unlock_account(user_id: int, session=Depends(lambda: None)):
    from database.init_db import get_connection
    from auth.rate_limiter import clear_attempts
    from database.init_db import get_connection as gc

    async with gc() as db:
        cur = await db.execute("SELECT username FROM users WHERE id = ?", (user_id,))
        row = await cur.fetchone()
    if row:
        await clear_attempts(row["username"])
    async with get_connection() as db:
        await db.execute(
            "UPDATE users SET locked_until = NULL, failed_attempts = 0 WHERE id = ?", (user_id,)
        )
        await db.commit()
    return {"status": "unlocked"}


@router.post("/users/bulk")
async def bulk_user_action(req: BulkUserRequest, session=Depends(lambda: None)):
    from database.init_db import get_connection
    from audit.audit_logger import audit_logger

    if not req.user_ids:
        raise HTTPException(status_code=400, detail="No user IDs provided")

    affected = 0
    async with get_connection() as db:
        for uid in req.user_ids:
            if req.action == "enable":
                await db.execute("UPDATE users SET is_active = 1 WHERE id = ?", (uid,))
                affected += 1
            elif req.action == "disable":
                if uid != (session.get("user_id", 0) if session else 0):
                    await db.execute("UPDATE users SET is_active = 0 WHERE id = ?", (uid,))
                    affected += 1
            elif req.action == "delete":
                if uid != (session.get("user_id", 0) if session else 0):
                    await db.execute("DELETE FROM users WHERE id = ?", (uid,))
                    affected += 1
            elif req.action == "assign_role" and req.role:
                await db.execute("UPDATE users SET role = ? WHERE id = ?", (req.role, uid))
                affected += 1
        await db.commit()

    await audit_logger.log(
        action_type=f"user.bulk_{req.action}",
        user_id=session.get("user_id", 0) if session else 0,
        username=session.get("username", "system") if session else "system",
        result="success",
        action_data={"user_ids": req.user_ids, "action": req.action, "role": req.role},
    )
    return {"affected": affected}


# ================================================================== #
# ROLE MANAGEMENT                                                       #
# ================================================================== #

class RoleCreateRequest(BaseModel):
    name: str
    description: str = ""
    permissions: list[str] = []
    parent_role: str = ""
    color: str = "blue"


class RoleUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    permissions: Optional[list[str]] = None
    color: Optional[str] = None


@router.get("/roles")
async def list_roles(session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    return await rbac_engine.list_roles()


@router.post("/roles")
async def create_role(req: RoleCreateRequest, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    role_id = await rbac_engine.create_role(
        name=req.name, description=req.description,
        permissions=req.permissions, parent_role=req.parent_role,
        color=req.color, created_by=session.get("user_id", 0) if session else 0,
    )
    return {"role_id": role_id}


@router.patch("/roles/{role_id}")
async def update_role(role_id: str, req: RoleUpdateRequest, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    await rbac_engine.update_role(
        role_id=role_id, name=req.name, description=req.description,
        permissions=req.permissions, color=req.color,
        updated_by=session.get("user_id", 0) if session else 0,
    )
    return {"status": "updated"}


@router.delete("/roles/{role_id}")
async def delete_role(role_id: str, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    try:
        await rbac_engine.delete_role(role_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "deleted"}


# ================================================================== #
# API KEY MANAGEMENT                                                    #
# ================================================================== #

class APIKeyCreateRequest(BaseModel):
    name: str
    scopes: list[str] = ["read"]
    expires_days: Optional[int] = None
    rate_limit: int = 1000
    user_id: Optional[int] = None   # admin can create for another user


@router.get("/api-keys")
async def list_all_api_keys(session=Depends(lambda: None)):
    from auth.api_key_manager import api_key_manager
    return await api_key_manager.list_all_keys()


@router.get("/api-keys/my")
async def list_my_api_keys(session=Depends(lambda: None)):
    from auth.api_key_manager import api_key_manager
    uid = session.get("user_id", 0) if session else 0
    return await api_key_manager.list_keys(uid)


@router.post("/api-keys")
async def create_api_key(req: APIKeyCreateRequest, session=Depends(lambda: None)):
    from auth.api_key_manager import api_key_manager
    uid = req.user_id or (session.get("user_id", 0) if session else 0)
    result = await api_key_manager.create_key(
        user_id=uid, name=req.name,
        scopes=req.scopes, expires_days=req.expires_days,
        rate_limit=req.rate_limit,
        created_by=session.get("user_id", 0) if session else 0,
    )
    return result


@router.delete("/api-keys/{key_id}")
async def revoke_api_key(key_id: str, session=Depends(lambda: None)):
    from auth.api_key_manager import api_key_manager
    from audit.audit_logger import audit_logger
    await api_key_manager.revoke_key(key_id)
    await audit_logger.log(
        action_type="apikey.revoke",
        user_id=session.get("user_id", 0) if session else 0,
        username=session.get("username", "system") if session else "system",
        result="success",
        resource_type="api_key",
        resource_id=key_id,
    )
    return {"status": "revoked"}


@router.post("/api-keys/{key_id}/rotate")
async def rotate_api_key(key_id: str, session=Depends(lambda: None)):
    from auth.api_key_manager import api_key_manager
    new_key = await api_key_manager.rotate_key(key_id)
    return new_key


# ================================================================== #
# SESSION MANAGEMENT                                                    #
# ================================================================== #

@router.get("/sessions")
async def list_all_sessions(session=Depends(lambda: None)):
    from sessions.session_manager import session_manager
    return await session_manager.list_active_sessions()


@router.delete("/sessions/{session_id}")
async def revoke_session(session_id: str, session=Depends(lambda: None)):
    from sessions.session_manager import session_manager
    from audit.audit_logger import audit_logger
    await session_manager.terminate_session(session_id)
    await audit_logger.log(
        action_type="session.revoke",
        user_id=session.get("user_id", 0) if session else 0,
        username=session.get("username", "system") if session else "system",
        result="success",
        resource_type="session",
        resource_id=session_id,
    )
    return {"status": "revoked"}


@router.delete("/sessions/user/{user_id}")
async def revoke_user_sessions(user_id: int, session=Depends(lambda: None)):
    from database.init_db import get_connection
    from audit.audit_logger import audit_logger
    async with get_connection() as db:
        await db.execute(
            "UPDATE sessions SET is_active = 0 WHERE user_id = ?", (user_id,)
        )
        await db.commit()
    await audit_logger.log(
        action_type="session.revoke_all",
        user_id=session.get("user_id", 0) if session else 0,
        username=session.get("username", "system") if session else "system",
        result="success",
        resource_type="user",
        resource_id=str(user_id),
    )
    return {"status": "all sessions revoked"}


# ================================================================== #
# RESOURCE QUOTAS                                                       #
# ================================================================== #

class QuotaUpdateRequest(BaseModel):
    max_concurrent_sessions: Optional[int] = None
    max_agent_runs_daily: Optional[int] = None
    max_workflow_runs_daily: Optional[int] = None
    max_tool_calls_daily: Optional[int] = None
    max_requests_daily: Optional[int] = None
    max_requests_monthly: Optional[int] = None
    max_token_usage_daily: Optional[int] = None
    max_storage_mb: Optional[int] = None


@router.get("/quotas")
async def list_quotas(session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    return await rbac_engine.list_all_quotas()


@router.get("/quotas/{user_id}")
async def get_quota(user_id: int, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    return await rbac_engine.get_quota(user_id)


@router.put("/quotas/{user_id}")
async def update_quota(user_id: int, req: QuotaUpdateRequest, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    limits = {k: v for k, v in req.dict().items() if v is not None}
    await rbac_engine.upsert_quota(user_id, **limits)
    return {"status": "updated"}


# ================================================================== #
# PERMISSION MATRIX                                                     #
# ================================================================== #

class AgentPermRequest(BaseModel):
    user_id: int
    agent_id: str
    can_view: bool = False
    can_execute: bool = False
    can_edit: bool = False
    can_delete: bool = False
    can_share: bool = False
    can_export: bool = False


class ToolPermRequest(BaseModel):
    user_id: int
    tool_name: str
    can_view: bool = False
    can_execute: bool = False
    is_admin: bool = False


class WorkflowPermRequest(BaseModel):
    user_id: int
    workflow_id: str
    can_view: bool = False
    can_execute: bool = False
    can_edit: bool = False
    can_delete: bool = False
    can_export: bool = False


@router.get("/permissions/agents")
async def get_agent_permissions(session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    return await rbac_engine.get_all_agent_permissions()


@router.post("/permissions/agents")
async def set_agent_permission(req: AgentPermRequest, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    await rbac_engine.set_agent_permission(
        user_id=req.user_id, agent_id=req.agent_id,
        can_view=req.can_view, can_execute=req.can_execute,
        can_edit=req.can_edit, can_delete=req.can_delete,
        can_share=req.can_share, can_export=req.can_export,
        granted_by=session.get("user_id", 0) if session else 0,
    )
    return {"status": "saved"}


@router.get("/permissions/tools")
async def get_tool_permissions(session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    return await rbac_engine.get_all_tool_permissions()


@router.post("/permissions/tools")
async def set_tool_permission(req: ToolPermRequest, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    await rbac_engine.set_tool_permission(
        user_id=req.user_id, tool_name=req.tool_name,
        can_view=req.can_view, can_execute=req.can_execute,
        is_admin=req.is_admin,
        granted_by=session.get("user_id", 0) if session else 0,
    )
    return {"status": "saved"}


@router.post("/permissions/workflows")
async def set_workflow_permission(req: WorkflowPermRequest, session=Depends(lambda: None)):
    from auth.rbac import rbac_engine
    await rbac_engine.set_workflow_permission(
        user_id=req.user_id, workflow_id=req.workflow_id,
        can_view=req.can_view, can_execute=req.can_execute,
        can_edit=req.can_edit, can_delete=req.can_delete,
        can_export=req.can_export,
        granted_by=session.get("user_id", 0) if session else 0,
    )
    return {"status": "saved"}


# ================================================================== #
# AUDIT LOG                                                             #
# ================================================================== #

@router.get("/audit")
async def get_audit_log(
    limit: int = Query(100),
    offset: int = Query(0),
    action: str = Query(""),
    user: str = Query(""),
    result: str = Query(""),
    resource_type: str = Query(""),
    from_date: str = Query(""),
    to_date: str = Query(""),
    session=Depends(lambda: None),
):
    from audit.audit_logger import audit_logger
    return await audit_logger.get_logs(
        limit=limit, offset=offset,
        action_filter=action or None,
        user_filter=user or None,
        result_filter=result or None,
        resource_type=resource_type or None,
        from_date=from_date or None,
        to_date=to_date or None,
    )


@router.get("/audit/export")
async def export_audit_log(
    fmt: str = Query("csv"),
    limit: int = Query(10000),
    session=Depends(lambda: None),
):
    from audit.audit_logger import audit_logger
    logs = await audit_logger.get_logs(limit=limit)

    if fmt == "json":
        content = json.dumps(logs, indent=2)
        media_type = "application/json"
        filename = "audit_export.json"
    else:
        output = io.StringIO()
        if logs:
            writer = csv.DictWriter(output, fieldnames=logs[0].keys())
            writer.writeheader()
            writer.writerows(logs)
        content = output.getvalue()
        media_type = "text/csv"
        filename = "audit_export.csv"

    return StreamingResponse(
        io.BytesIO(content.encode()),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ================================================================== #
# ADMIN DASHBOARD STATS                                                 #
# ================================================================== #

@router.get("/stats")
async def admin_stats(session=Depends(lambda: None)):
    from database.init_db import get_connection
    from audit.audit_logger import audit_logger

    async with get_connection() as db:
        total_users = (await (await db.execute("SELECT COUNT(*) as c FROM users")).fetchone())["c"]
        active_users = (await (await db.execute("SELECT COUNT(*) as c FROM users WHERE is_active = 1")).fetchone())["c"]
        locked_users = (await (await db.execute(
            "SELECT COUNT(*) as c FROM users WHERE locked_until > datetime('now')"
        )).fetchone())["c"]
        active_sessions = (await (await db.execute(
            "SELECT COUNT(*) as c FROM sessions WHERE is_active = 1 AND expires_at > datetime('now')"
        )).fetchone())["c"]
        active_api_keys = (await (await db.execute(
            "SELECT COUNT(*) as c FROM api_keys WHERE is_active = 1"
        )).fetchone())["c"]
        total_roles = (await (await db.execute("SELECT COUNT(*) as c FROM roles")).fetchone())["c"]
        # Role distribution
        role_cur = await db.execute(
            "SELECT role, COUNT(*) as cnt FROM users GROUP BY role ORDER BY cnt DESC"
        )
        role_dist = [dict(r) for r in await role_cur.fetchall()]
        # Failed logins in last 24h
        failed_logins = (await (await db.execute(
            "SELECT COUNT(*) as c FROM login_attempts WHERE success = 0 AND attempted_at >= datetime('now', '-1 day')"
        )).fetchone())["c"]
        # Recent signups
        new_users_7d = (await (await db.execute(
            "SELECT COUNT(*) as c FROM users WHERE created_at >= datetime('now', '-7 days')"
        )).fetchone())["c"]

    audit_count = await audit_logger.count_logs()

    return {
        "total_users": total_users,
        "active_users": active_users,
        "inactive_users": total_users - active_users,
        "locked_users": locked_users,
        "active_sessions": active_sessions,
        "active_api_keys": active_api_keys,
        "total_roles": total_roles,
        "role_distribution": role_dist,
        "failed_logins_24h": failed_logins,
        "new_users_7d": new_users_7d,
        "total_audit_events": audit_count,
    }
