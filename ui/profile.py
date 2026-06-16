"""User Profile & MCP Credential Settings."""

from __future__ import annotations

from nicegui import ui, app


def _require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


@ui.page("/profile")
async def profile_page():
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
    nav_bar("profile")

    user_id = app.storage.user.get("user_id", 0)

    from auth.auth import auth_manager
    user = await auth_manager.get_user_by_id(user_id) or {}
    mcp_creds = await auth_manager.get_mcp_credentials(user_id)

    with ui.column().classes("w-full p-6 gap-4 max-w-2xl mx-auto"):
        ui.label("Profile & Settings").classes("text-2xl font-bold text-gray-800")

        # ── Account info ──────────────────────────────────────────────
        with ui.card().classes("w-full"):
            ui.label("Account").classes("text-lg font-semibold mb-3")
            with ui.grid(columns=2).classes("w-full gap-2"):
                ui.label("Username").classes("text-sm text-gray-500 self-center")
                ui.label(user.get("username", "—")).classes("font-mono font-semibold")
                ui.label("Role").classes("text-sm text-gray-500 self-center")
                ui.label(user.get("role", "—").replace("_", " ").title()).classes("font-semibold")
                ui.label("Email").classes("text-sm text-gray-500 self-center")
                ui.label(user.get("email", "—")).classes("text-sm")

        # ── Platform API Key ──────────────────────────────────────────
        with ui.card().classes("w-full"):
            ui.label("Platform API Key").classes("text-lg font-semibold")
            ui.label(
                "Auto-generated key for this platform. Used as the default MCP credential "
                "when no MCP API Key is configured."
            ).classes("text-xs text-gray-500 mb-3")

            platform_key = mcp_creds.get("mcp_api_key", "") or ""
            with ui.row().classes("items-center gap-2 w-full"):
                key_input = ui.input(
                    value=platform_key,
                ).classes("flex-1").props("outlined dense readonly")
                ui.button(
                    icon="content_copy",
                    on_click=lambda: ui.run_javascript(
                        f"navigator.clipboard.writeText('{platform_key}')"
                    ),
                ).props("flat round dense").tooltip("Copy to clipboard")

        # ── MCP Credentials ───────────────────────────────────────────
        with ui.card().classes("w-full"):
            with ui.row().classes("items-center gap-2 mb-1"):
                ui.icon("lock", color="orange", size="1.2rem")
                ui.label("MCP Server Credentials").classes("text-lg font-semibold")
            ui.label(
                "Set these when connecting to external MCP servers that have their own "
                "user/API key system (e.g. ANSA, custom enterprise servers). "
                "Leave blank to use the Platform API Key above."
            ).classes("text-xs text-gray-500 mb-3")

            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT mcp_api_key, external_user_id FROM users WHERE id = ?",
                    (user_id,),
                )
                row = await cur.fetchone()
            stored_mcp_key = (row["mcp_api_key"] or "") if row else ""
            stored_ext_uid = (row["external_user_id"] or "") if row else ""

            ext_uid_inp = ui.input(
                "External User ID (x-user-id header)",
                value=stored_ext_uid,
                placeholder="alice  — leave blank to use your platform username",
            ).classes("w-full").props("outlined dense")

            mcp_key_inp = ui.input(
                "MCP API Key (x-api-key header)",
                value=stored_mcp_key,
                placeholder="sk-ansa-your-key-here",
                password=True,
                password_toggle_button=True,
            ).classes("w-full mt-2").props("outlined dense")

            ui.label(
                "Tip: copy the API key exactly as provided by your MCP server admin — "
                "no surrounding quotes needed."
            ).classes("text-xs text-gray-400 mt-1")

            status_lbl = ui.label("").classes("text-sm mt-2")

            async def save_mcp_creds():
                raw_key = mcp_key_inp.value.strip().strip("\"'")
                raw_uid = ext_uid_inp.value.strip().strip("\"'")
                await auth_manager.update_user(
                    user_id,
                    external_user_id=raw_uid or None,
                    mcp_api_key=raw_key or None,
                )
                # Refresh storage so the nav bar and MCP manager pick up changes
                refreshed = await auth_manager.get_mcp_credentials(user_id)
                app.storage.user.update({
                    "mcp_user_id": refreshed["user_id"],
                    "mcp_api_key": refreshed["mcp_api_key"],
                })
                # Show the cleaned value back so user can confirm no quotes
                mcp_key_inp.value = raw_key
                ext_uid_inp.value = raw_uid
                status_lbl.text = "Saved."
                status_lbl.classes("text-green-600", remove="text-red-500")
                ui.notify("MCP credentials saved.", type="positive")

            ui.button("Save MCP Credentials", icon="save", on_click=save_mcp_creds).classes(
                "bg-blue-600 text-white mt-3"
            ).props("dense")

        # ── Change password ───────────────────────────────────────────
        with ui.card().classes("w-full"):
            ui.label("Change Password").classes("text-lg font-semibold mb-3")
            cur_pass = ui.input("Current Password", password=True, password_toggle_button=True).classes("w-full").props("outlined dense")
            new_pass = ui.input("New Password", password=True, password_toggle_button=True).classes("w-full mt-2").props("outlined dense")
            confirm_pass = ui.input("Confirm New Password", password=True, password_toggle_button=True).classes("w-full mt-2").props("outlined dense")
            pw_status = ui.label("").classes("text-sm mt-1")

            async def change_password():
                from auth.auth import auth_manager as am
                user_rec = await am.get_user_by_id(user_id)
                if not user_rec:
                    pw_status.text = "User not found."
                    return
                full_user = await am.authenticate(user_rec["username"], cur_pass.value)
                if not full_user:
                    pw_status.text = "Current password is incorrect."
                    pw_status.classes("text-red-500", remove="text-green-600")
                    return
                if new_pass.value != confirm_pass.value:
                    pw_status.text = "New passwords do not match."
                    pw_status.classes("text-red-500", remove="text-green-600")
                    return
                if len(new_pass.value) < 8:
                    pw_status.text = "Password must be at least 8 characters."
                    pw_status.classes("text-red-500", remove="text-green-600")
                    return
                await am.change_password(user_id, new_pass.value)
                pw_status.text = "Password changed successfully."
                pw_status.classes("text-green-600", remove="text-red-500")
                cur_pass.value = new_pass.value = confirm_pass.value = ""
                ui.notify("Password updated.", type="positive")

            ui.button("Change Password", icon="lock_reset", on_click=change_password).classes(
                "bg-gray-700 text-white mt-3"
            ).props("dense")
