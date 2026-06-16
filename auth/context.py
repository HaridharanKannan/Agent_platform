"""
Request-scoped user context via contextvars.
Lets deep call stacks (tool handlers, MCP registry) read the current
caller's user_id without threading it through every function signature.

Usage
-----
Set at the authentication boundary (session guard / API key validation):
    from auth.context import current_user_id
    current_user_id.set(session["user_id"])

Read anywhere downstream (e.g. MCP tool handler):
    from auth.context import current_user_id
    uid = current_user_id.get()   # 0 if not set
"""
import contextvars

current_user_id: contextvars.ContextVar[int] = contextvars.ContextVar(
    "current_user_id", default=0
)
