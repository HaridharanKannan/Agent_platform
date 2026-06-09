"""Login page."""

from __future__ import annotations

from nicegui import ui, app

from auth.auth import auth_manager
from sessions.session_manager import session_manager
from audit.audit_logger import audit_logger


@ui.page("/login")
async def login_page():
    app.storage.user.clear()

    with ui.column().classes("items-center justify-center w-full h-screen bg-gray-50"):
        with ui.card().classes("w-96 shadow-xl rounded-2xl p-8"):
            # Logo / Title
            with ui.column().classes("items-center mb-6"):
                ui.icon("smart_toy", size="3rem").classes("text-blue-600")
                ui.label("AI Agent Platform").classes("text-2xl font-bold text-gray-800 mt-2")
                ui.label("Sign in to continue").classes("text-sm text-gray-500")

            # Error message placeholder
            error_msg = ui.label("").classes("text-red-500 text-sm text-center hidden")

            # Form
            username_input = ui.input(
                label="Username",
                placeholder="Enter username",
            ).classes("w-full").props("outlined dense")

            password_input = ui.input(
                label="Password",
                placeholder="Enter password",
                password=True,
                password_toggle_button=True,
            ).classes("w-full mt-2").props("outlined dense")

            loading = ui.spinner(size="sm").classes("hidden")

            async def do_login():
                from auth.rate_limiter import is_account_locked, record_attempt

                username = username_input.value.strip()
                password = password_input.value

                if not username or not password:
                    error_msg.text = "Please enter username and password."
                    error_msg.classes(remove="hidden")
                    return

                # Account lock check
                locked, reason = await is_account_locked(username)
                if locked:
                    error_msg.text = reason
                    error_msg.classes(remove="hidden")
                    return

                error_msg.classes(add="hidden")
                loading.classes(remove="hidden")

                user = await auth_manager.authenticate(username, password)
                loading.classes(add="hidden")

                if not user:
                    await record_attempt(username, "", success=False)
                    error_msg.text = "Invalid credentials. Please try again."
                    error_msg.classes(remove="hidden")
                    await audit_logger.log_login(username, 0, False)
                    return

                await record_attempt(username, "", success=True)
                session = await session_manager.create_session(user)
                await audit_logger.log_login(username, user["id"], True)

                mcp_creds = await auth_manager.get_mcp_credentials(user["id"])
                from auth.context import current_user_id
                current_user_id.set(user["id"])

                app.storage.user.update({
                    "token":       session["token"],
                    "session_id":  session["session_id"],
                    "user_id":     user["id"],
                    "username":    user["username"],
                    "email":       user.get("email", ""),
                    "role":        user["role"],
                    "workspace":   session["workspace"],
                    "permissions": session["permissions"],
                    # Auto-loaded per-user MCP credentials (set by admin)
                    "mcp_user_id": mcp_creds["user_id"],
                    "mcp_api_key": mcp_creds["mcp_api_key"],
                })

                ui.navigate.to("/")

            login_btn = ui.button(
                "Sign In",
                on_click=do_login,
            ).classes("w-full mt-4 bg-blue-600 text-white").props("size=lg")

            # Allow Enter key to submit
            password_input.on("keydown.enter", do_login)
            username_input.on("keydown.enter", lambda: password_input.run_method("focus"))

            ui.separator().classes("my-4")
            with ui.row().classes("w-full justify-center gap-1 text-xs text-gray-400"):
                ui.label("Default admin:")
                ui.label("admin / admin123").classes("font-mono font-semibold")
