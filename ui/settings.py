"""Settings page removed — all features moved to /admin."""
from nicegui import ui


@ui.page("/settings")
async def settings_page():
    ui.navigate.to("/admin")
