"""
Dynamic RBAC Engine
===================
Combines static YAML roles (backward compat) with DB-stored custom roles.
Provides resource-level permission checks for agents, tools, and workflows.
"""

from __future__ import annotations

import json
import uuid
from typing import Optional

from loguru import logger

from database.init_db import get_connection

# All available permission tokens — extend as needed
ALL_PERMISSIONS = [
    "chat",
    "agents:view", "agents:execute", "agents:create", "agents:edit", "agents:delete",
    "tools:view", "tools:execute", "tools:admin",
    "tools:filesystem:read", "tools:filesystem:write", "tools:filesystem:delete",
    "tools:shell:execute", "tools:database:read", "tools:database:write",
    "tools:rag:search", "tools:rag:admin",
    "workflows:view", "workflows:execute", "workflows:create", "workflows:edit", "workflows:delete",
    "knowledge:view", "knowledge:create", "knowledge:delete",
    "memory:read", "memory:write", "memory:admin",
    "documents:read", "documents:upload", "documents:delete",
    "mcp:view", "mcp:execute", "mcp:admin",
    "rag:view", "rag:admin",
    "audit:view", "audit:export",
    "settings:view", "settings:admin",
    "users:view", "users:create", "users:edit", "users:delete",
    "roles:view", "roles:create", "roles:edit", "roles:delete",
    "apikeys:manage",
    "sessions:view", "sessions:revoke",
    "quotas:view", "quotas:manage",
    "admin:*",
]

# Default system roles seeded on first startup
_SYSTEM_ROLES = [
    {
        "role_id": "super_admin",
        "name": "Super Admin",
        "description": "Full platform control",
        "permissions": ["*"],
        "color": "red",
        "is_system": 1,
    },
    {
        "role_id": "admin",
        "name": "Admin",
        "description": "User and workflow management",
        "permissions": [
            "chat", "agents:*", "tools:view", "tools:execute",
            "workflows:*", "knowledge:*", "memory:*",
            "documents:*", "audit:view", "audit:export",
            "users:view", "users:create", "users:edit",
            "roles:view", "sessions:view", "sessions:revoke",
            "quotas:view", "settings:view", "mcp:view", "mcp:execute",
            "rag:view", "apikeys:manage",
        ],
        "color": "orange",
        "is_system": 1,
    },
    {
        "role_id": "developer",
        "name": "Agent Developer",
        "description": "Create and manage agents and workflows",
        "permissions": [
            "chat", "agents:view", "agents:execute", "agents:create", "agents:edit",
            "tools:view", "tools:execute",
            "tools:filesystem:read", "tools:filesystem:write",
            "tools:shell:execute", "tools:database:read", "tools:database:write",
            "tools:rag:search",
            "workflows:view", "workflows:execute", "workflows:create", "workflows:edit",
            "knowledge:view", "knowledge:create",
            "memory:read", "memory:write",
            "documents:read", "documents:upload",
            "mcp:view", "mcp:execute",
            "rag:view", "audit:view", "settings:view",
        ],
        "color": "blue",
        "is_system": 1,
    },
    {
        "role_id": "operator",
        "name": "Operator",
        "description": "Run agents and workflows",
        "permissions": [
            "chat", "agents:view", "agents:execute",
            "tools:view", "tools:execute", "tools:filesystem:read",
            "tools:rag:search", "tools:database:read",
            "workflows:view", "workflows:execute",
            "knowledge:view", "memory:read",
            "documents:read", "rag:view",
        ],
        "color": "green",
        "is_system": 1,
    },
    {
        "role_id": "viewer",
        "name": "Read Only",
        "description": "View-only access",
        "permissions": [
            "chat", "agents:view", "tools:view",
            "workflows:view", "knowledge:view",
            "documents:read", "memory:read", "rag:view",
        ],
        "color": "gray",
        "is_system": 1,
    },
]


class RBACEngine:
    """
    Unified permission engine.

    Resolution order (first match wins):
      1. User has role '*' / 'super_admin' → allow everything
      2. DB role_permissions for the user's role_id
      3. YAML-based permissions (backward compat via PermissionManager)
      4. Explicit resource-level ACL (agent/tool/workflow table)
    """

    # ------------------------------------------------------------------ #
    # Seed                                                                  #
    # ------------------------------------------------------------------ #

    async def seed_system_roles(self) -> None:
<<<<<<< HEAD
        """Idempotently insert built-in roles and panel visibility defaults."""
        from ui.dashboard import _ROLE_PANELS, _ALL_PANELS

=======
        """Idempotently insert built-in roles."""
>>>>>>> origin/main
        async with get_connection() as db:
            for r in _SYSTEM_ROLES:
                try:
                    await db.execute(
                        """INSERT OR IGNORE INTO roles
                           (role_id, name, description, is_system, color)
                           VALUES (?, ?, ?, ?, ?)""",
                        (r["role_id"], r["name"], r["description"], r["is_system"], r["color"]),
                    )
                    role_id = r["role_id"]
                    for perm in r["permissions"]:
                        await db.execute(
                            "INSERT OR IGNORE INTO role_permissions (role_id, permission) VALUES (?, ?)",
                            (role_id, perm),
                        )
                except Exception as exc:
                    logger.warning(f"Role seed skipped {r['role_id']}: {exc}")
<<<<<<< HEAD

            # Seed panel_visibility defaults (INSERT OR IGNORE — never overwrite admin changes)
            for role_id, visible_set in _ROLE_PANELS.items():
                for panel_id in _ALL_PANELS:
                    is_vis = 1 if panel_id in visible_set else 0
                    try:
                        await db.execute(
                            """INSERT OR IGNORE INTO panel_visibility (role_id, panel_id, is_visible)
                               VALUES (?, ?, ?)""",
                            (role_id, panel_id, is_vis),
                        )
                    except Exception:
                        pass

=======
>>>>>>> origin/main
            await db.commit()
        logger.info("System roles seeded.")

    # ------------------------------------------------------------------ #
    # Role CRUD                                                             #
    # ------------------------------------------------------------------ #

    async def list_roles(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT role_id, name, description, is_system, color, parent_role, created_at FROM roles ORDER BY is_system DESC, name"
            )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["permissions"] = await self.get_role_permissions(d["role_id"])
            result.append(d)
        return result

    async def get_role(self, role_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM roles WHERE role_id = ?", (role_id,)
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        d["permissions"] = await self.get_role_permissions(role_id)
        return d

    async def create_role(
        self,
        name: str,
        description: str = "",
        permissions: list[str] | None = None,
        parent_role: str = "",
        color: str = "blue",
        created_by: int = 0,
    ) -> str:
        role_id = f"role_{uuid.uuid4().hex[:12]}"
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO roles (role_id, name, description, parent_role, color, created_by)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (role_id, name, description, parent_role, color, created_by or None),
            )
            for perm in (permissions or []):
                await db.execute(
                    "INSERT OR IGNORE INTO role_permissions (role_id, permission, granted_by) VALUES (?, ?, ?)",
                    (role_id, perm, created_by or None),
                )
            await db.commit()
        logger.info(f"Role created: {name} ({role_id})")
        return role_id

    async def update_role(
        self,
        role_id: str,
        name: str | None = None,
        description: str | None = None,
        permissions: list[str] | None = None,
        color: str | None = None,
        updated_by: int = 0,
    ) -> None:
        async with get_connection() as db:
            role = await db.execute("SELECT is_system FROM roles WHERE role_id = ?", (role_id,))
            row = await role.fetchone()
            if not row:
                raise ValueError(f"Role '{role_id}' not found")

            if name is not None:
                await db.execute(
                    "UPDATE roles SET name = ?, updated_at = datetime('now') WHERE role_id = ?",
                    (name, role_id),
                )
            if description is not None:
                await db.execute(
                    "UPDATE roles SET description = ?, updated_at = datetime('now') WHERE role_id = ?",
                    (description, role_id),
                )
            if color is not None:
                await db.execute(
                    "UPDATE roles SET color = ?, updated_at = datetime('now') WHERE role_id = ?",
                    (color, role_id),
                )
            if permissions is not None:
                await db.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
                for perm in permissions:
                    await db.execute(
                        "INSERT OR IGNORE INTO role_permissions (role_id, permission, granted_by) VALUES (?, ?, ?)",
                        (role_id, perm, updated_by or None),
                    )
            await db.commit()

    async def delete_role(self, role_id: str) -> None:
        async with get_connection() as db:
            row = await (await db.execute(
                "SELECT is_system FROM roles WHERE role_id = ?", (role_id,)
            )).fetchone()
            if row and row["is_system"]:
                raise ValueError("Cannot delete system roles")
            await db.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
            await db.execute("DELETE FROM user_roles WHERE role_id = ?", (role_id,))
            await db.execute("DELETE FROM roles WHERE role_id = ?", (role_id,))
            await db.commit()

    # ------------------------------------------------------------------ #
    # Permission resolution                                                 #
    # ------------------------------------------------------------------ #

    async def get_role_permissions(self, role_id: str) -> list[str]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT permission FROM role_permissions WHERE role_id = ?", (role_id,)
            )
            rows = await cur.fetchall()
        return [r["permission"] for r in rows]

    async def has_permission(self, role_id: str, permission: str) -> bool:
        perms = await self.get_role_permissions(role_id)
        if "*" in perms or "admin:*" in perms:
            return True
        if permission in perms:
            return True
        # Wildcard prefix: "agents:*" covers "agents:view", "agents:execute", etc.
        for p in perms:
            if p.endswith(":*") and permission.startswith(p[:-2] + ":"):
                return True
            if p.endswith("*") and permission.startswith(p[:-1]):
                return True
        # Fall back to YAML-based check for backward compat
        from auth.permissions import permission_manager
        return permission_manager.has_permission(role_id, permission)

    async def user_has_permission(self, user_id: int, role_id: str, permission: str) -> bool:
        """Check permission considering both role and user_roles table."""
        if await self.has_permission(role_id, permission):
            return True
        # Check custom role assignments
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT ur.role_id FROM user_roles ur
                   WHERE ur.user_id = ?
                   AND (ur.expires_at IS NULL OR ur.expires_at > datetime('now'))""",
                (user_id,),
            )
            rows = await cur.fetchall()
        for r in rows:
            if await self.has_permission(r["role_id"], permission):
                return True
        return False

    # ------------------------------------------------------------------ #
    # Resource-level ACLs                                                   #
    # ------------------------------------------------------------------ #

    async def check_agent_permission(
        self, user_id: int, agent_id: str, action: str
    ) -> bool:
        col_map = {
            "view": "can_view", "execute": "can_execute",
            "edit": "can_edit", "delete": "can_delete",
            "share": "can_share", "export": "can_export",
        }
        col = col_map.get(action, "can_view")
        async with get_connection() as db:
            cur = await db.execute(
                f"SELECT {col} FROM agent_permissions WHERE user_id = ? AND agent_id = ?",
                (user_id, agent_id),
            )
            row = await cur.fetchone()
        return bool(row and row[col])

    async def set_agent_permission(
        self,
        user_id: int,
        agent_id: str,
        can_view: bool = False,
        can_execute: bool = False,
        can_edit: bool = False,
        can_delete: bool = False,
        can_share: bool = False,
        can_export: bool = False,
        granted_by: int = 0,
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO agent_permissions
                       (user_id, agent_id, can_view, can_execute, can_edit, can_delete, can_share, can_export, granted_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, agent_id) DO UPDATE SET
                       can_view=excluded.can_view, can_execute=excluded.can_execute,
                       can_edit=excluded.can_edit, can_delete=excluded.can_delete,
                       can_share=excluded.can_share, can_export=excluded.can_export,
                       granted_by=excluded.granted_by""",
                (user_id, agent_id, int(can_view), int(can_execute), int(can_edit),
                 int(can_delete), int(can_share), int(can_export), granted_by or None),
            )
            await db.commit()

    async def set_tool_permission(
        self, user_id: int, tool_name: str,
        can_view: bool = False, can_execute: bool = False, is_admin: bool = False,
        granted_by: int = 0,
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO tool_permissions (user_id, tool_name, can_view, can_execute, is_admin, granted_by)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, tool_name) DO UPDATE SET
                       can_view=excluded.can_view, can_execute=excluded.can_execute,
                       is_admin=excluded.is_admin, granted_by=excluded.granted_by""",
                (user_id, tool_name, int(can_view), int(can_execute), int(is_admin), granted_by or None),
            )
            await db.commit()

    async def set_workflow_permission(
        self, user_id: int, workflow_id: str,
        can_view: bool = False, can_execute: bool = False,
        can_edit: bool = False, can_delete: bool = False, can_export: bool = False,
        granted_by: int = 0,
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO workflow_permissions
                       (user_id, workflow_id, can_view, can_execute, can_edit, can_delete, can_export, granted_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, workflow_id) DO UPDATE SET
                       can_view=excluded.can_view, can_execute=excluded.can_execute,
                       can_edit=excluded.can_edit, can_delete=excluded.can_delete,
                       can_export=excluded.can_export, granted_by=excluded.granted_by""",
                (user_id, workflow_id, int(can_view), int(can_execute), int(can_edit),
                 int(can_delete), int(can_export), granted_by or None),
            )
            await db.commit()

    async def get_user_agent_permissions(self, user_id: int) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM agent_permissions WHERE user_id = ?", (user_id,)
            )
            return [dict(r) for r in await cur.fetchall()]

    async def get_user_tool_permissions(self, user_id: int) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM tool_permissions WHERE user_id = ?", (user_id,)
            )
            return [dict(r) for r in await cur.fetchall()]

    async def get_all_agent_permissions(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT ap.*, u.username
                   FROM agent_permissions ap
                   JOIN users u ON u.id = ap.user_id
                   ORDER BY u.username, ap.agent_id"""
            )
            return [dict(r) for r in await cur.fetchall()]

    async def get_all_tool_permissions(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT tp.*, u.username
                   FROM tool_permissions tp
                   JOIN users u ON u.id = tp.user_id
                   ORDER BY u.username, tp.tool_name"""
            )
            return [dict(r) for r in await cur.fetchall()]

    # ------------------------------------------------------------------ #
    # Panel visibility                                                       #
    # ------------------------------------------------------------------ #

    async def get_visible_panels(self, role_id: str) -> list[str]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT panel_id FROM panel_visibility WHERE role_id = ? AND is_visible = 1",
                (role_id,),
            )
            rows = await cur.fetchall()
        if rows:
            return [r["panel_id"] for r in rows]
        # Default: show everything if no rules configured
        return [
            "dashboard", "chat", "workflows", "agents", "mcp",
            "memory", "knowledge", "rag", "documents", "audit", "settings",
        ]

    async def set_panel_visibility(
        self, role_id: str, panel_id: str, is_visible: bool
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO panel_visibility (role_id, panel_id, is_visible)
                   VALUES (?, ?, ?)
                   ON CONFLICT(role_id, panel_id) DO UPDATE SET is_visible=excluded.is_visible""",
                (role_id, panel_id, int(is_visible)),
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # Resource Quotas                                                        #
    # ------------------------------------------------------------------ #

    async def get_quota(self, user_id: int) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM resource_quotas WHERE user_id = ?", (user_id,)
            )
            row = await cur.fetchone()
        if row:
            return dict(row)
        # Return defaults if no quota row exists
        return {
            "user_id": user_id,
            "max_concurrent_sessions": 3,
            "max_agent_runs_daily": 100,
            "max_workflow_runs_daily": 50,
            "max_tool_calls_daily": 500,
            "max_requests_daily": 1000,
            "max_requests_monthly": 10000,
            "max_token_usage_daily": 100000,
            "max_storage_mb": 1024,
            "current_daily_requests": 0,
            "current_daily_tokens": 0,
        }

    async def upsert_quota(self, user_id: int, **limits) -> None:
        existing = await self.get_quota(user_id)
        async with get_connection() as db:
            if existing.get("id"):
                fields = {k: v for k, v in limits.items() if k in existing}
                if fields:
                    set_clause = ", ".join(f"{k} = ?" for k in fields)
                    await db.execute(
                        f"UPDATE resource_quotas SET {set_clause}, updated_at = datetime('now') WHERE user_id = ?",
                        list(fields.values()) + [user_id],
                    )
            else:
                await db.execute(
                    "INSERT INTO resource_quotas (user_id) VALUES (?)", (user_id,)
                )
                if limits:
                    fields = {k: v for k, v in limits.items()}
                    set_clause = ", ".join(f"{k} = ?" for k in fields)
                    await db.execute(
                        f"UPDATE resource_quotas SET {set_clause}, updated_at = datetime('now') WHERE user_id = ?",
                        list(fields.values()) + [user_id],
                    )
            await db.commit()

    async def check_and_increment_request(self, user_id: int) -> tuple[bool, str]:
        """Returns (allowed, reason). Increments counter if allowed."""
        quota = await self.get_quota(user_id)
        # Reset daily counter if date changed
        from datetime import date
        if quota.get("quota_reset_date", "") != str(date.today()):
            async with get_connection() as db:
                await db.execute(
                    """UPDATE resource_quotas
                       SET current_daily_requests = 0, current_daily_tokens = 0,
                           quota_reset_date = date('now'), updated_at = datetime('now')
                       WHERE user_id = ?""",
                    (user_id,),
                )
                await db.commit()
            quota["current_daily_requests"] = 0

        if quota["current_daily_requests"] >= quota["max_requests_daily"]:
            return False, "Daily request quota exceeded"

        async with get_connection() as db:
            await db.execute(
                """UPDATE resource_quotas
                   SET current_daily_requests = current_daily_requests + 1,
                       updated_at = datetime('now')
                   WHERE user_id = ?""",
                (user_id,),
            )
            await db.commit()
        return True, ""

    async def list_all_quotas(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT rq.*, u.username, u.email
                   FROM resource_quotas rq
                   JOIN users u ON u.id = rq.user_id
                   ORDER BY u.username"""
            )
            return [dict(r) for r in await cur.fetchall()]


rbac_engine = RBACEngine()
