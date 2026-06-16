"""
Tool Permission Engine — zero-trust server-side authorization for every tool call.

Resolution order (first match wins):
  1. Tool disabled             → deny
  2. Tool unhealthy            → deny
  3. Explicit deny policy      → deny
  4. Tool allowed_roles list   → check membership
  5. Role-based RBAC           → check permission token
  6. Explicit allow policy     → allow
  7. Default                   → allow if RBAC passes, deny otherwise

All decisions are optionally logged to the audit log.
"""

from __future__ import annotations

import json
from typing import Optional

from loguru import logger


class ToolPermissionEngine:
    """
    Validates tool access for a given (user, role, agent, project) tuple.
    Called once before every tool execution.
    """

    async def check(
        self,
        tool_name: str,
        user_id: int,
        role: str,
        agent_id: str = "",
        project_id: str = "",
        department: str = "",
        audit: bool = True,
    ) -> tuple[bool, str]:
        """
        Returns (allowed: bool, reason: str).
        """
        from tools.registry import tool_registry, HealthStatus
        from auth.permissions import permission_manager

        tdef = tool_registry.get(tool_name)
        if not tdef:
            return False, f"Tool '{tool_name}' not registered"

        # 1. Tool disabled
        if not tdef.is_enabled:
            return False, f"Tool '{tool_name}' is disabled"

        # 2. Tool unhealthy
        if tdef.health_status == HealthStatus.UNHEALTHY:
            return False, f"Tool '{tool_name}' is unhealthy (success_rate={tdef.success_rate:.0%})"

        # Load explicit policies from DB once per check
        deny_policies, allow_policies = await self._load_policies(tdef.tool_id)

        # 3. Explicit deny policies
        if self._matches_any(deny_policies, user_id, role, agent_id, project_id, department):
            reason = f"Explicit deny policy for tool '{tool_name}'"
            if audit:
                await self._audit(user_id, role, tool_name, False, reason, agent_id, project_id)
            return False, reason

        # 4. Tool-level allowed_roles restriction
        allowed_roles = tdef.allowed_roles
        if allowed_roles and role not in allowed_roles and "*" not in allowed_roles:
            reason = f"Role '{role}' not in allowed_roles for tool '{tool_name}'"
            if audit:
                await self._audit(user_id, role, tool_name, False, reason, agent_id, project_id)
            return False, reason

        # 5. Tool-level allowed_agents restriction
        allowed_agents = tdef.allowed_agents
        if allowed_agents and agent_id not in allowed_agents and "*" not in allowed_agents:
            reason = f"Agent '{agent_id}' not in allowed_agents for tool '{tool_name}'"
            if audit:
                await self._audit(user_id, role, tool_name, False, reason, agent_id, project_id)
            return False, reason

        # 6. RBAC permission check
        rbac_ok = permission_manager.has_permission(role, tdef.permission)
        if not rbac_ok:
            # Explicit allow policy can override RBAC
            if self._matches_any(allow_policies, user_id, role, agent_id, project_id, department):
                if audit:
                    await self._audit(user_id, role, tool_name, True, "explicit allow (override RBAC)", agent_id, project_id)
                return True, "explicit allow policy"
            reason = f"RBAC: role '{role}' lacks permission '{tdef.permission}'"
            if audit:
                await self._audit(user_id, role, tool_name, False, reason, agent_id, project_id)
            return False, reason

        if audit:
            await self._audit(user_id, role, tool_name, True, "RBAC pass", agent_id, project_id)
        return True, "allowed"

    async def check_category(
        self,
        category: str,
        role: str,
        agent_id: str = "",
        allowed_categories: Optional[list] = None,
        blocked_categories: Optional[list] = None,
    ) -> tuple[bool, str]:
        """Check whether a tool category is accessible for an agent."""
        if blocked_categories and category in blocked_categories:
            return False, f"Category '{category}' is blocked for agent"
        if allowed_categories and category not in allowed_categories:
            return False, f"Category '{category}' not in agent's allowed_categories"
        return True, "allowed"

    async def _load_policies(self, tool_id: str) -> tuple[list[dict], list[dict]]:
        """Return (deny_policies, allow_policies) from tool_access_policies table."""
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT entity_type, entity_value, access "
                    "FROM tool_access_policies WHERE tool_id=?",
                    (tool_id,),
                )
                rows = await cur.fetchall()
            deny  = [dict(r) for r in rows if r["access"] == "deny"]
            allow = [dict(r) for r in rows if r["access"] == "allow"]
            return deny, allow
        except Exception:
            return [], []

    def _matches_any(
        self,
        policies: list[dict],
        user_id: int,
        role: str,
        agent_id: str,
        project_id: str,
        department: str,
    ) -> bool:
        for p in policies:
            et, ev = p["entity_type"], p["entity_value"]
            if et == "user"       and ev == str(user_id):   return True
            if et == "role"       and ev == role:            return True
            if et == "agent"      and ev == agent_id:        return True
            if et == "project"    and ev == project_id:      return True
            if et == "department" and ev == department:      return True
        return False

    async def _audit(
        self,
        user_id: int,
        role: str,
        tool_name: str,
        allowed: bool,
        reason: str,
        agent_id: str,
        project_id: str,
    ) -> None:
        try:
            from audit.audit_logger import audit_logger
            await audit_logger.log(
                user_id=user_id,
                action_type="tool_permission_check",
                action_data={
                    "tool": tool_name,
                    "role": role,
                    "agent_id": agent_id,
                    "project_id": project_id,
                    "allowed": allowed,
                    "reason": reason,
                },
                result="success" if allowed else "denied",
            )
        except Exception:
            pass

    # ── Policy management ────────────────────────────────────────────

    async def add_policy(
        self,
        tool_id: str,
        entity_type: str,
        entity_value: str,
        access: str = "allow",
        granted_by: int = 1,
    ) -> str:
        import uuid as _uuid
        policy_id = str(_uuid.uuid4())
        from database.init_db import get_connection
        async with get_connection() as db:
            await db.execute(
                """INSERT OR REPLACE INTO tool_access_policies
                   (policy_id, tool_id, entity_type, entity_value, access, granted_by)
                   VALUES (?,?,?,?,?,?)""",
                (policy_id, tool_id, entity_type, entity_value, access, granted_by),
            )
            await db.commit()
        return policy_id

    async def remove_policy(self, policy_id: str) -> None:
        from database.init_db import get_connection
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM tool_access_policies WHERE policy_id=?", (policy_id,)
            )
            await db.commit()

    async def list_policies(self, tool_id: Optional[str] = None) -> list[dict]:
        from database.init_db import get_connection
        async with get_connection() as db:
            if tool_id:
                cur = await db.execute(
                    "SELECT * FROM tool_access_policies WHERE tool_id=? ORDER BY created_at DESC",
                    (tool_id,),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM tool_access_policies ORDER BY created_at DESC"
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]


tool_permission_engine = ToolPermissionEngine()
