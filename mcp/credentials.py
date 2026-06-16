"""
Per-request MCP credentials via Python context variables.

Using contextvars means the values propagate automatically through every
`await` in the same async task, so there's no need to thread user_id/api_key
through every function signature.  Values are isolated per-task, making this
safe for concurrent multi-user requests.

Usage
-----
Set before starting an agent run:

    from mcp.credentials import set_mcp_credentials
<<<<<<< HEAD
    token = set_mcp_credentials(user_id="alice", api_key="sk-alice-001", agent_id="hpc_agent")
=======
    token = set_mcp_credentials(user_id="alice", api_key="sk-alice-001")
>>>>>>> origin/main
    try:
        ...
    finally:
        reset_mcp_credentials(token)

Read inside MCPClient._build_headers() (happens automatically):

    from mcp.credentials import get_mcp_credentials
<<<<<<< HEAD
    uid, key, agent_id = get_mcp_credentials()
=======
    uid, key = get_mcp_credentials()
>>>>>>> origin/main
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import NamedTuple


<<<<<<< HEAD
_ctx_user_id:  ContextVar[str] = ContextVar("mcp_user_id",  default="")
_ctx_api_key:  ContextVar[str] = ContextVar("mcp_api_key",  default="")
_ctx_agent_id: ContextVar[str] = ContextVar("mcp_agent_id", default="")


class _Tokens(NamedTuple):
    user_id_token:  object
    api_key_token:  object
    agent_id_token: object


def set_mcp_credentials(user_id: str, api_key: str, agent_id: str = "") -> _Tokens:
    """Set credentials for the current async task. Returns tokens for reset.

    agent_id is sent as X-Agent-ID to MCP servers for per-agent tool whitelisting.
    """
    t1 = _ctx_user_id.set(user_id or "")
    t2 = _ctx_api_key.set(api_key or "")
    t3 = _ctx_agent_id.set(agent_id or "")
    return _Tokens(t1, t2, t3)


def reset_mcp_credentials(tokens: _Tokens) -> None:
    """Restore previous credential values (call in a finally block).

    Silently ignores ValueError: a Token can only be reset in the Context
    where it was created.  Async-generator cleanup runs in a different Context,
    so the reset is a no-op there — the values are task-local and won't escape.
    """
    try:
        _ctx_user_id.reset(tokens.user_id_token)
    except ValueError:
        pass
    try:
        _ctx_api_key.reset(tokens.api_key_token)
    except ValueError:
        pass
    try:
        _ctx_agent_id.reset(tokens.agent_id_token)
    except ValueError:
        pass


def get_mcp_credentials() -> tuple[str, str, str]:
    """Return (user_id, api_key, agent_id) for the current async task."""
    return _ctx_user_id.get(), _ctx_api_key.get(), _ctx_agent_id.get()
=======
_ctx_user_id: ContextVar[str] = ContextVar("mcp_user_id", default="")
_ctx_api_key: ContextVar[str] = ContextVar("mcp_api_key", default="")


class _Tokens(NamedTuple):
    user_id_token: object
    api_key_token: object


def set_mcp_credentials(user_id: str, api_key: str) -> _Tokens:
    """Set credentials for the current async task. Returns tokens for reset."""
    t1 = _ctx_user_id.set(user_id or "")
    t2 = _ctx_api_key.set(api_key or "")
    return _Tokens(t1, t2)


def reset_mcp_credentials(tokens: _Tokens) -> None:
    """Restore previous credential values (call in a finally block)."""
    _ctx_user_id.reset(tokens.user_id_token)
    _ctx_api_key.reset(tokens.api_key_token)


def get_mcp_credentials() -> tuple[str, str]:
    """Return (user_id, api_key) for the current async task."""
    return _ctx_user_id.get(), _ctx_api_key.get()
>>>>>>> origin/main
