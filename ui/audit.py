"""Audit log viewer with filtering and export."""

from __future__ import annotations

import asyncio
import csv
import io
import json

from nicegui import ui, app

from audit.audit_logger import audit_logger


def _require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


@ui.page("/audit")
async def audit_page():
<<<<<<< HEAD
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("audit"):
        return

    nav_bar("audit")

=======
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
    nav_bar("audit")

    role = app.storage.user.get("role", "viewer")
    if role not in ("admin", "developer"):
        with ui.column().classes("p-6"):
            ui.label("Access Denied").classes("text-xl font-bold text-red-600")
            ui.label("Audit logs are only accessible to admin and developer roles.")
        return

>>>>>>> origin/main
    state = {
        "action_filter": "",
        "user_filter": "",
        "limit": 100,
        "offset": 0,
    }

    with ui.column().classes("w-full p-6 gap-4"):
        ui.label("Audit Logs").classes("text-2xl font-bold text-gray-800")

        # Filters
        with ui.card().classes("w-full"):
            ui.label("Filters").classes("text-lg font-semibold mb-2")
            with ui.row().classes("gap-3 items-end flex-wrap"):
                action_input = ui.input(
                    label="Action type",
                    placeholder="e.g. auth, agent, tool",
                ).props("outlined dense").style("width:200px")

                user_input = ui.input(
                    label="Username",
                    placeholder="Filter by user",
                ).props("outlined dense").style("width:200px")

                limit_select = ui.select(
                    label="Limit",
                    options=[25, 50, 100, 250],
                    value=100,
                ).props("outlined dense").style("width:100px")

                async def apply_filters():
                    state["action_filter"] = action_input.value.strip()
                    state["user_filter"] = user_input.value.strip()
                    state["limit"] = limit_select.value
                    state["offset"] = 0
                    await refresh_table()

                ui.button("Apply", icon="filter_list", on_click=apply_filters).classes(
                    "bg-blue-600 text-white"
                ).props("dense")

                ui.button("Reset", icon="clear", on_click=lambda: (
                    action_input.set_value(""),
                    user_input.set_value(""),
                    limit_select.set_value(100),
<<<<<<< HEAD
                    apply_filters(),
                )).props("dense flat")

        # Table — define functions before the buttons that reference them
        # (table_container is captured by closure; it's created after the header
        #  row so the visual order is preserved, and it's always defined before
        #  refresh_table / export_csv are actually *called*.)
        with ui.card().classes("w-full"):
=======
                    asyncio.ensure_future(apply_filters()),
                )).props("dense flat")

        # Table
        with ui.card().classes("w-full"):
            with ui.row().classes("items-center gap-2 mb-3"):
                ui.label("Log Entries").classes("text-lg font-semibold")
                refresh_icon = ui.button(
                    icon="refresh",
                    on_click=lambda: asyncio.ensure_future(refresh_table()),
                ).props("flat round dense")

                ui.button(
                    "Export CSV",
                    icon="download",
                    on_click=lambda: asyncio.ensure_future(export_csv()),
                ).props("flat dense").classes("ml-auto")

            table_container = ui.column().classes("w-full")

>>>>>>> origin/main
            columns = [
                {"name": "timestamp", "label": "Timestamp", "field": "timestamp", "sortable": True},
                {"name": "username", "label": "User", "field": "username"},
                {"name": "action_type", "label": "Action", "field": "action_type"},
                {"name": "result", "label": "Result", "field": "result"},
                {"name": "action_data", "label": "Data", "field": "action_data_str"},
            ]

            async def refresh_table():
                logs = await audit_logger.get_logs(
                    limit=state["limit"],
                    offset=state["offset"],
                    action_filter=state["action_filter"] or None,
                    user_filter=state["user_filter"] or None,
                )
                table_container.clear()
                with table_container:
                    if not logs:
                        ui.label("No log entries found.").classes("text-gray-400 text-sm")
                        return

                    rows = []
                    for l in logs:
                        data_str = json.dumps(l["action_data"])
                        if len(data_str) > 80:
                            data_str = data_str[:80] + "…"
<<<<<<< HEAD
=======
                        result_color = "text-green-600" if l["result"] == "success" else "text-red-600"
>>>>>>> origin/main
                        rows.append({
                            "timestamp": l["timestamp"][:19],
                            "username": l["username"],
                            "action_type": l["action_type"],
                            "result": l["result"],
                            "action_data_str": data_str,
                        })

                    tbl = ui.table(
                        columns=columns, rows=rows, row_key="timestamp"
                    ).classes("w-full text-sm")
                    tbl.props("dense")

            async def export_csv():
                logs = await audit_logger.get_logs(limit=10000)
                output = io.StringIO()
                writer = csv.DictWriter(
                    output,
                    fieldnames=["timestamp", "username", "action_type", "result", "action_data", "ip_address"],
                )
                writer.writeheader()
                for l in logs:
                    writer.writerow({
                        "timestamp": l["timestamp"],
                        "username": l["username"],
                        "action_type": l["action_type"],
                        "result": l["result"],
                        "action_data": json.dumps(l["action_data"]),
                        "ip_address": l.get("ip_address", ""),
                    })
                csv_data = output.getvalue()
                ui.download(csv_data.encode(), "audit_logs.csv")
                ui.notify("CSV export ready.", type="positive")

<<<<<<< HEAD
            with ui.row().classes("items-center gap-2 mb-3"):
                ui.label("Log Entries").classes("text-lg font-semibold")
                ui.button(
                    icon="refresh",
                    on_click=refresh_table,
                ).props("flat round dense")

                ui.button(
                    "Export CSV",
                    icon="download",
                    on_click=export_csv,
                ).props("flat dense").classes("ml-auto")

            table_container = ui.column().classes("w-full")

=======
>>>>>>> origin/main
            await refresh_table()

        # Pagination
        with ui.row().classes("gap-2"):
            async def prev_page():
                if state["offset"] >= state["limit"]:
                    state["offset"] -= state["limit"]
                    await refresh_table()

            async def next_page():
                state["offset"] += state["limit"]
                await refresh_table()

            ui.button("← Previous", on_click=prev_page).props("flat dense")
            ui.button("Next →", on_click=next_page).props("flat dense")
