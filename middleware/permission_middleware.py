"""
Permission Middleware
=====================
FastAPI dependency factories for role, permission, and quota checks.

Usage in route:
    @router.get("/foo", dependencies=[Depends(require_permission("agents:execute"))])

Or in function signature:
    async def my_route(session=Depends(get_session_or_apikey)):
        ...
"""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Request


# ── Session / API-key resolution ──────────────────────────────────────

async def get_session_or_apikey(
    authorization: str = Header(None),
    x_api_key: str = Header(None, alias="X-Api-Key"),
) -> dict:
    """
    Resolve a request identity from either:
      - Bearer JWT session token
      - X-Api-Key header (scoped API key)
    Returns a session-like dict: {user_id, username, role, permissions, scopes}.
    """
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
        from sessions.session_manager import session_manager
        session = await session_manager.get_session_from_token(token)
        if not session:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        return session

    if x_api_key:
        from auth.api_key_manager import api_key_manager
        key_info = await api_key_manager.validate_key(x_api_key)
        if not key_info:
            raise HTTPException(status_code=401, detail="Invalid or expired API key")
        return {
            "user_id": key_info["user_id"],
            "username": key_info["username"],
            "role": key_info["role"],
            "permissions": key_info["scopes"],
            "scopes": key_info["scopes"],
            "session_id": f"apikey:{key_info['key_id']}",
            "workspace": f"workspace_{key_info['username']}",
        }

    raise HTTPException(status_code=401, detail="Missing authentication credentials")


# ── Role guard factories ───────────────────────────────────────────────

def require_role(*roles: str):
    """Factory: allow only users whose role is in `roles`."""
    async def _check(session: dict = Depends(get_session_or_apikey)) -> dict:
        if session.get("role") not in roles:
            raise HTTPException(
                status_code=403,
                detail=f"Role '{session.get('role')}' is not permitted. Required: {list(roles)}",
            )
        return session
    return _check


def require_admin():
    return require_role("admin", "super_admin")


def require_super_admin():
    return require_role("super_admin")


# ── Permission guard factory ───────────────────────────────────────────

def require_permission(permission: str):
    """Factory: check that the user's role has `permission`."""
    async def _check(session: dict = Depends(get_session_or_apikey)) -> dict:
        from auth.rbac import rbac_engine
        role = session.get("role", "")
        allowed = await rbac_engine.user_has_permission(
            session.get("user_id", 0), role, permission
        )
        if not allowed:
            raise HTTPException(
                status_code=403,
                detail=f"Permission '{permission}' required",
            )
        return session
    return _check


# ── Account status guard ───────────────────────────────────────────────

async def require_active_account(session: dict = Depends(get_session_or_apikey)) -> dict:
    """Rejects requests from disabled or expired accounts."""
    from auth.auth import auth_manager
    user = await auth_manager.get_user_by_id(session.get("user_id", 0))
    if not user or not user.get("is_active"):
        raise HTTPException(status_code=403, detail="Account is disabled")
    expiry = user.get("expiry_date")
    if expiry:
        from datetime import date
        if expiry < str(date.today()):
            raise HTTPException(status_code=403, detail="Account has expired")
    return session


# ── Quota guard ────────────────────────────────────────────────────────

async def check_quota(session: dict = Depends(get_session_or_apikey)) -> dict:
    """Increment request counter and reject if daily quota exceeded."""
    from auth.rbac import rbac_engine
    user_id = session.get("user_id", 0)
    if user_id:
        allowed, reason = await rbac_engine.check_and_increment_request(user_id)
        if not allowed:
            raise HTTPException(status_code=429, detail=reason)
    return session


# ── Lock check ─────────────────────────────────────────────────────────

async def check_account_not_locked(username: str) -> None:
    """Raise 403 if the account is currently locked."""
    from auth.rate_limiter import is_account_locked
    locked, reason = await is_account_locked(username)
    if locked:
        raise HTTPException(status_code=403, detail=reason)
