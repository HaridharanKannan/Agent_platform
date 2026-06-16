"""
Enterprise Admin Panel
=======================
Full user management, RBAC, API keys, sessions, quotas, and audit log.
Accessible only to super_admin and admin roles.
"""

from __future__ import annotations

<<<<<<< HEAD
import asyncio
=======
>>>>>>> origin/main
import json
from datetime import datetime

from nicegui import ui, app

<<<<<<< HEAD

# ── Contextual help helper ────────────────────────────────────────────────────

def _help(title: str, steps: list[str], tips: list[str] | None = None) -> None:
    """Collapsible guide card — starts collapsed so it doesn't crowd the UI."""
    _open = [False]
    with ui.element("div").style(
        "background:#0d1117;border:1px solid #21262d;border-radius:8px;"
        "margin-bottom:10px;overflow:hidden;cursor:pointer;"
    ) as _card:
        with ui.row().classes("items-center gap-2").style("padding:7px 12px;") as _hdr:
            ui.icon("help_outline", size="0.85rem").style("color:#3b82f6;flex-shrink:0;")
            ui.label(f"Guide: {title}").style(
                "font-size:.72rem;font-weight:600;color:#60a5fa;flex:1;"
            )
            _chev = ui.label("▶").style("font-size:.6rem;color:#3b82f6;")
        with ui.element("div").style(
            "padding:6px 14px 12px 36px;"
        ) as _body:
            for i, step in enumerate(steps, 1):
                with ui.row().classes("items-start gap-2").style("margin-bottom:4px;"):
                    ui.label(f"{i}.").style(
                        "font-size:.7rem;color:#3b82f6;font-weight:700;"
                        "flex-shrink:0;min-width:14px;margin-top:1px;"
                    )
                    ui.label(step).style(
                        "font-size:.7rem;color:#8b949e;line-height:1.55;"
                    )
            if tips:
                ui.element("div").style(
                    "height:1px;background:#21262d;margin:6px 0;"
                )
                for tip in tips:
                    with ui.row().classes("items-start gap-2").style("margin-bottom:3px;"):
                        ui.label("💡").style("font-size:.65rem;flex-shrink:0;margin-top:1px;")
                        ui.label(tip).style(
                            "font-size:.68rem;color:#6e7681;line-height:1.5;"
                        )
        _body.set_visibility(False)

        def _toggle(b=_body, c=_chev, s=_open):
            s[0] = not s[0]
            b.set_visibility(s[0])
            c.text = "▼" if s[0] else "▶"

        _hdr.on("click", _toggle)


=======
>>>>>>> origin/main
COLOR_MAP = {
    "red": "bg-red-100 text-red-800",
    "orange": "bg-orange-100 text-orange-800",
    "blue": "bg-blue-100 text-blue-800",
    "green": "bg-green-100 text-green-800",
    "gray": "bg-gray-100 text-gray-700",
    "purple": "bg-purple-100 text-purple-800",
}

ROLE_COLORS = {
    "super_admin": "bg-red-100 text-red-800",
    "admin": "bg-orange-100 text-orange-800",
    "developer": "bg-blue-100 text-blue-800",
    "operator": "bg-green-100 text-green-800",
    "viewer": "bg-gray-100 text-gray-700",
}

STATUS_COLORS = {
    "success": "text-green-600",
    "failure": "text-red-600",
    "denied": "text-orange-600",
    "error": "text-red-700",
}

ALL_PERMISSIONS_GROUPED = {
    "Platform": ["chat", "settings:view", "settings:admin"],
    "Agents": ["agents:view", "agents:execute", "agents:create", "agents:edit", "agents:delete"],
    "Tools": ["tools:view", "tools:execute", "tools:admin",
              "tools:filesystem:read", "tools:filesystem:write", "tools:filesystem:delete",
              "tools:shell:execute", "tools:database:read", "tools:database:write",
              "tools:rag:search", "tools:rag:admin"],
    "Workflows": ["workflows:view", "workflows:execute", "workflows:create", "workflows:edit", "workflows:delete"],
    "Knowledge & Memory": ["knowledge:view", "knowledge:create", "knowledge:delete",
                           "memory:read", "memory:write", "memory:admin"],
    "Documents": ["documents:read", "documents:upload", "documents:delete"],
    "MCP": ["mcp:view", "mcp:execute", "mcp:admin"],
    "RAG": ["rag:view", "rag:admin"],
    "Administration": ["audit:view", "audit:export",
                       "users:view", "users:create", "users:edit", "users:delete",
                       "roles:view", "roles:create", "roles:edit", "roles:delete",
                       "apikeys:manage", "sessions:view", "sessions:revoke",
                       "quotas:view", "quotas:manage", "admin:*"],
}


def _role_chip(role: str):
    css = ROLE_COLORS.get(role, "bg-gray-100 text-gray-700")
    ui.badge(role.replace("_", " ").title()).classes(f"text-xs px-2 py-0.5 rounded-full {css}")


def _status_dot(is_active: int | bool):
    color = "bg-green-400" if is_active else "bg-gray-300"
    ui.element("span").classes(f"inline-block w-2 h-2 rounded-full {color}")


# ── Page guard ────────────────────────────────────────────────────────

def _require_admin_role() -> bool:
    role = app.storage.user.get("role", "")
    if role not in ("admin", "super_admin"):
        ui.navigate.to("/")
        return False
    return True


def _is_super_admin() -> bool:
    return app.storage.user.get("role") == "super_admin"


# ── Shared notify helpers ─────────────────────────────────────────────

def _ok(msg: str):
    ui.notify(msg, type="positive", position="top-right")


def _err(msg: str):
    ui.notify(msg, type="negative", position="top-right")


# ══════════════════════════════════════════════════════════════════════
# OVERVIEW DASHBOARD
# ══════════════════════════════════════════════════════════════════════

async def _render_overview():
    from auth.rbac import rbac_engine
    from audit.audit_logger import audit_logger
    from database.init_db import get_connection

    with ui.column().classes("w-full gap-4"):
        ui.label("Admin Overview").classes("text-xl font-bold text-gray-700")

        # Metric cards row
        async with get_connection() as db:
            total_users = (await (await db.execute("SELECT COUNT(*) as c FROM users")).fetchone())["c"]
            active_users = (await (await db.execute("SELECT COUNT(*) as c FROM users WHERE is_active=1")).fetchone())["c"]
            locked_users = (await (await db.execute(
                "SELECT COUNT(*) as c FROM users WHERE locked_until > datetime('now')"
            )).fetchone())["c"]
            active_sessions = (await (await db.execute(
                "SELECT COUNT(*) as c FROM sessions WHERE is_active=1 AND expires_at>datetime('now')"
            )).fetchone())["c"]
            active_keys = (await (await db.execute(
                "SELECT COUNT(*) as c FROM api_keys WHERE is_active=1"
            )).fetchone())["c"]
            failed_24h = (await (await db.execute(
                "SELECT COUNT(*) as c FROM login_attempts WHERE success=0 AND attempted_at>=datetime('now','-1 day')"
            )).fetchone())["c"]
            new_7d = (await (await db.execute(
                "SELECT COUNT(*) as c FROM users WHERE created_at>=datetime('now','-7 days')"
            )).fetchone())["c"]

        audit_total = await audit_logger.count_logs()

        def _card(title, value, icon, bg, text_color):
            with ui.card().classes(f"flex-1 min-w-36 {bg} border-0 rounded-xl"):
                with ui.row().classes("items-center gap-3 p-1"):
                    ui.icon(icon, size="2rem").classes(text_color)
                    with ui.column().classes("gap-0"):
                        ui.label(str(value)).classes("text-2xl font-bold text-gray-800")
                        ui.label(title).classes("text-xs text-gray-500")

        with ui.row().classes("w-full gap-3 flex-wrap"):
            _card("Total Users", total_users, "people", "bg-blue-50", "text-blue-600")
            _card("Active Users", active_users, "person", "bg-green-50", "text-green-600")
            _card("Locked Accounts", locked_users, "lock", "bg-red-50", "text-red-600")
            _card("Active Sessions", active_sessions, "devices", "bg-indigo-50", "text-indigo-600")
            _card("API Keys", active_keys, "key", "bg-yellow-50", "text-yellow-600")
            _card("Failed Logins (24h)", failed_24h, "warning", "bg-orange-50", "text-orange-600")
            _card("New Users (7d)", new_7d, "person_add", "bg-purple-50", "text-purple-600")
            _card("Audit Events", audit_total, "fact_check", "bg-gray-50", "text-gray-600")

        # Role distribution
        with ui.card().classes("w-full rounded-xl"):
            ui.label("Role Distribution").classes("text-sm font-semibold text-gray-600 mb-2")
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT role, COUNT(*) as cnt FROM users GROUP BY role ORDER BY cnt DESC"
                )
                dist = [dict(r) for r in await cur.fetchall()]
            with ui.row().classes("gap-3 flex-wrap"):
                for d in dist:
                    css = ROLE_COLORS.get(d["role"], "bg-gray-100 text-gray-700")
                    ui.badge(f"{d['role']}: {d['cnt']}").classes(f"text-sm px-3 py-1 rounded-full {css}")

        # Recent audit events
        with ui.card().classes("w-full rounded-xl"):
            ui.label("Recent Security Events").classes("text-sm font-semibold text-gray-600 mb-2")
            logs = await audit_logger.get_logs(limit=8)
            cols = [
                {"name": "ts", "label": "Time", "field": "timestamp", "sortable": True},
                {"name": "user", "label": "User", "field": "username"},
                {"name": "action", "label": "Action", "field": "action_type"},
                {"name": "res", "label": "Result", "field": "result"},
                {"name": "ip", "label": "IP", "field": "ip_address"},
            ]
            rows = [
                {
                    "timestamp": l["timestamp"][:19],
                    "username": l["username"],
                    "action_type": l["action_type"],
                    "result": l["result"],
                    "ip_address": l.get("ip_address") or "—",
                }
                for l in logs
            ]
            ui.table(columns=cols, rows=rows, row_key="timestamp").classes("w-full text-xs")


# ══════════════════════════════════════════════════════════════════════
# USER MANAGEMENT
# ══════════════════════════════════════════════════════════════════════

async def _render_users():
    from auth.auth import auth_manager
    from auth.rbac import rbac_engine
    from database.init_db import get_connection

<<<<<<< HEAD
    _help("User Management", [
        "Create new user accounts and assign roles that control what each user can access.",
        "Roles are pre-defined permission sets — 'admin' can do everything, 'viewer' can only read.",
        "Click a user row to edit their details, reset password, or change their role.",
        "Disable an account instead of deleting it — the user's history and data are preserved.",
    ], tips=[
        "Create a test user to verify permission settings before rolling out to real users.",
    ])

=======
>>>>>>> origin/main
    # ── State ──
    search_val = {"v": ""}
    role_filter = {"v": ""}
    status_filter = {"v": ""}
    selected_ids: set[int] = set()
    table_container = ui.column().classes("w-full")

    async def _load_users():
        conditions, params = [], []
        if search_val["v"]:
            conditions.append("(username LIKE ? OR email LIKE ? OR full_name LIKE ?)")
            params += [f"%{search_val['v']}%"] * 3
        if role_filter["v"]:
            conditions.append("role = ?")
            params.append(role_filter["v"])
        if status_filter["v"] == "active":
            conditions.append("is_active = 1")
        elif status_filter["v"] == "inactive":
            conditions.append("is_active = 0")
        elif status_filter["v"] == "locked":
            conditions.append("locked_until > datetime('now')")

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        async with get_connection() as db:
            cur = await db.execute(
                f"""SELECT u.id, u.username, u.email, u.full_name, u.department,
                           u.role, u.is_active, u.created_at, u.last_login,
                           u.locked_until, u.failed_attempts,
                           u.external_user_id, u.mcp_api_key,
                           (SELECT COUNT(*) FROM api_keys ak WHERE ak.user_id=u.id AND ak.is_active=1) as api_key_count,
                           (SELECT COUNT(*) FROM sessions s WHERE s.user_id=u.id AND s.is_active=1) as active_sessions
                    FROM users u {where}
                    ORDER BY u.created_at DESC LIMIT 200""",
                params,
            )
            return [dict(r) for r in await cur.fetchall()]

    async def _refresh():
        table_container.clear()
        users = await _load_users()
        with table_container:
            _build_user_table(users)

    def _build_user_table(users: list[dict]):
        if not users:
            ui.label("No users found.").classes("text-gray-400 text-sm p-4")
            return

        _ROLE_COLORS = {
            "super_admin": "bg-red-100 text-red-800",
            "admin":       "bg-orange-100 text-orange-800",
            "developer":   "bg-blue-100 text-blue-800",
            "operator":    "bg-green-100 text-green-800",
            "viewer":      "bg-gray-100 text-gray-700",
        }

        # Header row
        with ui.row().classes("w-full items-center rounded px-3 py-2 gap-2").style(
            "background:#111827;font-size:.65rem;font-weight:700;color:#475569;"
            "letter-spacing:.06em;text-transform:uppercase;"
        ):
            ui.label("ID").classes("w-8 shrink-0")
            ui.label("Username").classes("w-28 shrink-0")
            ui.label("Email").classes("w-48 shrink-0")
            ui.label("Full Name").classes("w-32 shrink-0")
            ui.label("Role").classes("w-24 shrink-0")
            ui.label("MCP User").classes("w-28 shrink-0")
            ui.label("MCP Key").classes("w-16 shrink-0 text-center")
            ui.label("Status").classes("w-16 shrink-0 text-center")
            ui.label("Sessions").classes("w-16 shrink-0 text-center")
            ui.label("Created").classes("w-24 shrink-0")
            ui.label("Last Login").classes("w-32 shrink-0")
            ui.label("Actions").classes("w-24 shrink-0 text-right")

        for u in users:
            mcp_uid  = u.get("external_user_id") or u["username"]
            has_key  = bool(u.get("mcp_api_key"))
            is_active = bool(u.get("is_active", 1))
            locked   = bool(u.get("locked_until") and
                            u["locked_until"] > datetime.utcnow().isoformat())
            role     = u.get("role", "viewer")
            role_css = _ROLE_COLORS.get(role, "bg-gray-100 text-gray-700")

            with ui.row().classes("w-full items-center px-3 py-2 rounded gap-2").style(
                "border-bottom:1px solid #1e293b;transition:background .15s;"
            ).on("mouseenter", lambda e: None).on("mouseleave", lambda e: None):
                ui.label(str(u["id"])).classes("w-8 shrink-0 text-gray-400 text-xs")
                ui.label(u["username"]).classes("w-28 shrink-0 font-medium text-sm truncate")
                ui.label(u.get("email") or "").classes("w-48 shrink-0 text-xs text-gray-500 truncate")
                ui.label(u.get("full_name") or "—").classes("w-32 shrink-0 text-xs text-gray-500 truncate")
                ui.badge(role).classes(f"w-24 shrink-0 text-xs px-2 py-0.5 rounded-full {role_css}")
                ui.label(mcp_uid).classes("w-28 shrink-0 font-mono text-xs text-gray-600 truncate")
                ui.icon(
                    "vpn_key" if has_key else "key_off",
                    color="green" if has_key else "gray", size="1rem",
                ).classes("w-16 shrink-0 text-center")
                ui.icon(
                    "check_circle" if is_active else "cancel",
                    color="green" if is_active else "red", size="1rem",
                ).classes("w-16 shrink-0 text-center")
                ui.label(str(u.get("active_sessions", 0))).classes("w-16 shrink-0 text-xs text-center")
                ui.label((u.get("created_at") or "")[:10]).classes("w-24 shrink-0 text-xs text-gray-400")
                ui.label((u.get("last_login") or "Never")[:16]).classes("w-32 shrink-0 text-xs text-gray-400")
                with ui.row().classes("w-24 shrink-0 justify-end gap-1"):
                    ui.button(icon="edit", on_click=lambda _u=u: _open_edit_dialog(_u)).props(
                        "dense flat color=blue size=sm"
                    ).tooltip("Edit user")
                    ui.button(icon="lock_reset", on_click=lambda _u=u: _open_reset_dialog(_u["id"])).props(
                        "dense flat color=orange size=sm"
                    ).tooltip("Reset password")
                    ui.button(icon="delete", on_click=lambda _u=u: _confirm_delete(_u["id"], _u["username"])).props(
                        "dense flat color=red size=sm"
                    ).tooltip("Delete user")

    def _open_create_dialog():
        with ui.dialog() as dlg, ui.card().classes("w-[480px] gap-3"):
            ui.label("Create User").classes("text-lg font-bold")
            username_in = ui.input("Username *").classes("w-full")
            password_in = ui.input("Password *", password=True).classes("w-full")
            confirm_in  = ui.input("Confirm Password *", password=True).classes("w-full")
            email_in    = ui.input("Email *").classes("w-full")
            fullname_in = ui.input("Full Name").classes("w-full")
            dept_in     = ui.input("Department").classes("w-full")
            desig_in    = ui.input("Designation").classes("w-full")
            role_sel    = ui.select(
                ["super_admin", "admin", "developer", "analyst", "operator", "viewer"],
                value="viewer", label="Role"
            ).classes("w-full")
            active_toggle = ui.switch("Active", value=True)
            msg_label = ui.label("").classes("text-red-500 text-xs")

            async def _do_create():
                if password_in.value != confirm_in.value:
                    msg_label.text = "Passwords do not match"
                    return
                from auth.password_policy import validate_password
                ok, errs = validate_password(password_in.value)
                if not ok:
                    msg_label.text = " | ".join(errs)
                    return
                try:
                    from auth.auth import auth_manager
                    user = await auth_manager.create_user(
                        username=username_in.value.strip(),
                        email=email_in.value.strip(),
                        password=password_in.value,
                        role=role_sel.value,
                    )
                    from database.init_db import get_connection
                    async with get_connection() as db:
                        await db.execute(
                            "UPDATE users SET full_name=?, department=?, designation=?, is_active=? WHERE id=?",
                            (fullname_in.value, dept_in.value, desig_in.value,
                             int(active_toggle.value), user["id"]),
                        )
                        await db.commit()
                    from auth.rbac import rbac_engine
                    await rbac_engine.upsert_quota(user["id"])
                    dlg.close()
                    _ok(f"User '{username_in.value}' created")
                    await _refresh()
                except Exception as exc:
                    msg_label.text = str(exc)

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Create", on_click=_do_create).classes("bg-blue-600 text-white")
        dlg.open()

    def _open_edit_dialog(user: dict):
        with ui.dialog() as dlg, ui.card().classes("w-[520px] gap-3"):
            ui.label(f"Edit: {user['username']}").classes("text-lg font-bold")
            email_in    = ui.input("Email", value=user.get("email", "")).classes("w-full")
            fullname_in = ui.input("Full Name", value=user.get("full_name") or "").classes("w-full")
            _base_roles = ["super_admin", "admin", "developer", "analyst", "operator", "viewer"]
            _cur_role   = user.get("role", "viewer") or "viewer"
            _role_opts  = _base_roles if _cur_role in _base_roles else _base_roles + [_cur_role]
            role_sel    = ui.select(
                _role_opts, value=_cur_role, label="Role"
            ).classes("w-full")
            active_tog  = ui.switch("Active", value=bool(user.get("is_active", 1)))

            ui.separator().classes("my-1")
            ui.label("MCP Credentials").classes("text-sm font-semibold text-gray-600")
            ui.label("Sent as x-user-id / x-api-key on every MCP call.").classes("text-xs text-gray-400")
            mcp_uid_in = ui.input(
                "MCP User ID", value=user.get("external_user_id") or "",
                placeholder="leave blank to use username"
            ).classes("w-full")
            mcp_key_in = ui.input(
                "MCP API Key", value=user.get("mcp_api_key") or "",
                password=True, password_toggle_button=True,
            ).classes("w-full")

            async def _do_save():
                from database.init_db import get_connection
                from auth.auth import auth_manager
                async with get_connection() as db:
                    await db.execute(
                        "UPDATE users SET email=?, full_name=?, role=?, is_active=?, "
                        "external_user_id=?, mcp_api_key=?, updated_at=datetime('now') WHERE id=?",
                        (email_in.value, fullname_in.value, role_sel.value,
                         int(active_tog.value),
                         mcp_uid_in.value.strip(), mcp_key_in.value.strip(),
                         user["id"]),
                    )
                    await db.commit()
                # Refresh session storage if admin edited their own record
                if user["id"] == app.storage.user.get("user_id", 0):
                    app.storage.user["mcp_user_id"] = mcp_uid_in.value.strip() or user["username"]
                    app.storage.user["mcp_api_key"]  = mcp_key_in.value.strip()
                dlg.close()
                _ok("User updated")
                await _refresh()

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Save", on_click=_do_save).classes("bg-blue-600 text-white")
        dlg.open()

    def _open_reset_dialog(user_id: int):
        with ui.dialog() as dlg, ui.card().classes("w-96 gap-3"):
            ui.label("Reset Password").classes("text-lg font-bold")
            pw_in  = ui.input("New Password", password=True).classes("w-full")
            cpw_in = ui.input("Confirm", password=True).classes("w-full")
            msg    = ui.label("").classes("text-red-500 text-xs")

            async def _do_reset():
                if pw_in.value != cpw_in.value:
                    msg.text = "Passwords do not match"
                    return
                from auth.password_policy import validate_password
                ok, errs = validate_password(pw_in.value)
                if not ok:
                    msg.text = " | ".join(errs)
                    return
                from auth.auth import auth_manager
                await auth_manager.change_password(user_id, pw_in.value)
                dlg.close()
                _ok("Password reset")

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Reset", on_click=_do_reset).classes("bg-orange-500 text-white")
        dlg.open()

    def _confirm_delete(user_id: int, username: str):
        caller_id = app.storage.user.get("user_id", 0)
        if user_id == caller_id:
            _err("Cannot delete your own account")
            return
        with ui.dialog() as dlg, ui.card().classes("w-80 gap-3"):
            ui.label(f"Delete '{username}'?").classes("text-lg font-bold text-red-600")
            ui.label("This action cannot be undone.").classes("text-sm text-gray-500")

            async def _do_delete():
                from auth.auth import auth_manager
                await auth_manager.delete_user(user_id)
                dlg.close()
                _ok(f"User '{username}' deleted")
                await _refresh()

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Delete", on_click=_do_delete).classes("bg-red-600 text-white")
        dlg.open()

    # ── Toolbar ──
    with ui.row().classes("w-full items-center gap-3 mb-3 flex-wrap"):
        ui.label("User Management").classes("text-xl font-bold text-gray-700 mr-auto")
        search = ui.input(placeholder="Search username / email…", on_change=lambda e: search_val.update({"v": e.value}))
        search.on("keydown.enter", lambda: ui.timer(0.1, _refresh, once=True))
        search.classes("w-56")
        role_dd = ui.select(
            {"": "All Roles", "super_admin": "Super Admin", "admin": "Admin",
             "developer": "Developer", "operator": "Operator", "viewer": "Viewer"},
            value="", on_change=lambda e: (role_filter.update({"v": e.value}), ui.timer(0.1, _refresh, once=True))
        ).classes("w-36")
        status_dd = ui.select(
            {"": "All", "active": "Active", "inactive": "Inactive", "locked": "Locked"},
            value="", on_change=lambda e: (status_filter.update({"v": e.value}), ui.timer(0.1, _refresh, once=True))
        ).classes("w-32")
        ui.button("Refresh", icon="refresh", on_click=_refresh).props("flat")
        ui.button("Create User", icon="person_add", on_click=_open_create_dialog).classes("bg-blue-600 text-white")

    await _refresh()


# ══════════════════════════════════════════════════════════════════════
# ROLES & PERMISSIONS
# ══════════════════════════════════════════════════════════════════════

async def _render_roles():
    from auth.rbac import rbac_engine

    container = ui.column().classes("w-full gap-4")

    async def _refresh():
        container.clear()
        roles = await rbac_engine.list_roles()
        with container:
            await _build_roles_view(roles)

    async def _build_roles_view(roles: list[dict]):
        with ui.row().classes("w-full items-center mb-3"):
            ui.label("Roles & Permissions").classes("text-xl font-bold text-gray-700 mr-auto")
            if _is_super_admin():
                ui.button("New Role", icon="add", on_click=_open_create_role).classes("bg-blue-600 text-white")

        for role in roles:
            color = COLOR_MAP.get(role.get("color", "blue"), "bg-blue-100 text-blue-800")
            with ui.expansion(role["name"], icon="shield").classes("w-full border rounded-lg") as exp:
                with ui.row().classes("items-center gap-2 mb-2"):
                    ui.badge(role["role_id"]).classes(f"text-xs {color} px-2 py-0.5 rounded")
                    if role.get("is_system"):
                        ui.badge("System").classes("text-xs bg-gray-200 text-gray-600 px-2 py-0.5 rounded")
                    ui.label(role.get("description", "")).classes("text-sm text-gray-500 ml-2")
                    ui.space()
                    if not role.get("is_system") and _is_super_admin():
                        ui.button(icon="edit", on_click=lambda r=role: _open_edit_role(r)).props("flat dense size=sm")
                        ui.button(icon="delete", on_click=lambda r=role: _confirm_delete_role(r)).props("flat dense size=sm color=red")

                # Permission chips
                perms = role.get("permissions", [])
                if "*" in perms:
                    ui.badge("ALL PERMISSIONS (*)").classes("bg-red-100 text-red-700 text-xs px-2")
                else:
                    for group, group_perms in ALL_PERMISSIONS_GROUPED.items():
                        granted = [p for p in group_perms if p in perms]
                        if not granted:
                            continue
                        with ui.row().classes("items-start gap-1 mb-1"):
                            ui.label(f"{group}:").classes("text-xs font-semibold text-gray-500 w-32 shrink-0")
                            with ui.row().classes("flex-wrap gap-1"):
                                for p in granted:
                                    ui.badge(p.split(":")[-1]).classes(
                                        "text-xs bg-green-100 text-green-700 px-1.5 py-0.5 rounded"
                                    )

    def _open_create_role():
        selected_perms: set[str] = set()
        with ui.dialog() as dlg, ui.card().classes("w-[600px] max-h-[80vh] overflow-y-auto gap-3"):
            ui.label("Create Custom Role").classes("text-lg font-bold")
            name_in = ui.input("Role Name *").classes("w-full")
            desc_in = ui.input("Description").classes("w-full")
            color_in = ui.select(
                {"blue": "Blue", "green": "Green", "orange": "Orange",
                 "purple": "Purple", "gray": "Gray"}, value="blue", label="Color"
            ).classes("w-full")

            ui.label("Permissions").classes("text-sm font-semibold text-gray-600 mt-2")
            for group, perms in ALL_PERMISSIONS_GROUPED.items():
                with ui.expansion(group).classes("w-full border rounded"):
                    with ui.grid(columns=2).classes("w-full gap-1"):
                        for p in perms:
                            chk = ui.checkbox(p, value=False)
                            chk.on("update:model-value", lambda v, perm=p: (
                                selected_perms.add(perm) if v else selected_perms.discard(perm)
                            ))

            msg = ui.label("").classes("text-red-500 text-xs")

            async def _do_create():
                if not name_in.value.strip():
                    msg.text = "Name is required"
                    return
                try:
                    from auth.rbac import rbac_engine
                    await rbac_engine.create_role(
                        name=name_in.value.strip(),
                        description=desc_in.value,
                        permissions=list(selected_perms),
                        color=color_in.value,
                        created_by=app.storage.user.get("user_id", 0),
                    )
                    dlg.close()
                    _ok(f"Role '{name_in.value}' created")
                    await _refresh()
                except Exception as exc:
                    msg.text = str(exc)

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Create", on_click=_do_create).classes("bg-blue-600 text-white")
        dlg.open()

    def _open_edit_role(role: dict):
        selected_perms: set[str] = set(role.get("permissions", []))
        with ui.dialog() as dlg, ui.card().classes("w-[600px] max-h-[80vh] overflow-y-auto gap-3"):
            ui.label(f"Edit Role: {role['name']}").classes("text-lg font-bold")
            desc_in = ui.input("Description", value=role.get("description", "")).classes("w-full")

            ui.label("Permissions").classes("text-sm font-semibold mt-2")
            for group, perms in ALL_PERMISSIONS_GROUPED.items():
                with ui.expansion(group).classes("w-full border rounded"):
                    with ui.grid(columns=2).classes("w-full gap-1"):
                        for p in perms:
                            chk = ui.checkbox(p, value=(p in selected_perms))
                            chk.on("update:model-value", lambda v, perm=p: (
                                selected_perms.add(perm) if v else selected_perms.discard(perm)
                            ))

            async def _do_save():
                from auth.rbac import rbac_engine
                await rbac_engine.update_role(
                    role_id=role["role_id"],
                    description=desc_in.value,
                    permissions=list(selected_perms),
                    updated_by=app.storage.user.get("user_id", 0),
                )
                dlg.close()
                _ok("Role updated")
                await _refresh()

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Save", on_click=_do_save).classes("bg-blue-600 text-white")
        dlg.open()

    def _confirm_delete_role(role: dict):
        with ui.dialog() as dlg, ui.card().classes("w-80 gap-3"):
            ui.label(f"Delete role '{role['name']}'?").classes("text-lg font-bold text-red-600")
            ui.label("All users with this role will lose it.").classes("text-sm text-gray-500")

            async def _do_del():
                from auth.rbac import rbac_engine
                try:
                    await rbac_engine.delete_role(role["role_id"])
                    dlg.close()
                    _ok("Role deleted")
                    await _refresh()
                except ValueError as exc:
                    dlg.close()
                    _err(str(exc))

            with ui.row().classes("justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Delete", on_click=_do_del).classes("bg-red-600 text-white")
        dlg.open()

    await _refresh()


# ══════════════════════════════════════════════════════════════════════
# API KEY MANAGEMENT
# ══════════════════════════════════════════════════════════════════════

async def _render_api_keys():
    from auth.api_key_manager import api_key_manager

<<<<<<< HEAD
    _help("API Keys", [
        "Issue API keys for programmatic access to the platform (CI/CD, integrations, scripts).",
        "Each key is scoped to specific permissions — issue read-only keys for monitoring tools.",
        "Rotate keys regularly — click 'Rotate' to issue a new key and immediately invalidate the old one.",
        "Revoke a key immediately if you suspect it has been compromised.",
    ], tips=[
        "Never embed API keys in source code — use environment variables or a secrets manager.",
    ])

=======
>>>>>>> origin/main
    container = ui.column().classes("w-full")

    async def _refresh():
        container.clear()
        keys = await api_key_manager.list_all_keys()
        with container:
            _build_keys_table(keys)

    def _build_keys_table(keys: list[dict]):
        with ui.row().classes("w-full items-center mb-3"):
            ui.label("API Key Management").classes("text-xl font-bold text-gray-700 mr-auto")
            ui.button("Issue New Key", icon="add", on_click=_open_create_key_dialog).classes("bg-blue-600 text-white")

        if not keys:
            ui.label("No API keys found.").classes("text-gray-400 text-sm p-4")
            return

        cols = [
            {"name": "user",    "label": "Owner",    "field": "username",  "sortable": True},
            {"name": "name",    "label": "Name",     "field": "name",      "sortable": True},
            {"name": "prefix",  "label": "Prefix",   "field": "key_prefix"},
            {"name": "scopes",  "label": "Scopes",   "field": "scopes"},
            {"name": "status",  "label": "Status",   "field": "is_active", "sortable": True},
            {"name": "used",    "label": "Last Used", "field": "last_used"},
            {"name": "count",   "label": "Uses",     "field": "usage_count","sortable": True},
            {"name": "expires", "label": "Expires",  "field": "expires_at"},
            {"name": "created", "label": "Created",  "field": "created_at","sortable": True},
            {"name": "actions", "label": "Actions",  "field": "key_id"},
        ]
        rows = [
            {
                "key_id":      k["key_id"],
                "username":    k.get("username", "?"),
                "name":        k["name"],
                "key_prefix":  k["key_prefix"],
                "scopes":      ", ".join(k.get("scopes", [])),
                "is_active":   k["is_active"],
                "last_used":   (k.get("last_used") or "Never")[:16],
                "usage_count": k.get("usage_count", 0),
                "expires_at":  (k.get("expires_at") or "Never")[:10],
                "created_at":  (k.get("created_at") or "")[:10],
            }
            for k in keys
        ]
        tbl = ui.table(columns=cols, rows=rows, row_key="key_id").classes("w-full text-xs")
        tbl.add_slot("body-cell-status", """
            <q-td :props="props">
              <q-badge :label="props.value ? 'Active' : 'Revoked'"
                       :color="props.value ? 'positive' : 'grey'" />
            </q-td>
        """)
        tbl.add_slot("body-cell-actions", """
            <q-td :props="props">
              <q-btn v-if="props.row.is_active" dense flat icon="rotate_right"
                     size="xs" color="blue" @click="$emit('rotate', props.row)" />
              <q-btn v-if="props.row.is_active" dense flat icon="block"
                     size="xs" color="red" @click="$emit('revoke', props.row)" />
            </q-td>
        """)
        tbl.on("revoke", lambda e: ui.timer(0, lambda: _do_revoke(e.args["key_id"]), once=True))
        tbl.on("rotate", lambda e: ui.timer(0, lambda: _do_rotate(e.args["key_id"]), once=True))

    async def _do_revoke(key_id: str):
        from auth.api_key_manager import api_key_manager
        await api_key_manager.revoke_key(key_id)
        _ok("Key revoked")
        await _refresh()

    async def _do_rotate(key_id: str):
        from auth.api_key_manager import api_key_manager
        result = await api_key_manager.rotate_key(key_id)
        _show_new_key(result)
        await _refresh()

    def _show_new_key(key_info: dict):
        with ui.dialog() as dlg, ui.card().classes("w-[480px] gap-3"):
            ui.label("New API Key — Copy Now!").classes("text-lg font-bold text-green-700")
            ui.label("This key will NOT be shown again.").classes("text-sm text-red-500")
            key_display = ui.textarea(value=key_info["plain_key"]).classes("w-full font-mono text-xs")
            key_display.props("readonly rows=3")
            with ui.row().classes("justify-end mt-2"):
                ui.button("Close", on_click=dlg.close).classes("bg-blue-600 text-white")
        dlg.open()

    def _open_create_key_dialog():
        with ui.dialog() as dlg, ui.card().classes("w-[420px] gap-3"):
            ui.label("Issue API Key").classes("text-lg font-bold")
            name_in = ui.input("Key Name *").classes("w-full")
            scopes_in = ui.select(
                {"read": "Read Only", "agent:execute": "Agent Execute",
                 "workflow:run": "Workflow Run", "tool:execute": "Tool Execute",
                 "admin": "Admin (Super Admin only)"},
                multiple=True, label="Scopes", value=["read"],
            ).classes("w-full")
            expires_in = ui.number("Expires In (days, 0=never)", value=90, min=0).classes("w-full")
            rate_in    = ui.number("Rate Limit (req/hour)", value=1000, min=1).classes("w-full")

            async def _do_create():
                if not name_in.value.strip():
                    _err("Name required")
                    return
                from auth.api_key_manager import api_key_manager
                uid = app.storage.user.get("user_id", 0)
                expires = int(expires_in.value) if expires_in.value else None
                result = await api_key_manager.create_key(
                    user_id=uid,
                    name=name_in.value,
                    scopes=scopes_in.value or ["read"],
                    expires_days=expires if expires else None,
                    rate_limit=int(rate_in.value),
                )
                dlg.close()
                _show_new_key(result)
                await _refresh()

            with ui.row().classes("justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Create", on_click=_do_create).classes("bg-blue-600 text-white")
        dlg.open()

    await _refresh()


# ══════════════════════════════════════════════════════════════════════
# SESSION MANAGEMENT
# ══════════════════════════════════════════════════════════════════════

async def _render_sessions():
    from sessions.session_manager import session_manager
    from database.init_db import get_connection

    container = ui.column().classes("w-full")

    async def _refresh():
        container.clear()
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT s.session_id, u.username, u.role, s.created_at,
                          s.last_seen, s.expires_at, s.is_active,
                          s.ip_address, s.user_agent
                   FROM sessions s
                   JOIN users u ON u.id = s.user_id
                   WHERE s.is_active = 1 AND s.expires_at > datetime('now')
                   ORDER BY s.last_seen DESC"""
            )
            sessions = [dict(r) for r in await cur.fetchall()]
        with container:
            _build_sessions_table(sessions)

    def _build_sessions_table(sessions: list[dict]):
        with ui.row().classes("w-full items-center mb-3"):
            ui.label("Active Sessions").classes("text-xl font-bold text-gray-700 mr-auto")
            ui.button("Refresh", icon="refresh", on_click=_refresh).props("flat")
            ui.button("Revoke All", icon="logout", on_click=_revoke_all_confirm).classes("bg-red-600 text-white")

        if not sessions:
            ui.label("No active sessions.").classes("text-gray-400 text-sm p-4")
            return

        cols = [
            {"name": "user",     "label": "User",       "field": "username",   "sortable": True},
            {"name": "role",     "label": "Role",        "field": "role"},
            {"name": "login",    "label": "Login Time",  "field": "created_at", "sortable": True},
            {"name": "last",     "label": "Last Active", "field": "last_seen",  "sortable": True},
            {"name": "expires",  "label": "Expires",     "field": "expires_at"},
            {"name": "ip",       "label": "IP Address",  "field": "ip_address"},
            {"name": "browser",  "label": "Browser",     "field": "user_agent"},
            {"name": "actions",  "label": "Actions",     "field": "session_id"},
        ]
        rows = [
            {
                "session_id": s["session_id"],
                "username":   s["username"],
                "role":       s["role"],
                "created_at": s.get("created_at", "")[:16],
                "last_seen":  s.get("last_seen", "")[:16],
                "expires_at": s.get("expires_at", "")[:16],
                "ip_address": s.get("ip_address") or "—",
                "user_agent": (s.get("user_agent") or "—")[:40],
            }
            for s in sessions
        ]
        tbl = ui.table(columns=cols, rows=rows, row_key="session_id").classes("w-full text-xs")
        tbl.add_slot("body-cell-actions", """
            <q-td :props="props">
              <q-btn dense flat icon="logout" size="xs" color="red"
                     @click="$emit('revoke', props.row)" />
            </q-td>
        """)
        tbl.on("revoke", lambda e: ui.timer(0, lambda: _do_revoke(e.args["session_id"]), once=True))

    async def _do_revoke(session_id: str):
        from sessions.session_manager import session_manager
        await session_manager.terminate_session(session_id)
        _ok("Session revoked")
        await _refresh()

    def _revoke_all_confirm():
        with ui.dialog() as dlg, ui.card().classes("w-80 gap-3"):
            ui.label("Revoke ALL sessions?").classes("text-lg font-bold text-red-600")
            ui.label("All users will be logged out immediately.").classes("text-sm text-gray-500")

            async def _do_all():
                from database.init_db import get_connection
                async with get_connection() as db:
                    await db.execute("UPDATE sessions SET is_active = 0")
                    await db.commit()
                dlg.close()
                _ok("All sessions revoked")
                await _refresh()

            with ui.row().classes("justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Revoke All", on_click=_do_all).classes("bg-red-600 text-white")
        dlg.open()

    await _refresh()


# ══════════════════════════════════════════════════════════════════════
# RESOURCE QUOTAS
# ══════════════════════════════════════════════════════════════════════

async def _render_quotas():
    from auth.rbac import rbac_engine

    container = ui.column().classes("w-full")

    async def _refresh():
        container.clear()
        quotas = await rbac_engine.list_all_quotas()
        with container:
            _build_quotas_table(quotas)

    def _build_quotas_table(quotas: list[dict]):
        ui.label("Resource Quotas").classes("text-xl font-bold text-gray-700 mb-3")
        if not quotas:
            ui.label("No quota records yet.").classes("text-gray-400 text-sm p-4")
            return

        cols = [
            {"name": "user",     "label": "User",              "field": "username",              "sortable": True},
            {"name": "sessions", "label": "Max Sessions",       "field": "max_concurrent_sessions","sortable": True},
            {"name": "agents",   "label": "Agents/day",         "field": "max_agent_runs_daily"},
            {"name": "wf",       "label": "Workflows/day",      "field": "max_workflow_runs_daily"},
            {"name": "tools",    "label": "Tools/day",          "field": "max_tool_calls_daily"},
            {"name": "req",      "label": "Requests/day",       "field": "max_requests_daily"},
            {"name": "tokens",   "label": "Tokens/day",         "field": "max_token_usage_daily"},
            {"name": "storage",  "label": "Storage (MB)",       "field": "max_storage_mb"},
            {"name": "used",     "label": "Used Today",         "field": "current_daily_requests"},
            {"name": "actions",  "label": "Actions",            "field": "user_id"},
        ]
        rows = [
            {
                "user_id":                  q["user_id"],
                "username":                 q.get("username", "?"),
                "max_concurrent_sessions":  q.get("max_concurrent_sessions", 3),
                "max_agent_runs_daily":     q.get("max_agent_runs_daily", 100),
                "max_workflow_runs_daily":  q.get("max_workflow_runs_daily", 50),
                "max_tool_calls_daily":     q.get("max_tool_calls_daily", 500),
                "max_requests_daily":       q.get("max_requests_daily", 1000),
                "max_token_usage_daily":    q.get("max_token_usage_daily", 100000),
                "max_storage_mb":           q.get("max_storage_mb", 1024),
                "current_daily_requests":   q.get("current_daily_requests", 0),
            }
            for q in quotas
        ]
        tbl = ui.table(columns=cols, rows=rows, row_key="user_id").classes("w-full text-xs")
        tbl.add_slot("body-cell-actions", """
            <q-td :props="props">
              <q-btn dense flat icon="edit" size="xs" color="blue"
                     @click="$emit('edit', props.row)" />
            </q-td>
        """)
        tbl.on("edit", lambda e: _open_edit_quota(e.args))

    def _open_edit_quota(row: dict):
        with ui.dialog() as dlg, ui.card().classes("w-[480px] gap-3"):
            ui.label(f"Quotas: {row.get('username')}").classes("text-lg font-bold")
            fields = {
                "max_concurrent_sessions":  ("Max Concurrent Sessions",  row.get("max_concurrent_sessions", 3)),
                "max_agent_runs_daily":     ("Max Agent Runs / Day",     row.get("max_agent_runs_daily", 100)),
                "max_workflow_runs_daily":  ("Max Workflow Runs / Day",  row.get("max_workflow_runs_daily", 50)),
                "max_tool_calls_daily":     ("Max Tool Calls / Day",     row.get("max_tool_calls_daily", 500)),
                "max_requests_daily":       ("Max Requests / Day",       row.get("max_requests_daily", 1000)),
                "max_token_usage_daily":    ("Max Tokens / Day",         row.get("max_token_usage_daily", 100000)),
                "max_storage_mb":           ("Max Storage (MB)",         row.get("max_storage_mb", 1024)),
            }
            inputs = {}
            for key, (label, default) in fields.items():
                inp = ui.number(label, value=default, min=1).classes("w-full")
                inputs[key] = inp

            async def _do_save():
                from auth.rbac import rbac_engine
                updates = {k: int(v.value) for k, v in inputs.items()}
                await rbac_engine.upsert_quota(row["user_id"], **updates)
                dlg.close()
                _ok("Quotas updated")
                await _refresh()

            with ui.row().classes("justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Save", on_click=_do_save).classes("bg-blue-600 text-white")
        dlg.open()

    await _refresh()


# ══════════════════════════════════════════════════════════════════════
# AUDIT LOG VIEWER
# ══════════════════════════════════════════════════════════════════════

async def _render_audit():
    from audit.audit_logger import audit_logger

    container = ui.column().classes("w-full")
    state = {"action": "", "user": "", "result": "", "resource_type": ""}

    async def _refresh():
        container.clear()
        logs = await audit_logger.get_logs(
            limit=200,
            action_filter=state["action"] or None,
            user_filter=state["user"] or None,
            result_filter=state["result"] or None,
            resource_type=state["resource_type"] or None,
        )
        with container:
            _build_audit_table(logs)

    def _build_audit_table(logs: list[dict]):
        if not logs:
            ui.label("No audit events found.").classes("text-gray-400 text-sm p-4")
            return

        cols = [
            {"name": "ts",       "label": "Timestamp",     "field": "timestamp",    "sortable": True},
            {"name": "user",     "label": "User",          "field": "username"},
            {"name": "action",   "label": "Action",        "field": "action_type",  "sortable": True},
            {"name": "resource", "label": "Resource",      "field": "resource_type"},
            {"name": "res_id",   "label": "Resource ID",   "field": "resource_id"},
            {"name": "result",   "label": "Result",        "field": "result",       "sortable": True},
            {"name": "ip",       "label": "IP",            "field": "ip_address"},
        ]
        rows = [
            {
                "timestamp":    l["timestamp"][:19],
                "username":     l.get("username") or "system",
                "action_type":  l["action_type"],
                "resource_type":l.get("resource_type") or "—",
                "resource_id":  l.get("resource_id") or "—",
                "result":       l["result"],
                "ip_address":   l.get("ip_address") or "—",
            }
            for l in logs
        ]
        tbl = ui.table(columns=cols, rows=rows, row_key="timestamp").classes("w-full text-xs")
        tbl.add_slot("body-cell-result", """
            <q-td :props="props">
              <q-badge :label="props.value"
                       :color="props.value === 'success' ? 'positive' :
                               props.value === 'failure' ? 'negative' : 'warning'" />
            </q-td>
        """)

    with ui.row().classes("w-full items-center gap-3 mb-3 flex-wrap"):
        ui.label("Audit Log").classes("text-xl font-bold text-gray-700 mr-auto")
        ui.input("Filter action…", on_change=lambda e: state.update({"action": e.value})).on(
            "keydown.enter", lambda: ui.timer(0.1, _refresh, once=True)
        ).classes("w-44")
        ui.input("Filter user…", on_change=lambda e: state.update({"user": e.value})).on(
            "keydown.enter", lambda: ui.timer(0.1, _refresh, once=True)
        ).classes("w-36")
        ui.select(
            {"": "All results", "success": "Success", "failure": "Failure", "denied": "Denied"},
            value="",
            on_change=lambda e: (state.update({"result": e.value}), ui.timer(0.1, _refresh, once=True)),
        ).classes("w-36")
        ui.button("Search", icon="search", on_click=_refresh).classes("bg-blue-600 text-white")
        ui.button("Export CSV", icon="download",
                  on_click=lambda: ui.navigate.to("/api/admin/audit/export?fmt=csv")
                  ).props("flat")

    await _refresh()


# ══════════════════════════════════════════════════════════════════════
# PERMISSION MATRIX (agent / tool)
# ══════════════════════════════════════════════════════════════════════

async def _render_permissions():
    from auth.rbac import rbac_engine
    from database.init_db import get_connection
    from tools.registry import tool_registry

    container = ui.column().classes("w-full gap-4")

    async def _refresh():
        container.clear()
        agent_perms = await rbac_engine.get_all_agent_permissions()
        tool_perms  = await rbac_engine.get_all_tool_permissions()

        async with get_connection() as db:
            cur = await db.execute(
                "SELECT id, username, role FROM users WHERE is_active=1 ORDER BY username"
            )
            users = [dict(r) for r in await cur.fetchall()]
            cur2 = await db.execute(
                "SELECT agent_id, name FROM agent_definitions WHERE is_active=1 ORDER BY name"
            )
            agents = [dict(r) for r in await cur2.fetchall()]

        tools = tool_registry.list_tools()

        with container:
            await _build_perm_tabs(users, agents, tools, agent_perms, tool_perms)

    async def _build_perm_tabs(users, agents, tools, agent_perms, tool_perms):
        ui.label("Permission Matrix").classes("text-xl font-bold text-gray-700")

        with ui.tabs().classes("w-full") as tabs:
            tab_agents = ui.tab("Agents", icon="smart_toy")
            tab_tools  = ui.tab("Tools",  icon="build")

        with ui.tab_panels(tabs, value=tab_agents).classes("w-full mt-2"):
            with ui.tab_panel(tab_agents):
                _build_agent_matrix(users, agents, agent_perms)
            with ui.tab_panel(tab_tools):
                _build_tool_matrix(users, tools, tool_perms)

    def _build_agent_matrix(users, agents, agent_perms):
        if not agents:
            ui.label("No agents defined.").classes("text-gray-400 text-sm")
            return

        # Build lookup: (user_id, agent_id) → perms
        perm_map = {(p["user_id"], p["agent_id"]): p for p in agent_perms}
        actions = ["view", "execute", "edit", "delete", "share", "export"]

        for agent in agents[:20]:   # cap at 20 agents for readability
            with ui.expansion(f"Agent: {agent['name']}").classes("w-full border rounded-lg mb-2"):
                with ui.scroll_area().classes("max-h-80"):
                    grid_cols = "2fr " + " ".join(["1fr"] * len(actions))
                    with ui.element("div").style(f"display:grid;grid-template-columns:{grid_cols};gap:4px"):
                        ui.label("User").classes("text-xs font-bold text-gray-500")
                        for a in actions:
                            ui.label(a.title()).classes("text-xs font-bold text-gray-500 text-center")

                        for user in users[:30]:
                            key = (user["id"], agent["agent_id"])
                            cur = perm_map.get(key, {})
                            ui.label(user["username"]).classes("text-xs truncate")
                            for act in actions:
                                checked = bool(cur.get(f"can_{act}", False))
                                chk = ui.checkbox("", value=checked).classes("justify-center")
                                chk.on("update:model-value",
                                       lambda e, uid=user["id"], aid=agent["agent_id"], action=act:
                                       ui.timer(0, lambda uid=uid, aid=aid, action=action, val=bool(e.args):
                                               _save_agent_perm(uid, aid, action, val), once=True))

    def _build_tool_matrix(users, tools, tool_perms):
        if not tools:
            ui.label("No tools available.").classes("text-gray-400 text-sm")
            return

        perm_map = {(p["user_id"], p["tool_name"]): p for p in tool_perms}
        actions = ["view", "execute", "admin"]

        for tool in tools[:20]:
            tname = tool["name"] if isinstance(tool, dict) else tool.name
            tdesc = (tool.get("description", "") if isinstance(tool, dict) else tool.description)[:60]
            with ui.expansion(f"{tname} — {tdesc}").classes("w-full border rounded-lg mb-2"):
                with ui.scroll_area().classes("max-h-80"):
                    with ui.element("div").style("display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:4px"):
                        ui.label("User").classes("text-xs font-bold text-gray-500")
                        for a in actions:
                            ui.label(a.title()).classes("text-xs font-bold text-gray-500 text-center")

                        for user in users[:30]:
                            key = (user["id"], tname)
                            cur = perm_map.get(key, {})
                            ui.label(user["username"]).classes("text-xs truncate")
                            for act in actions:
                                col = "can_view" if act == "view" else \
                                      "can_execute" if act == "execute" else "is_admin"
                                checked = bool(cur.get(col, False))
                                chk = ui.checkbox("", value=checked).classes("justify-center")
                                chk.on("update:model-value",
                                       lambda e, uid=user["id"], tn=tname, action=act:
                                       ui.timer(0, lambda uid=uid, tn=tn, action=action, val=bool(e.args):
                                               _save_tool_perm(uid, tn, action, val), once=True))

    async def _save_agent_perm(user_id: int, agent_id: str, action: str, value: bool):
        from auth.rbac import rbac_engine
        from database.init_db import get_connection
        # Get current perms first
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM agent_permissions WHERE user_id=? AND agent_id=?", (user_id, agent_id)
            )
            row = cur and await cur.fetchone()
        current = dict(row) if row else {}
        kwargs = {
            "can_view":    bool(current.get("can_view", 0)),
            "can_execute": bool(current.get("can_execute", 0)),
            "can_edit":    bool(current.get("can_edit", 0)),
            "can_delete":  bool(current.get("can_delete", 0)),
            "can_share":   bool(current.get("can_share", 0)),
            "can_export":  bool(current.get("can_export", 0)),
        }
        kwargs[f"can_{action}"] = value
        await rbac_engine.set_agent_permission(
            user_id=user_id, agent_id=agent_id,
            granted_by=app.storage.user.get("user_id", 0), **kwargs
        )

    async def _save_tool_perm(user_id: int, tool_name: str, action: str, value: bool):
        from auth.rbac import rbac_engine
        from database.init_db import get_connection
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM tool_permissions WHERE user_id=? AND tool_name=?", (user_id, tool_name)
            )
            row = cur and await cur.fetchone()
        current = dict(row) if row else {}
        kwargs = {
            "can_view":    bool(current.get("can_view", 0)),
            "can_execute": bool(current.get("can_execute", 0)),
            "is_admin":    bool(current.get("is_admin", 0)),
        }
        if action == "view":
            kwargs["can_view"] = value
        elif action == "execute":
            kwargs["can_execute"] = value
        else:
            kwargs["is_admin"] = value
        await rbac_engine.set_tool_permission(
            user_id=user_id, tool_name=tool_name,
            granted_by=app.storage.user.get("user_id", 0), **kwargs
        )

    await _refresh()


# ══════════════════════════════════════════════════════════════════════
# MAIN PAGE
# ══════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════
# MY PROFILE  (all users)
# ══════════════════════════════════════════════════════════════════════

async def _render_profile():
    from auth.auth import auth_manager
    from auth.permissions import permission_manager

    user_id  = app.storage.user.get("user_id", 0)
    username = app.storage.user.get("username", "?")
    role     = app.storage.user.get("role", "?")
    email    = app.storage.user.get("email", "—")
    session_id = app.storage.user.get("session_id", "")

    with ui.row().classes("w-full gap-6 flex-wrap items-start"):

        # ── Identity card ─────────────────────────────────────────────
        with ui.card().classes("flex-1 min-w-64 p-4"):
            ui.label("My Profile").classes("text-lg font-semibold mb-3")
            for lbl, val, ico in [
                ("Username",  username,                                    "person"),
                ("Email",     email,                                       "email"),
                ("Role",      role.replace("_", " ").title(),             "badge"),
                ("Workspace", app.storage.user.get("workspace", "?"),     "folder"),
            ]:
                with ui.row().classes("items-center gap-3 py-1"):
                    ui.icon(ico, size="1.2rem").classes("text-blue-500")
                    ui.label(lbl).classes("w-24 text-gray-500 text-sm")
                    ui.label(val or "—").classes("font-medium text-gray-800 text-sm")

        # ── MCP credentials ───────────────────────────────────────────
        mcp = await auth_manager.get_mcp_credentials(user_id)
        effective_uid  = mcp.get("user_id") or username
        admin_assigned = bool(mcp.get("external_user_id"))

        # Sync to session storage so MCP calls use fresh values
        if mcp.get("mcp_api_key"):
            app.storage.user["mcp_api_key"] = mcp["mcp_api_key"]
        app.storage.user["mcp_user_id"] = effective_uid

        with ui.card().classes("flex-1 min-w-64 p-4 border-l-4 border-cyan-400"):
            with ui.row().classes("items-center gap-2 mb-2"):
                ui.icon("electrical_services", color="cyan", size="1.3rem")
                ui.label("MCP Server Credentials").classes("text-lg font-semibold")
            ui.label("Sent as x-user-id / x-api-key on every MCP call.").classes(
                "text-xs text-gray-500 mb-3"
            )
            with ui.row().classes("items-center gap-2 py-1"):
                ui.icon("person", size="1.2rem").classes("text-blue-500")
                ui.label("MCP User ID").classes("w-28 text-gray-500 text-sm")
                ui.label(effective_uid).classes("font-medium font-mono text-gray-800 text-sm")
                ui.chip(
                    "admin-set" if admin_assigned else "auto",
                    color="cyan" if admin_assigned else "green"
                ).props("dense outline")
            if admin_assigned:
                ui.label("MCP User ID is managed by your admin.").classes("text-xs text-cyan-600 mt-1")

            key_inp = ui.input(
                "MCP API Key", value=mcp.get("mcp_api_key", ""),
                placeholder="sk-your-key",
                password=True, password_toggle_button=True,
            ).classes("w-full mt-2").props("outlined dense")

            async def _save_key():
                await auth_manager.set_mcp_api_key(user_id, key_inp.value.strip())
                app.storage.user["mcp_api_key"]  = key_inp.value.strip()
                app.storage.user["mcp_user_id"] = effective_uid
                _ok("MCP API key saved.")

            ui.button("Save Key", icon="save", on_click=_save_key).classes(
                "bg-cyan-600 text-white mt-2"
            ).props("dense")

        # ── Change password ───────────────────────────────────────────
        with ui.card().classes("flex-1 min-w-64 p-4"):
            ui.label("Change Password").classes("text-lg font-semibold mb-3")
            old_pw  = ui.input("Current Password", password=True).props("outlined dense").classes("w-full")
            new_pw  = ui.input("New Password",      password=True).props("outlined dense").classes("w-full mt-2")
            conf_pw = ui.input("Confirm Password",  password=True).props("outlined dense").classes("w-full mt-2")

            async def _change_pw():
                if new_pw.value != conf_pw.value:
                    _err("Passwords don't match.")
                    return
                if len(new_pw.value) < 6:
                    _err("Password must be at least 6 characters.")
                    return
                if not await auth_manager.authenticate(username, old_pw.value):
                    _err("Current password is incorrect.")
                    return
                await auth_manager.change_password(user_id, new_pw.value)
                _ok("Password changed successfully.")
                old_pw.value = new_pw.value = conf_pw.value = ""

            ui.button("Change Password", on_click=_change_pw).classes(
                "bg-blue-600 text-white mt-2"
            ).props("dense")

        # ── Role permissions ──────────────────────────────────────────
        with ui.card().classes("w-full p-4 mt-2"):
            ui.label("My Permissions").classes("text-lg font-semibold mb-3")
            perms = permission_manager.get_role_permissions(role)
            with ui.row().classes("flex-wrap gap-2"):
                for p in perms:
                    ui.chip(p, icon="check_circle", color="green").props("dense outline")


# ══════════════════════════════════════════════════════════════════════
# MODELS  (all users)
# ══════════════════════════════════════════════════════════════════════

async def _render_models():
    from models.ollama_client import ollama_client
    from config import settings as _settings

    with ui.column().classes("w-full gap-4"):
        ollama_ok = await ollama_client.is_available()

        if ollama_ok:
            models = await ollama_client.list_models()
            with ui.row().classes("w-full gap-4 flex-wrap items-start"):
                with ui.card().classes("flex-1 min-w-72 p-4"):
                    ui.label("Available Ollama Models").classes("text-lg font-semibold mb-2")
                    if models:
                        for m in models:
                            with ui.row().classes("items-center gap-2 py-1 border-b"):
                                ui.icon("circle", size="0.8rem").classes("text-green-500")
                                ui.label(m).classes("font-mono text-sm")
                    else:
                        ui.label("No models installed.").classes("text-orange-500 text-sm")
                        ui.label("Run: ollama pull llama3.2").classes(
                            "text-sm font-mono bg-gray-100 p-2 rounded mt-1"
                        )

                with ui.card().classes("flex-1 min-w-72 p-4"):
                    ui.label("Model Routing").classes("text-lg font-semibold mb-2")
                    for label, model in [
                        ("General tasks",  _settings.models.general),
                        ("Coding tasks",   _settings.models.coding),
                        ("Research tasks", _settings.models.research),
                        ("Document tasks", _settings.models.document),
                    ]:
                        with ui.row().classes("items-center gap-4 py-1.5 border-b border-gray-100"):
                            ui.label(label).classes("w-40 text-sm text-gray-600")
                            ui.chip(model, icon="smart_toy", color="blue").props("outline dense")
        else:
            with ui.card().classes("w-full bg-red-50 p-4"):
                ui.label("Ollama is not running").classes("text-red-600 font-semibold")
                ui.label("Start Ollama before using the chat.").classes("text-sm text-red-500 mt-1")
                ui.label("Terminal: ollama serve").classes(
                    "text-sm font-mono bg-red-100 p-2 rounded mt-2"
                )


<<<<<<< HEAD
async def _render_budget_mode():
    """Budget Mode — token/cost reduction settings + savings dashboard. Available to all users."""
    from budget.config import (
        BudgetConfig, BudgetMode, ToolOutputMode,
        load_budget_config, save_budget_config, invalidate_cache,
    )
    from budget.metrics import get_metrics_summary, get_recent_metrics, reset_metrics

    user_id = app.storage.user.get("user_id", 0)
    cfg = await load_budget_config(user_id)

    ui.label("Budget Mode").classes("text-xl font-bold text-gray-700")
    ui.label(
        "Reduce LLM token usage, tool output size, and memory/RAG injection size to cut "
        "cost and latency — without losing intent, constraints, code, or numbers."
    ).classes("text-sm text-gray-500 mb-3")

    with ui.card().classes("w-full p-4"):
        with ui.row().classes("items-center gap-3 mb-1"):
            ui.icon("savings", size="1.4rem").classes("text-green-600")
            ui.label("Configuration").classes("text-lg font-semibold")

        enabled_sw = ui.switch("Budget Mode Enabled", value=cfg.budget_mode_enabled)
        ui.label(
            "Off by default — existing behavior is unchanged until you enable this."
        ).classes("text-xs text-gray-400 mb-2")

        with ui.row().classes("w-full gap-4 flex-wrap"):
            mode_sel = ui.select(
                {m.value: m.value for m in BudgetMode},
                value=cfg.default_mode.value, label="Reduction Level",
            ).classes("w-48")
            tool_sel = ui.select(
                {m.value: m.value for m in ToolOutputMode},
                value=cfg.tool_output_mode.value, label="Tool Output Mode",
            ).classes("w-48")

        with ui.row().classes("w-full gap-6 mt-2 flex-wrap"):
            mem_sw = ui.switch("Memory Compression", value=cfg.memory_compression)
            kn_sw  = ui.switch("Knowledge / RAG Compression", value=cfg.knowledge_compression)
            ctx_sw = ui.switch("Context Compression", value=cfg.context_compression)

        with ui.row().classes("w-full gap-4 mt-2 flex-wrap"):
            warn_in = ui.number("Warning Tokens", value=cfg.warning_tokens, min=100).classes("w-40")
            comp_in = ui.number("Compact Threshold", value=cfg.compact_threshold, min=100).classes("w-40")
            ref_in  = ui.number("Reference Threshold", value=cfg.reference_threshold, min=100).classes("w-40")

        async def _save():
            new_cfg = BudgetConfig(
                budget_mode_enabled=enabled_sw.value,
                default_mode=BudgetMode(mode_sel.value),
                tool_output_mode=ToolOutputMode(tool_sel.value),
                memory_compression=mem_sw.value,
                knowledge_compression=kn_sw.value,
                context_compression=ctx_sw.value,
                warning_tokens=int(warn_in.value),
                compact_threshold=int(comp_in.value),
                reference_threshold=int(ref_in.value),
            )
            await save_budget_config(user_id, new_cfg)
            invalidate_cache(user_id)
            _ok("Budget Mode settings saved")

        ui.button("Save Settings", icon="save", on_click=_save).classes(
            "bg-green-600 text-white mt-3"
        )

    metrics_container = ui.column().classes("w-full gap-3 mt-4")

    async def _refresh_metrics():
        metrics_container.clear()
        summary = await get_metrics_summary(user_id)
        recent  = await get_recent_metrics(user_id, limit=20)
        with metrics_container:
            _build_metrics(summary, recent)

    def _confirm_reset():
        with ui.dialog() as dlg, ui.card().classes("w-80 gap-3"):
            ui.label("Reset metrics history?").classes("text-lg font-bold text-red-600")
            ui.label("This deletes all recorded savings for your account.").classes("text-sm text-gray-500")

            async def _do_reset():
                await reset_metrics(user_id)
                dlg.close()
                _ok("Metrics reset")
                await _refresh_metrics()

            with ui.row().classes("justify-end gap-2 mt-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Reset", on_click=_do_reset).classes("bg-red-600 text-white")
        dlg.open()

    def _build_metrics(summary: dict, recent: list[dict]):
        with ui.row().classes("w-full items-center"):
            ui.label("Savings Dashboard").classes("text-lg font-semibold text-gray-700 mr-auto")
            ui.button("Refresh", icon="refresh", on_click=_refresh_metrics).props("flat")
            ui.button("Reset", icon="delete_sweep", on_click=_confirm_reset).props("flat color=red")

        def _card(title, value, icon, bg, text_color):
            with ui.card().classes(f"flex-1 min-w-36 {bg} border-0 rounded-xl"):
                with ui.row().classes("items-center gap-3 p-1"):
                    ui.icon(icon, size="1.8rem").classes(text_color)
                    with ui.column().classes("gap-0"):
                        ui.label(str(value)).classes("text-xl font-bold text-gray-800")
                        ui.label(title).classes("text-xs text-gray-500")

        with ui.row().classes("w-full gap-3 flex-wrap"):
            _card("Total Calls", summary.get("total_calls", 0), "bolt", "bg-blue-50", "text-blue-600")
            _card("Tokens Before", summary.get("tokens_before", 0), "description", "bg-gray-50", "text-gray-600")
            _card("Tokens After", summary.get("tokens_after", 0), "compress", "bg-indigo-50", "text-indigo-600")
            _card("Total Saved", summary.get("total_saved", 0), "savings", "bg-green-50", "text-green-600")
            _card("Reduction %", f"{summary.get('reduction_pct', 0):.1f}%", "trending_down", "bg-purple-50", "text-purple-600")

        by_mode = summary.get("by_mode") or []
        if by_mode:
            with ui.card().classes("w-full p-3"):
                ui.label("By Mode").classes("text-sm font-semibold text-gray-600 mb-2")
                cols = [
                    {"name": "mode",   "label": "Mode",          "field": "mode"},
                    {"name": "calls",  "label": "Calls",         "field": "calls"},
                    {"name": "before", "label": "Tokens Before", "field": "tokens_before"},
                    {"name": "after",  "label": "Tokens After",  "field": "tokens_after"},
                    {"name": "saved",  "label": "Saved",         "field": "tokens_saved"},
                ]
                ui.table(columns=cols, rows=by_mode, row_key="mode").classes("w-full text-xs")

        if recent:
            with ui.card().classes("w-full p-3"):
                ui.label("Recent Calls").classes("text-sm font-semibold text-gray-600 mb-2")
                cols = [
                    {"name": "ts",     "label": "Time",   "field": "created_at"},
                    {"name": "agent",  "label": "Agent",  "field": "agent_name"},
                    {"name": "mode",   "label": "Mode",   "field": "budget_mode"},
                    {"name": "before", "label": "Before", "field": "tokens_before"},
                    {"name": "after",  "label": "After",  "field": "tokens_after"},
                    {"name": "saved",  "label": "Saved",  "field": "total_saved"},
                    {"name": "pct",    "label": "Reduction %", "field": "reduction_pct"},
                ]
                rows = [{**r, "created_at": (r.get("created_at") or "")[:19]} for r in recent]
                ui.table(columns=cols, rows=rows, row_key="created_at").classes("w-full text-xs")
        else:
            ui.label(
                "No calls recorded yet — enable Budget Mode above and run a chat to see savings here."
            ).classes("text-gray-400 text-sm p-2")

    await _refresh_metrics()


async def _render_panel_visibility():
    """Admin tab — manage which nav panels each role can see."""
    from database.init_db import get_connection
    from ui.dashboard import _ALL_PANELS, _ROLE_PANELS

    ui.label("Panel Visibility by Role").classes("text-lg font-semibold mb-1 text-gray-800")
    ui.label(
        "Toggle which navigation tabs are visible for each role. "
        "Changes take effect on next page load for that user."
    ).classes("text-sm text-gray-500 mb-3")

    _PANEL_LABELS = {
        "dashboard":    "Dashboard",
        "chat":         "Chat",
        "workflows":    "Workflows",
        "agents":       "Agents",
        "mcp":          "MCP",
        "memory":       "Memory",
        "context-memory": "Context",
        "rag":          "RAG Studio",
        "monitoring":   "Monitor",
        "documents":    "Documents",
        "audit":        "Audit",
        "admin":        "Console",
    }
    _ROLES_ORDER = ["super_admin", "admin", "developer", "operator", "viewer"]

    # Load current state from DB
    async with get_connection() as db:
        cur = await db.execute("SELECT role_id, panel_id, is_visible FROM panel_visibility")
        rows = await cur.fetchall()

    # Build state dict: {role_id: {panel_id: is_visible}}
    vis_state: dict[str, dict[str, bool]] = {}
    for r in rows:
        vis_state.setdefault(r["role_id"], {})[r["panel_id"]] = bool(r["is_visible"])

    # For roles not yet in DB, fall back to in-memory defaults
    for role_id in _ROLES_ORDER:
        if role_id not in vis_state:
            vis_state[role_id] = {p: (p in _ROLE_PANELS.get(role_id, set())) for p in _ALL_PANELS}

    async def _toggle(role_id: str, panel_id: str, value: bool):
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO panel_visibility (role_id, panel_id, is_visible)
                   VALUES (?, ?, ?)
                   ON CONFLICT(role_id, panel_id) DO UPDATE SET is_visible=excluded.is_visible""",
                (role_id, panel_id, int(value)),
            )
            await db.commit()
        # Also update in-memory defaults for current server session
        _ROLE_PANELS.setdefault(role_id, set())
        if value:
            _ROLE_PANELS[role_id].add(panel_id)
        else:
            _ROLE_PANELS[role_id].discard(panel_id)
        ui.notify(
            f"{'Enabled' if value else 'Disabled'} {_PANEL_LABELS.get(panel_id, panel_id)} for {role_id}",
            type="positive" if value else "warning",
        )

    with ui.card().classes("w-full overflow-x-auto"):
        # Header row
        with ui.row().classes("items-center gap-0 border-b py-1"):
            ui.label("Panel").style(
                "width:130px;font-size:.7rem;font-weight:700;color:#6b7280;text-transform:uppercase;"
            )
            for role_id in _ROLES_ORDER:
                role_label = role_id.replace("_", " ").title()
                ui.label(role_label).style(
                    "width:110px;font-size:.7rem;font-weight:700;color:#6b7280;"
                    "text-transform:uppercase;text-align:center;"
                )

        for panel_id in sorted(_ALL_PANELS, key=lambda p: list(_PANEL_LABELS.keys()).index(p) if p in _PANEL_LABELS else 99):
            panel_label = _PANEL_LABELS.get(panel_id, panel_id)
            with ui.row().classes("items-center gap-0 border-b py-0.5"):
                ui.label(panel_label).style("width:130px;font-size:.8rem;color:#374151;")
                for role_id in _ROLES_ORDER:
                    is_vis = vis_state.get(role_id, {}).get(panel_id, False)
                    sw = ui.switch(value=is_vis).style("width:110px;justify-content:center;")
                    sw.on_value_change(
                        lambda e, rid=role_id, pid=panel_id: asyncio.create_task(_toggle(rid, pid, e.value))
                    )

    ui.label("Note: super_admin and admin should always keep Console visible.").classes(
        "text-xs text-orange-500 mt-2"
    )
=======
>>>>>>> origin/main


@ui.page("/admin")
async def admin_page():
    from ui.dashboard import require_auth, nav_bar
    if not require_auth():
        return

    nav_bar("admin")

    role     = app.storage.user.get("role", "")
    is_admin = role in ("admin", "super_admin")

    with ui.column().classes("w-full p-6 gap-0 max-w-screen-xl mx-auto"):
        with ui.row().classes("items-center gap-3 mb-5"):
            ui.element("div").style(
                "width:38px;height:38px;border-radius:10px;flex-shrink:0;"
                "background:linear-gradient(135deg,#3b82f6,#8b5cf6);"
                "display:flex;align-items:center;justify-content:center;"
                "box-shadow:0 0 20px rgba(99,102,241,.4);"
            )
            ui.label("Administration Console").style(
                "font-size:1.5rem;font-weight:700;color:#e2e8f0;letter-spacing:-.02em;"
            )
            _rc = {"super_admin":"#ef4444","admin":"#f59e0b","developer":"#3b82f6",
                   "analyst":"#8b5cf6","operator":"#10b981","viewer":"#94a3b8"}.get(role,"#94a3b8")
            ui.element("div").style(
                f"padding:3px 10px;border-radius:20px;font-size:.65rem;font-weight:700;"
                f"letter-spacing:.06em;background:{_rc}22;color:{_rc};"
                f"border:1px solid {_rc}44;"
            ).text = role.upper().replace("_", " ")

        with ui.tabs().classes("w-full border-b") as tabs:
            tab_profile = ui.tab("My Profile", icon="person")
            tab_models  = ui.tab("Models",     icon="memory")
<<<<<<< HEAD
            tab_budget  = ui.tab("Budget Mode", icon="savings")
=======
>>>>>>> origin/main
            if is_admin:
                tab_overview  = ui.tab("Overview",    icon="dashboard")
                tab_users     = ui.tab("Users",       icon="people")
                tab_roles     = ui.tab("Roles",       icon="shield")
                tab_apikeys   = ui.tab("API Keys",    icon="key")
                tab_sessions  = ui.tab("Sessions",    icon="devices")
                tab_quotas    = ui.tab("Quotas",      icon="data_usage")
                tab_perms     = ui.tab("Permissions", icon="lock")
<<<<<<< HEAD
                tab_panels    = ui.tab("Panel Access", icon="visibility")
=======
>>>>>>> origin/main
                tab_audit     = ui.tab("Audit Log",   icon="fact_check")

        with ui.tab_panels(tabs, value=tab_profile).classes("w-full pt-4"):
            with ui.tab_panel(tab_profile):
                await _render_profile()
            with ui.tab_panel(tab_models):
                await _render_models()
<<<<<<< HEAD
            with ui.tab_panel(tab_budget):
                await _render_budget_mode()
=======
>>>>>>> origin/main
            if is_admin:
                with ui.tab_panel(tab_overview):
                    await _render_overview()
                with ui.tab_panel(tab_users):
                    await _render_users()
                with ui.tab_panel(tab_roles):
                    await _render_roles()
                with ui.tab_panel(tab_apikeys):
                    await _render_api_keys()
                with ui.tab_panel(tab_sessions):
                    await _render_sessions()
                with ui.tab_panel(tab_quotas):
                    await _render_quotas()
                with ui.tab_panel(tab_perms):
                    await _render_permissions()
<<<<<<< HEAD
                with ui.tab_panel(tab_panels):
                    await _render_panel_visibility()
=======
>>>>>>> origin/main
                with ui.tab_panel(tab_audit):
                    await _render_audit()


