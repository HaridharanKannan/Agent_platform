"""Documents page: upload, index, search, delete."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

from nicegui import ui, app, events

from config import settings, BASE_DIR
from rag.ingestion import ingestion_pipeline
from rag.retrieval import retriever
from audit.audit_logger import audit_logger
from database.init_db import get_connection


def _require_auth():
    if not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return False
    return True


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
async def _list_documents(workspace: str) -> list[dict]:
    async with get_connection() as db:
        cur = await db.execute(
            """SELECT doc_id, filename, file_type, file_size, indexed, chunk_count, created_at
               FROM documents WHERE workspace = ?
               ORDER BY created_at DESC""",
            (workspace,),
        )
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@ui.page("/documents")
async def documents_page():
<<<<<<< HEAD
    from ui.dashboard import require_panel, nav_bar
    if not require_panel("documents"):
        return

=======
    if not _require_auth():
        return

    from ui.dashboard import nav_bar
>>>>>>> origin/main
    nav_bar("documents")

    user_id = app.storage.user.get("user_id", 0)
    workspace = app.storage.user.get("workspace", "default")
    session_id = app.storage.user.get("session_id", "")

    docs_data: list[dict] = []
    status_msg = None
    table_ref = None

    with ui.column().classes("w-full p-6 gap-4"):
        ui.label("Document Management").classes("text-2xl font-bold text-gray-800")

<<<<<<< HEAD
        _help("Document Management", [
            "Upload files here to make their content searchable by agents via RAG.",
            "Supported formats: PDF, TXT, DOCX, CSV, MD — drag and drop multiple files at once.",
            "After upload, the platform splits each file into chunks and indexes them for semantic search.",
            "Use Search Documents to verify the right content surfaces for your queries before enabling RAG on an agent.",
            "Delete a document to remove it from the index — changes take effect immediately.",
        ], tips=[
            "Large PDFs (> 100 pages) take 30-60 seconds to index — wait for the 'Indexed' status.",
            "If search results are poor, try uploading a cleaner version of the file (less boilerplate/headers).",
            "Organise documents into collections in RAG Studio for more targeted retrieval.",
        ])

=======
>>>>>>> origin/main
        # Upload section
        with ui.card().classes("w-full"):
            ui.label("Upload Documents").classes("text-lg font-semibold mb-3")
            ui.label(
                "Supported formats: PDF, DOCX, TXT, Markdown (.md)"
            ).classes("text-sm text-gray-500 mb-3")

            status_msg = ui.label("").classes("text-sm text-blue-600")
            upload_progress = ui.linear_progress(value=0).classes("w-full hidden")

            async def handle_upload(e: events.UploadEventArguments):
                filename = e.name
                content = e.content.read()

                upload_progress.classes(remove="hidden")
                upload_progress.value = 0.3
                status_msg.text = f"Uploading {filename}…"

                # Save file to documents storage
                doc_dir = BASE_DIR / settings.storage.documents / workspace
                doc_dir.mkdir(parents=True, exist_ok=True)

                suffix = Path(filename).suffix.lower()
                doc_id = str(uuid.uuid4())
                save_path = doc_dir / f"{doc_id}{suffix}"

                with open(save_path, "wb") as f:
                    f.write(content)

                upload_progress.value = 0.6
                status_msg.text = f"Indexing {filename}…"

                result = await ingestion_pipeline.ingest_file(
                    file_path=save_path,
                    user_id=user_id,
                    workspace=workspace,
                    doc_id=doc_id,
                )

                upload_progress.value = 1.0
                upload_progress.classes(add="hidden")
                upload_progress.value = 0

                if result["success"]:
                    status_msg.text = (
                        f"✓ {filename} indexed successfully ({result['chunks']} chunks)"
                    )
                    status_msg.classes("text-green-600")
                    await audit_logger.log(
                        "document.upload",
                        {"filename": filename, "doc_id": doc_id},
                        user_id=user_id,
                        session_id=session_id,
                    )
                    await refresh_table()
                else:
                    status_msg.text = f"✗ {result.get('error', 'Unknown error')}"
                    status_msg.classes("text-red-600")

            ui.upload(
                label="Choose files or drag & drop",
                on_upload=handle_upload,
                multiple=True,
                auto_upload=True,
            ).classes("w-full").props("accept='.pdf,.docx,.txt,.md'")

        # Search section
        with ui.card().classes("w-full"):
            ui.label("Search Documents").classes("text-lg font-semibold mb-2")
            ui.label(
                "Searches across all RAG Studio collections. "
                "Index documents via RAG Studio → Collections to make them appear here."
            ).classes("text-xs text-gray-400 mb-2")
            search_results = ui.column().classes("w-full gap-2")

            with ui.row().classes("w-full gap-2 items-end"):
                search_input = ui.input(
                    label="Search query",
                    placeholder="Enter search terms…",
                ).classes("flex-1").props("outlined dense")

                async def do_search():
                    query = search_input.value.strip()
                    if not query:
                        return
                    search_results.clear()
                    with search_results:
                        ui.label("Searching…").classes("text-gray-400 text-sm")

                    results = await retriever.search_unified(query=query, workspace=workspace)
                    search_results.clear()

                    if not results:
                        with search_results:
                            ui.label("No results found.").classes("text-gray-400 text-sm")
                        return

                    with search_results:
                        for r in results:
                            with ui.card().classes("w-full bg-blue-50"):
                                with ui.row().classes("items-center gap-2"):
                                    ui.chip(
                                        f"Score: {r['score']:.2f}", color="blue"
                                    ).props("dense outline")
                                    ui.label(r["source"]).classes("text-sm font-medium")
                                ui.label(r["content"][:300] + ("…" if len(r["content"]) > 300 else "")).classes(
                                    "text-sm text-gray-700 mt-1"
                                )

                ui.button("Search", icon="search", on_click=do_search).classes(
                    "bg-blue-600 text-white"
                ).props("dense")

            search_input.on("keydown.enter", do_search)

        # Documents table
        with ui.card().classes("w-full"):
            with ui.row().classes("items-center gap-2 mb-3"):
                ui.label("Indexed Documents").classes("text-lg font-semibold")
                refresh_btn = ui.button(
                    icon="refresh",
                    on_click=lambda: asyncio.ensure_future(refresh_table()),
                ).props("flat round dense")

            table_container = ui.column().classes("w-full")

            async def refresh_table():
                nonlocal docs_data
                docs_data = await _list_documents(workspace)
                table_container.clear()

                if not docs_data:
                    with table_container:
                        ui.label("No documents indexed yet.").classes("text-gray-400 text-sm")
                    return

                columns = [
                    {"name": "filename", "label": "Filename", "field": "filename", "sortable": True},
                    {"name": "file_type", "label": "Type", "field": "file_type"},
                    {"name": "file_size", "label": "Size", "field": "file_size_kb"},
                    {"name": "chunk_count", "label": "Chunks", "field": "chunk_count"},
                    {"name": "created_at", "label": "Uploaded", "field": "created_at"},
                    {"name": "actions", "label": "Actions", "field": "doc_id"},
                ]
                rows = [
                    {
                        **d,
                        "file_size_kb": f"{d['file_size'] / 1024:.1f} KB",
                        "created_at": d["created_at"][:16],
                    }
                    for d in docs_data
                ]

                with table_container:
                    tbl = ui.table(
                        columns=columns, rows=rows, row_key="doc_id"
                    ).classes("w-full")

                    tbl.add_slot(
                        "body-cell-actions",
                        """
                        <q-td :props="props">
                            <q-btn flat dense icon="delete" color="red"
                                @click="$emit('delete', props.row.doc_id)" />
                        </q-td>
                        """,
                    )
                    tbl.on("delete", lambda e: asyncio.ensure_future(delete_doc(e.args)))

            async def delete_doc(doc_id: str):
                await ingestion_pipeline.delete_document(doc_id, workspace)
                await audit_logger.log(
                    "document.delete",
                    {"doc_id": doc_id},
                    user_id=user_id,
                    session_id=session_id,
                )
                ui.notify("Document deleted.", type="positive")
                await refresh_table()

            await refresh_table()
