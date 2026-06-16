"""RAG Studio — Production-Grade Retrieval Engineering Platform.

Routes:
    /rag        Main studio (tabbed)
    /rag/test   Quick retrieval test (redirect to Retrieval Lab tab)
"""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from nicegui import ui, app, events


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
# ── Shared helpers ────────────────────────────────────────────────────────────

def _card_stat(label: str, value: str, icon: str, color: str = "blue"):
    colors = {
        "blue": ("bg-blue-50", "text-blue-600"),
        "green": ("bg-green-50", "text-green-600"),
        "purple": ("bg-purple-50", "text-purple-600"),
        "orange": ("bg-orange-50", "text-orange-600"),
        "teal": ("bg-teal-50", "text-teal-600"),
    }
    bg, ic = colors.get(color, colors["blue"])
    with ui.card().classes(f"flex-1 min-w-36 {bg} border-0 p-3"):
        with ui.row().classes("items-center gap-2"):
            ui.icon(icon, size="1.6rem").classes(ic)
            with ui.column().classes("gap-0"):
                ui.label(value).classes("text-xl font-bold text-gray-800")
                ui.label(label).classes("text-xs text-gray-500")


def _section(title: str, icon: str = ""):
    with ui.row().classes("items-center gap-2 mb-2"):
        if icon:
            ui.icon(icon, size="1.2rem").classes("text-blue-600")
        ui.label(title).classes("text-base font-semibold text-gray-700")


CHUNKING_STRATEGIES = ["fixed", "recursive", "semantic", "markdown", "code", "html", "json"]
RETRIEVAL_METHODS   = ["similarity", "mmr", "hybrid", "multi_query"]
INDEX_STRATEGIES    = ["dense", "bm25", "hybrid"]
RERANKERS           = ["none", "cross_encoder", "bge_reranker", "cohere", "jina"]
TOKENIZERS          = ["whitespace", "tiktoken", "sentencepiece", "huggingface"]
LOCAL_MODELS        = [
    "all-MiniLM-L6-v2", "all-mpnet-base-v2",
    "BAAI/bge-small-en-v1.5", "BAAI/bge-base-en-v1.5", "BAAI/bge-large-en-v1.5",
    "multilingual-e5-small", "multilingual-e5-base", "multilingual-e5-large",
    "nomic-embed-text", "intfloat/e5-small-v2", "intfloat/e5-base-v2",
]
PROVIDERS = ["local", "ollama", "openai", "azure_openai", "cohere", "voyageai", "jina", "custom"]

# ── Pipeline templates ────────────────────────────────────────────────────────
# Each template has ready-to-use settings tuned for a specific document type.
# The embedding model defaults to nomic-embed-text (ollama) when available,
# falling back to the first registered model otherwise.
_PIPELINE_TEMPLATES = [
    {
        "id":          "api_docs",
        "icon":        "code",
        "color":       "blue",
        "name":        "API Docs & Function Search",
        "tagline":     "Sphinx HTML, Javadoc, Doxygen — find functions by name or description",
        "description": (
            "Best for: API reference HTML, SDK docs, auto-generated code documentation.\n"
            "Uses HTML-aware chunking (one chunk per function), hybrid retrieval so "
            "exact function names are found even when they don't match semantically, "
            "and nomic-embed-text for long-context understanding."
        ),
        "chunking_strategy": "html",
        "chunk_size":        1024,
        "chunk_overlap":     64,
        "embedding_model":   "nomic-embed-text",
        "embedding_provider":"ollama",
        "retrieval_method":  "hybrid",
        "vector_weight":     0.4,
        "top_k":             10,
        "reranker":          "none",
        "preferred_method":  "hybrid",
    },
    {
        "id":          "general_docs",
        "icon":        "menu_book",
        "color":       "green",
        "name":        "General Documents (PDF / DOCX / TXT)",
        "tagline":     "Reports, manuals, articles — semantic understanding",
        "description": (
            "Best for: PDFs, Word docs, text files, knowledge bases.\n"
            "Recursive chunking respects paragraph structure. "
            "MMR retrieval ensures diverse results instead of near-duplicate paragraphs."
        ),
        "chunking_strategy": "recursive",
        "chunk_size":        768,
        "chunk_overlap":     96,
        "embedding_model":   "nomic-embed-text",
        "embedding_provider":"ollama",
        "retrieval_method":  "mmr",
        "vector_weight":     0.6,
        "top_k":             8,
        "reranker":          "none",
        "preferred_method":  "",
    },
    {
        "id":          "source_code",
        "icon":        "terminal",
        "color":       "purple",
        "name":        "Source Code Search",
        "tagline":     "Python, JS, C++, Java — find functions and classes",
        "description": (
            "Best for: .py, .js, .ts, .cpp, .java source files.\n"
            "Code-aware chunking splits at function/class boundaries. "
            "Hybrid retrieval catches both exact identifiers (BM25) and "
            "semantic concepts (dense)."
        ),
        "chunking_strategy": "code",
        "chunk_size":        512,
        "chunk_overlap":     32,
        "embedding_model":   "nomic-embed-text",
        "embedding_provider":"ollama",
        "retrieval_method":  "hybrid",
        "vector_weight":     0.4,
        "top_k":             8,
        "reranker":          "none",
        "preferred_method":  "hybrid",
    },
    {
        "id":          "markdown_wiki",
        "icon":        "edit_note",
        "color":       "teal",
        "name":        "Markdown / Wiki / README",
        "tagline":     "Documentation sites, wikis, GitHub READMEs",
        "description": (
            "Best for: .md files, MkDocs, Docusaurus, Confluence exports.\n"
            "Markdown-aware chunking splits at headings so each section stays "
            "intact. Similarity search works well for structured prose."
        ),
        "chunking_strategy": "markdown",
        "chunk_size":        768,
        "chunk_overlap":     64,
        "embedding_model":   "nomic-embed-text",
        "embedding_provider":"ollama",
        "retrieval_method":  "similarity",
        "vector_weight":     0.6,
        "top_k":             6,
        "reranker":          "none",
        "preferred_method":  "",
    },
    {
        "id":          "structured_data",
        "icon":        "table_chart",
        "color":       "orange",
        "name":        "Structured Data (JSON / CSV / XLSX)",
        "tagline":     "Config files, datasets, spreadsheets",
        "description": (
            "Best for: JSON records, CSV rows, Excel sheets.\n"
            "JSON chunker keeps records intact. "
            "Hybrid retrieval lets you search both by field values (BM25) "
            "and meaning (dense)."
        ),
        "chunking_strategy": "json",
        "chunk_size":        512,
        "chunk_overlap":     0,
        "embedding_model":   "nomic-embed-text",
        "embedding_provider":"ollama",
        "retrieval_method":  "hybrid",
        "vector_weight":     0.3,
        "top_k":             8,
        "reranker":          "none",
        "preferred_method":  "",
    },
    {
        "id":          "multilingual",
        "icon":        "language",
        "color":       "pink",
        "name":        "Multilingual Documents",
        "tagline":     "Documents in multiple languages (non-English)",
        "description": (
            "Best for: documents in French, German, Chinese, Japanese, etc.\n"
            "multilingual-e5 is trained on 100+ languages and adds the correct "
            "'passage:' / 'query:' prefix automatically. "
            "Use similarity or hybrid depending on content."
        ),
        "chunking_strategy": "recursive",
        "chunk_size":        512,
        "chunk_overlap":     64,
        "embedding_model":   "multilingual-e5-base",
        "embedding_provider":"local",
        "retrieval_method":  "hybrid",
        "vector_weight":     0.5,
        "top_k":             8,
        "reranker":          "none",
        "preferred_method":  "",
    },
    {
        "id":          "fast_keyword",
        "icon":        "bolt",
        "color":       "yellow",
        "name":        "Fast Keyword Search (Offline / No GPU)",
        "tagline":     "Quick setup, no Ollama needed, keyword-first",
        "description": (
            "Best for: when you don't have Ollama or GPU, or need very fast indexing.\n"
            "all-MiniLM-L6-v2 runs locally on CPU with no setup. "
            "BM25-heavy hybrid gives decent results for keyword-style queries. "
            "Quality is lower than nomic but works offline immediately."
        ),
        "chunking_strategy": "recursive",
        "chunk_size":        384,
        "chunk_overlap":     48,
        "embedding_model":   "all-MiniLM-L6-v2",
        "embedding_provider":"local",
        "retrieval_method":  "hybrid",
        "vector_weight":     0.3,
        "top_k":             8,
        "reranker":          "none",
        "preferred_method":  "",
    },
    {
        "id":          "multimodal_rich_docs",
        "icon":        "auto_stories",
        "color":       "indigo",
        "name":        "Rich Documents with Images & Tables (Multimodal)",
        "tagline":     "PDF / DOCX / PPTX containing diagrams, charts, tables",
        "description": (
            "Best for: engineering reports, slide decks, manuals with embedded images and tables.\n"
            "The platform automatically calls a vision model (llava via Ollama) to describe each "
            "embedded image. Tables are extracted as Markdown. "
            "Text + image descriptions + tables are all embedded together into searchable chunks.\n"
            "Requires: Ollama running with llava pulled  (ollama pull llava).\n"
            "Falls back to text-only if llava is unavailable — no hard failure."
        ),
        "chunking_strategy": "recursive",
        "chunk_size":        1024,
        "chunk_overlap":     128,
        "embedding_model":   "nomic-embed-text",
        "embedding_provider":"ollama",
        "retrieval_method":  "similarity",
        "vector_weight":     0.6,
        "top_k":             8,
        "reranker":          "cross_encoder",
        "preferred_method":  "",
    },
    {
        "id":          "image_gallery",
        "icon":        "image_search",
        "color":       "cyan",
        "name":        "Image Gallery / Diagrams / Screenshots",
        "tagline":     "PNG, JPG, WEBP, TIFF — search by image content",
        "description": (
            "Best for: screenshots, engineering diagrams, CAD images, UI mockups, "
            "photos with labels.\n"
            "Each image becomes one RAG chunk: the vision model (llava) generates a rich "
            "text description covering all visible text, shapes, labels, and spatial layout. "
            "That description is embedded and made searchable.\n"
            "Requires: Ollama running with llava pulled  (ollama pull llava).\n"
            "Falls back to filename + metadata if llava is unavailable."
        ),
        "chunking_strategy": "fixed",
        "chunk_size":        2048,
        "chunk_overlap":     0,
        "embedding_model":   "nomic-embed-text",
        "embedding_provider":"ollama",
        "retrieval_method":  "similarity",
        "vector_weight":     0.7,
        "top_k":             6,
        "reranker":          "none",
        "preferred_method":  "",
    },
]

# ── Parameter help text ───────────────────────────────────────────────────────
_PARAM_HELP = {
    "chunking": {
        "fixed":     "Split into equal-size windows. Simple but may cut mid-sentence.",
        "recursive": "Split at paragraphs then sentences. Best for prose and PDFs.",
        "semantic":  "Split where topic changes. Slow but most meaningful boundaries.",
        "markdown":  "Split at headings (##, ###). Keeps sections intact.",
        "code":      "Split at function/class boundaries. Best for source code.",
        "html":      "Split per HTML tag/section. Best for Sphinx API docs.",
        "json":      "Split per JSON record or object. Best for structured data.",
    },
    "retrieval": {
        "similarity": "Pure semantic (cosine distance). Good for natural language.",
        "hybrid":     "Semantic + keyword (BM25) fusion. Best for technical content with exact names.",
        "mmr":        "Diverse results — prevents returning near-duplicate chunks.",
        "multi_query":"Expands query into variants. Good for vague or short queries.",
    },
    "chunk_size": (
        "Characters per chunk. Smaller = more precise retrieval. Larger = more context per result.\n"
        "Multimodal tip: use 1024+ so image descriptions stay together with related text."
    ),
    "overlap":    "Characters shared between adjacent chunks. Prevents losing context at boundaries (~10-15% of chunk size).",
    "top_k":      "How many chunks to retrieve. More = broader coverage, slower. Use 8-10 for hybrid.",
    "vector_weight": (
        "Hybrid only: fraction for dense search (0.4 = 40% dense, 60% BM25).\n"
        "Lower = more keyword influence. Use 0.3-0.4 for function names/IDs, 0.6-0.7 for prose."
    ),
}


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Overview
# ─────────────────────────────────────────────────────────────────────────────

async def _tab_overview():
    from rag.monitor import rag_monitor

    _section("Platform Summary", "dashboard")
    stats = await rag_monitor.get_platform_summary()

    with ui.row().classes("w-full gap-3 flex-wrap"):
        _card_stat("Pipelines",   str(stats["pipelines"]),   "account_tree",  "blue")
        _card_stat("Collections", str(stats["collections"]), "storage",       "green")
        _card_stat("Documents",   str(stats["documents"]),   "description",   "purple")
        _card_stat("Chunks",      str(stats["chunks"]),      "view_list",     "orange")
        _card_stat("Queries",     str(stats["queries"]),     "manage_search", "teal")
        _card_stat("Models",      str(stats["models"]),      "model_training","blue")

    ui.separator().classes("my-3")
    _section("24-Hour Query Stats", "query_stats")
    qstats = await rag_monitor.get_query_stats(hours=24)
    with ui.row().classes("w-full gap-3 flex-wrap"):
        _card_stat("Queries (24h)",    str(qstats["total_queries"]),         "forum",     "blue")
        _card_stat("Avg Latency",      f"{qstats['avg_latency_ms']} ms",     "speed",     "green")
        _card_stat("Max Latency",      f"{qstats['max_latency_ms']} ms",     "slow_motion_video", "orange")
        _card_stat("Avg Results",      str(qstats["avg_results"]),           "format_list_numbered", "purple")

    if qstats["by_method"]:
        ui.separator().classes("my-3")
        _section("Queries by Retrieval Method", "bar_chart")
        with ui.row().classes("gap-2 flex-wrap"):
            for method, count in qstats["by_method"].items():
                ui.chip(f"{method}: {count}", color="blue").props("outline")

    ui.separator().classes("my-3")
    _section("Architecture Overview", "architecture")
    with ui.card().classes("w-full bg-gray-50 text-gray-900"):
        ui.markdown("""
**RAG Studio Architecture**

```
Document Input
      │
      ▼
┌─────────────────────────────────────────────────┐
│                 RAG PIPELINE                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │
│  │ Chunking │→ │Embedding │→ │   Indexing   │  │
│  │ Strategy │  │  Model   │  │Dense/BM25/   │  │
│  └──────────┘  └──────────┘  │   Hybrid     │  │
└─────────────────────────────┴──────────────────┘
                                       │
                                       ▼
                              ┌────────────────┐
                              │   ChromaDB     │
                              │ + BM25 Index   │
                              └────────────────┘
                                       │
                              ┌────────┴────────┐
                              │  Query Engine   │
                              │Similarity/MMR/  │
                              │Hybrid/MultiQuery│
                              └────────┬────────┘
                                       │
                              ┌────────▼────────┐
                              │   Reranker      │
                              │Cross-Enc/BGE/..│
                              └────────────────┘
```
        """).classes("text-xs font-mono")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Pipelines
# ─────────────────────────────────────────────────────────────────────────────

async def _tab_pipelines(user_id: int):
    from rag.pipeline_manager import pipeline_manager
    from rag.embedding_registry import embedding_registry

    _section("RAG Pipelines", "account_tree")

    # ── Guidelines panel ──────────────────────────────────────────────────────
    with ui.card().classes("w-full mb-3 bg-blue-50 border border-blue-200"):
        with ui.expansion("Pipeline Guidelines — What settings should I use?",
                          icon="help_outline").classes("w-full"):
            with ui.column().classes("w-full gap-3 pt-2 px-1"):
                ui.markdown("""
**Step 1 — Pick a template below** (recommended for most users).
Templates are pre-tuned for common document types. You can always adjust settings later.

---

**Step 2 — Choose your embedding model**

| Model | Provider | Best for | Notes |
|---|---|---|---|
| `nomic-embed-text` | Ollama | Everything | Long context (8192 tokens), best quality locally |
| `multilingual-e5-base` | local | Non-English docs | 100+ languages, no GPU needed |
| `BAAI/bge-large-en-v1.5` | local | English only | High quality, no Ollama needed |
| `all-MiniLM-L6-v2` | local | Fast/offline | CPU-only, lower quality, no setup |
| `text-embedding-3-small` | OpenAI | Best quality | Requires API key, costs money |

---

**Step 3 — Choose your retrieval method**

| Method | Use when |
|---|---|
| **hybrid** | Searching technical names, function names, IDs, codes — BM25 + semantic |
| **similarity** | Natural language questions about prose/knowledge |
| **mmr** | Long documents where results tend to be near-duplicates |
| **multi_query** | Short or vague queries that need expansion |

---

**Step 4 — Multimodal documents (images inside PDFs, standalone images)**

The platform **automatically** handles multimodal content — no special config needed.

| File type | What happens automatically |
|---|---|
| `.pdf` with embedded images | Each image is described by a vision LLM; tables → Markdown |
| `.docx` with embedded images | Images described; Word tables → Markdown; comments extracted |
| `.pptx` | Slide text + tables + images described, per slide |
| `.png` `.jpg` `.webp` `.tiff` etc. | The entire file is described by the vision LLM → one RAG chunk |

**Requirement:** Ollama must be running with a vision model pulled:
```
ollama pull llava
```
If llava is unavailable, ingestion falls back to text-only / filename metadata — **no error**.

The vision model is set globally in Settings → RAG → `vision_model` (default: `llava`).
Use the **"Rich Documents with Images & Tables"** or **"Image Gallery"** templates for these files.

---

**Key rules**
- Change embedding model → **must re-index** the collection (existing vectors become invalid)
- Change retrieval method / vector_weight → **no re-index needed**
- Change chunking → **must re-index**
- `vector_weight` in hybrid: lower = more keyword influence
  → use **0.3–0.4** for technical names/IDs, **0.6–0.7** for natural language prose
- Chunk overlap: use ~10–15% of chunk size (e.g. overlap=64 for size=512)
- For multimodal: use **larger chunks (1024+)** so image descriptions don't get split from their context
""").classes("text-sm")

    # ── Template pipelines ────────────────────────────────────────────────────
    with ui.card().classes("w-full mb-3"):
        with ui.expansion("Create from Template  (Recommended for beginners)",
                          icon="auto_awesome", value=True).classes("w-full"):
            ui.label(
                "One-click pipeline creation tuned for your document type. "
                "You can rename and adjust after creation."
            ).classes("text-xs text-gray-500 mb-2")

            # Resolve best available nomic/e5 model for templates that need it
            _reg_all = await embedding_registry.list_models()
            _reg_map: dict[str, str] = {}  # model_name → provider
            for m in _reg_all:
                _reg_map[m["model_name"]] = m.get("provider", "local")

            def _resolve_model(preferred_name: str, preferred_prov: str) -> tuple[str, str]:
                """Use the template's preferred model if registered, else fallback."""
                if preferred_name in _reg_map:
                    return preferred_name, _reg_map[preferred_name]
                # Fallback to first registered or hardcoded default
                if _reg_all:
                    m = _reg_all[0]
                    return m["model_name"], m.get("provider", "local")
                return preferred_name, preferred_prov

            _tmpl_colors = {
                "blue":   ("bg-blue-50",   "text-blue-700",   "border-blue-200"),
                "green":  ("bg-green-50",  "text-green-700",  "border-green-200"),
                "purple": ("bg-purple-50", "text-purple-700", "border-purple-200"),
                "teal":   ("bg-teal-50",   "text-teal-700",   "border-teal-200"),
                "orange": ("bg-orange-50", "text-orange-700", "border-orange-200"),
                "pink":   ("bg-pink-50",   "text-pink-700",   "border-pink-200"),
                "yellow": ("bg-yellow-50", "text-yellow-700", "border-yellow-200"),
                "indigo": ("bg-indigo-50", "text-indigo-700", "border-indigo-200"),
                "cyan":   ("bg-cyan-50",   "text-cyan-700",   "border-cyan-200"),
            }

            with ui.row().classes("w-full gap-2 flex-wrap"):
                for tmpl in _PIPELINE_TEMPLATES:
                    bg, tc, bc = _tmpl_colors.get(tmpl["color"],
                                                   ("bg-gray-50", "text-gray-700", "border-gray-200"))
                    with ui.card().classes(
                        f"w-72 {bg} border {bc} cursor-pointer hover:shadow-md"
                    ):
                        with ui.column().classes("gap-1 p-1"):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon(tmpl["icon"], size="1.3rem").classes(tc)
                                ui.label(tmpl["name"]).classes(f"font-semibold text-sm {tc}")
                            ui.label(tmpl["tagline"]).classes("text-xs text-gray-500")
                            ui.separator().classes("my-1")
                            # Settings preview chips
                            with ui.row().classes("gap-1 flex-wrap"):
                                for badge, val in [
                                    ("chunk", tmpl["chunking_strategy"]),
                                    ("model", tmpl["embedding_model"].split("/")[-1][:16]),
                                    ("retrieval", tmpl["retrieval_method"]),
                                ]:
                                    ui.chip(
                                        f"{badge}: {val}", color="grey"
                                    ).props("outline dense").classes("text-xs")

                            async def _create_from_template(t=tmpl):
                                em, prov = _resolve_model(
                                    t["embedding_model"], t["embedding_provider"]
                                )
                                rc = {
                                    "top_k":         t["top_k"],
                                    "vector_weight": t["vector_weight"],
                                }
                                await pipeline_manager.create(
                                    name               = t["name"],
                                    description        = t["description"].split("\n")[0],
                                    chunking_strategy  = t["chunking_strategy"],
                                    chunking_config    = {
                                        "chunk_size":    t["chunk_size"],
                                        "chunk_overlap": t["chunk_overlap"],
                                    },
                                    embedding_model    = em,
                                    embedding_provider = prov,
                                    retrieval_method   = t["retrieval_method"],
                                    retrieval_config   = rc,
                                    reranker           = t["reranker"],
                                    owner_id           = user_id,
                                )
                                ui.notify(
                                    f"Pipeline '{t['name']}' created", type="positive"
                                )
                                await refresh()

                            with ui.row().classes("justify-end mt-1"):
                                ui.button(
                                    "Use this", icon="add_circle",
                                    on_click=_create_from_template,
                                ).props("flat dense").classes(f"{tc} text-xs")

    # ── Load registered embedding models from DB ──────────────────────────────
    # Maps display label → (model_name, provider)
    registered = await embedding_registry.list_models()
    # Build option labels: "nomic-embed-text (ollama · 768d)"
    _model_meta: dict[str, dict] = {}   # label → {model_name, provider}
    _model_labels: list[str] = []
    for m in registered:
        prov = m.get("provider", "local")
        dim  = m.get("dimensions", 0)
        lbl  = f"{m['model_name']}  [{prov}  {dim}d]"
        _model_meta[lbl] = {"model_name": m["model_name"], "provider": prov,
                             "config": m.get("config", "{}")}
        _model_labels.append(lbl)
    # Fall back to hardcoded list if registry is empty
    if not _model_labels:
        _model_labels = LOCAL_MODELS
        for ml in LOCAL_MODELS:
            _model_meta[ml] = {"model_name": ml, "provider": "local", "config": "{}"}

    _default_label = _model_labels[0] if _model_labels else "all-MiniLM-L6-v2"

    # Create pipeline form (advanced — use templates above for most cases)
    with ui.card().classes("w-full mb-3"):
        with ui.expansion("Create Custom Pipeline (Advanced)", icon="tune").classes("w-full"):
            with ui.column().classes("w-full gap-2 pt-2"):
                ui.label(
                    "Tip: start from a template above and use the Edit button to adjust settings."
                ).classes("text-xs text-gray-400 italic")

                with ui.row().classes("w-full gap-2"):
                    name_inp = ui.input("Pipeline Name *").props("outlined dense").classes("flex-1")
                    desc_inp = ui.input("Description").props("outlined dense").classes("flex-1")

                # Chunking row with hint
                with ui.column().classes("w-full gap-0"):
                    with ui.row().classes("items-center gap-1 mb-1"):
                        ui.label("Chunking").classes("text-xs font-semibold text-gray-600")
                        ui.icon("help_outline", size="1rem").classes("text-gray-400").tooltip(
                            "How documents are split into pieces before embedding.\n"
                            "html=API docs  code=source files  recursive=PDFs/text  markdown=.md files"
                        )
                    with ui.row().classes("w-full gap-2 flex-wrap"):
                        chunk_sel   = ui.select(
                            CHUNKING_STRATEGIES, label="Strategy", value="recursive"
                        ).props("outlined dense").classes("w-36")
                        size_inp    = ui.number(
                            "Chunk Size", value=512, min=64, max=8192
                        ).props("outlined dense").classes("w-28").tooltip(
                            _PARAM_HELP["chunk_size"]
                        )
                        overlap_inp = ui.number(
                            "Overlap", value=64, min=0, max=512
                        ).props("outlined dense").classes("w-24").tooltip(
                            _PARAM_HELP["overlap"]
                        )
                        tok_sel     = ui.select(
                            TOKENIZERS, label="Tokenizer", value="whitespace"
                        ).props("outlined dense").classes("w-36")

                    # Dynamic hint based on selected chunking strategy
                    chunk_hint = ui.label("").classes("text-xs text-blue-500 italic mt-0.5")
                    def _update_chunk_hint(_e=None):
                        chunk_hint.set_text(
                            _PARAM_HELP["chunking"].get(chunk_sel.value, "")
                        )
                    chunk_sel.on("update:model-value", _update_chunk_hint)
                    _update_chunk_hint()

                # Embedding row with hint
                with ui.column().classes("w-full gap-0"):
                    with ui.row().classes("items-center gap-1 mb-1"):
                        ui.label("Embedding Model").classes("text-xs font-semibold text-gray-600")
                        ui.icon("help_outline", size="1rem").classes("text-gray-400").tooltip(
                            "The model that converts text into vectors.\n"
                            "nomic-embed-text (Ollama) = best quality, needs Ollama running.\n"
                            "all-MiniLM-L6-v2 (local) = works offline with no setup.\n"
                            "IMPORTANT: changing this model requires re-indexing the collection."
                        )
                    with ui.row().classes("w-full gap-2 flex-wrap"):
                        _init_prov = _model_meta.get(_default_label, {}).get("provider", "local")
                        em_sel   = ui.select(
                            _model_labels,
                            label="Embedding Model",
                            value=_default_label,
                        ).props("outlined dense use-input input-debounce=0").classes("w-80")
                        prov_sel = ui.select(
                            PROVIDERS, label="Provider", value=_init_prov
                        ).props("outlined dense").classes("w-32")
                        idx_sel  = ui.select(
                            INDEX_STRATEGIES, label="Index Strategy", value="dense"
                        ).props("outlined dense").classes("w-28")

                    def _on_model_change(_e=None):
                        meta = _model_meta.get(em_sel.value or "", {})
                        if meta.get("provider"):
                            prov_sel.value = meta["provider"]

                    em_sel.on("update:model-value", lambda _e: _on_model_change())

                # Retrieval row with hint
                with ui.column().classes("w-full gap-0"):
                    with ui.row().classes("items-center gap-1 mb-1"):
                        ui.label("Retrieval").classes("text-xs font-semibold text-gray-600")
                        ui.icon("help_outline", size="1rem").classes("text-gray-400").tooltip(
                            "How indexed chunks are matched to queries.\n"
                            "hybrid = best for technical names/IDs (BM25 + semantic).\n"
                            "similarity = best for natural language questions.\n"
                            "Changing retrieval method does NOT require re-indexing."
                        )
                    with ui.row().classes("w-full gap-2 flex-wrap"):
                        ret_sel  = ui.select(
                            RETRIEVAL_METHODS, label="Retrieval Method", value="similarity"
                        ).props("outlined dense").classes("w-36")
                        topk_inp = ui.number(
                            "Top-K", value=5, min=1, max=50
                        ).props("outlined dense").classes("w-20").tooltip(
                            _PARAM_HELP["top_k"]
                        )
                        rr_sel   = ui.select(
                            RERANKERS, label="Reranker", value="none"
                        ).props("outlined dense").classes("w-36")

                    retrieval_hint = ui.label("").classes("text-xs text-blue-500 italic mt-0.5")
                    def _update_ret_hint(_e=None):
                        retrieval_hint.set_text(
                            _PARAM_HELP["retrieval"].get(ret_sel.value, "")
                        )
                    ret_sel.on("update:model-value", _update_ret_hint)
                    _update_ret_hint()

                async def create_pipeline():
                    n = name_inp.value.strip()
                    if not n:
                        ui.notify("Name is required", type="negative"); return
                    # Resolve actual model_name from the display label
                    sel_label  = em_sel.value or _default_label
                    meta       = _model_meta.get(sel_label, {})
                    model_name = meta.get("model_name") or sel_label
                    provider   = prov_sel.value or meta.get("provider", "local")
                    await pipeline_manager.create(
                        name=n, description=desc_inp.value.strip(),
                        chunking_strategy=chunk_sel.value,
                        chunking_config={"chunk_size": int(size_inp.value),
                                         "chunk_overlap": int(overlap_inp.value)},
                        tokenizer=tok_sel.value,
                        embedding_model=model_name,
                        embedding_provider=provider,
                        index_strategy=idx_sel.value,
                        retrieval_method=ret_sel.value,
                        retrieval_config={"top_k": int(topk_inp.value)},
                        reranker=rr_sel.value,
                        owner_id=user_id,
                    )
                    ui.notify(f"Pipeline '{n}' created", type="positive")
                    name_inp.value = desc_inp.value = ""
                    await refresh()

                ui.button("Create Pipeline", icon="add", on_click=create_pipeline
                           ).classes("bg-blue-600 text-white").props("dense")

    container = ui.column().classes("w-full gap-2")

    async def refresh():
        pipelines = await pipeline_manager.list(owner_id=user_id)
        container.clear()
        with container:
            if not pipelines:
                ui.label("No pipelines yet. Create one above.").classes("text-gray-400")
                return
            for p in pipelines:
                rc   = p.get("retrieval_config") or {}
                prov = p.get("embedding_provider", "local")
                prov_badge = f" [{prov}]" if prov and prov != "local" else ""
                with ui.card().classes("w-full"):
                    with ui.row().classes("items-center gap-3"):
                        ui.icon("account_tree", size="1.4rem").classes("text-blue-500")
                        with ui.column().classes("flex-1 gap-0"):
                            ui.label(p["name"]).classes("font-semibold")
                            _method_color = (
                                "text-green-600" if p["retrieval_method"] == "hybrid"
                                else "text-orange-500" if p["retrieval_method"] == "similarity"
                                else "text-blue-500"
                            )
                            ui.label(
                                f"{p['chunking_strategy']} · "
                                f"{p['embedding_model']}{prov_badge} · "
                                f"{p['retrieval_method']} · top-k {rc.get('top_k', 5)}"
                            ).classes(f"text-xs {_method_color}")
                            if p.get("description"):
                                ui.label(p["description"]).classes("text-xs text-gray-400")

                        # ── Edit all pipeline settings ────────────────────────
                        async def edit_pipeline(pip=p):
                            with ui.dialog() as dlg, ui.card().classes("w-[660px] gap-3"):
                                ui.label(f"Edit Pipeline: {pip['name']}").classes("font-semibold text-base mb-1")

                                _rc = pip.get("retrieval_config") or {}
                                _cc = pip.get("chunking_config") or {}

                                # Name & Description
                                with ui.row().classes("w-full gap-2"):
                                    name_e = ui.input(
                                        "Pipeline Name *", value=pip.get("name", "")
                                    ).props("outlined dense").classes("flex-1")
                                    desc_e = ui.input(
                                        "Description", value=pip.get("description", "")
                                    ).props("outlined dense").classes("flex-1")

                                ui.separator()
                                ui.label("Chunking").classes("text-xs font-semibold text-gray-600")
                                with ui.row().classes("w-full gap-2 flex-wrap"):
                                    chunk_e   = ui.select(
                                        CHUNKING_STRATEGIES, label="Strategy",
                                        value=pip.get("chunking_strategy", "recursive"),
                                    ).props("outlined dense").classes("w-36")
                                    size_e    = ui.number(
                                        "Chunk Size", value=_cc.get("chunk_size", 512),
                                        min=64, max=8192,
                                    ).props("outlined dense").classes("w-28")
                                    overlap_e = ui.number(
                                        "Overlap", value=_cc.get("chunk_overlap", 64),
                                        min=0, max=512,
                                    ).props("outlined dense").classes("w-24")
                                    tok_e     = ui.select(
                                        TOKENIZERS, label="Tokenizer",
                                        value=pip.get("tokenizer", "whitespace"),
                                    ).props("outlined dense").classes("w-36")

                                ui.separator()
                                ui.label("Embedding Model").classes("text-xs font-semibold text-gray-600")
                                _cur_model = pip.get("embedding_model", "")
                                _cur_prov  = pip.get("embedding_provider", "local")
                                _cur_label = next(
                                    (lbl for lbl, m in _model_meta.items()
                                     if m["model_name"] == _cur_model
                                     and m["provider"] == _cur_prov),
                                    _cur_model,
                                )
                                with ui.row().classes("w-full gap-2 flex-wrap"):
                                    em_e   = ui.select(
                                        _model_labels, label="Embedding Model",
                                        value=_cur_label,
                                    ).props("outlined dense use-input input-debounce=0").classes("w-80")
                                    prov_e = ui.select(
                                        PROVIDERS, label="Provider", value=_cur_prov,
                                    ).props("outlined dense").classes("w-32")
                                    idx_e  = ui.select(
                                        INDEX_STRATEGIES, label="Index Strategy",
                                        value=pip.get("index_strategy", "dense"),
                                    ).props("outlined dense").classes("w-28")

                                def _on_em_change(_e=None, _ee=em_e, _pe=prov_e):
                                    meta = _model_meta.get(_ee.value or "", {})
                                    if meta.get("provider"):
                                        _pe.value = meta["provider"]
                                em_e.on("update:model-value", _on_em_change)

                                ui.separator()
                                ui.label("Retrieval").classes("text-xs font-semibold text-gray-600")
                                with ui.row().classes("w-full gap-2 flex-wrap"):
                                    meth_e = ui.select(
                                        RETRIEVAL_METHODS, label="Retrieval Method",
                                        value=pip.get("retrieval_method", "similarity"),
                                    ).props("outlined dense").classes("w-36")
                                    topk_e = ui.number(
                                        "Top-K", value=_rc.get("top_k", 5), min=1, max=50,
                                    ).props("outlined dense").classes("w-20")
                                    vw_e   = ui.number(
                                        "Vector weight (hybrid)",
                                        value=_rc.get("vector_weight", 0.7),
                                        min=0.1, max=0.9, step=0.1,
                                    ).props("outlined dense").classes("w-44")
                                    rr_e   = ui.select(
                                        RERANKERS, label="Reranker",
                                        value=pip.get("reranker", "none"),
                                    ).props("outlined dense").classes("w-36")

                                with ui.row().classes("gap-2 mt-2 justify-end w-full"):
                                    async def save_edit(
                                        d=dlg, pp=pip,
                                        ne=name_e, de=desc_e,
                                        ce=chunk_e, se=size_e, oe=overlap_e, te=tok_e,
                                        ee=em_e, pe=prov_e, ie=idx_e,
                                        me=meth_e, ke=topk_e, ve=vw_e, re=rr_e,
                                    ):
                                        n = (ne.value or "").strip()
                                        if not n:
                                            ui.notify("Name is required", type="negative")
                                            return
                                        sel_label  = ee.value or ""
                                        meta       = _model_meta.get(sel_label, {})
                                        model_name = meta.get("model_name") or sel_label
                                        provider   = pe.value or meta.get("provider", "local")
                                        await pipeline_manager.update(
                                            pp["pipeline_id"],
                                            name=n,
                                            description=(de.value or "").strip(),
                                            chunking_strategy=ce.value,
                                            chunking_config={
                                                "chunk_size":    int(se.value),
                                                "chunk_overlap": int(oe.value),
                                            },
                                            tokenizer=te.value,
                                            embedding_model=model_name,
                                            embedding_provider=provider,
                                            index_strategy=ie.value,
                                            retrieval_method=me.value,
                                            retrieval_config={
                                                "top_k":         int(ke.value),
                                                "vector_weight": float(ve.value),
                                            },
                                            reranker=re.value,
                                        )
                                        d.close()
                                        ui.notify(f"Pipeline '{n}' updated", type="positive")
                                        await refresh()
                                    ui.button("Save", icon="save", on_click=save_edit
                                               ).classes("bg-blue-600 text-white").props("dense")
                                    ui.button("Cancel", on_click=dlg.close).props("flat dense")
                            dlg.open()

                        async def del_p(pid=p["pipeline_id"], pname=p["name"]):
                            await pipeline_manager.delete(pid)
                            ui.notify(f"Deleted '{pname}'", type="positive")
                            await refresh()
                        rr = p.get("reranker", "none")
                        ui.chip(rr, color="teal" if rr != "none" else "grey").props("outline dense")
                        ui.button("Edit", icon="edit", on_click=edit_pipeline
                                   ).props("flat dense").classes("text-blue-500 text-xs")
                        ui.button(icon="delete", on_click=del_p).props("flat round dense"
                                   ).classes("text-red-400")

    await refresh()


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Collections
# ─────────────────────────────────────────────────────────────────────────────

<<<<<<< HEAD
async def _tab_collections(user_id: int, role: str = "viewer"):
    from rag.collection_manager import collection_manager
    from rag.pipeline_manager import pipeline_manager
    _is_admin = role in ("admin", "super_admin")
=======
async def _tab_collections(user_id: int):
    from rag.collection_manager import collection_manager
    from rag.pipeline_manager import pipeline_manager
>>>>>>> origin/main

    with ui.row().classes("items-center gap-2 mb-1"):
        _section("RAG Collections", "storage")
        ui.button(icon="refresh", on_click=lambda: asyncio.create_task(refresh_colls())
                  ).props("flat round dense size=xs").classes("text-gray-400 ml-1").tooltip("Refresh counts")

    pipelines = await pipeline_manager.list(owner_id=user_id)
    if not pipelines:
        ui.label("Create at least one pipeline before creating a collection.").classes("text-orange-500")
        return

    p_options = {p["name"]: p["pipeline_id"] for p in pipelines}

    with ui.card().classes("w-full mb-3"):
        with ui.expansion("Create New Collection", icon="add_circle").classes("w-full"):
            with ui.column().classes("w-full gap-2 pt-2"):
                with ui.row().classes("w-full gap-2"):
                    cname_inp = ui.input("Collection Name *").props("outlined dense").classes("flex-1")
                    cdesc_inp = ui.input("Description").props("outlined dense").classes("flex-1")
                p_sel = ui.select(list(p_options.keys()), label="Pipeline *",
                                  value=list(p_options.keys())[0]).props("outlined dense").classes("w-64")
                acc_sel = ui.select(["private", "internal", "public", "confidential"],
                                    label="Access Level",
                                    value="private").props("outlined dense").classes("w-40")

                async def create_coll():
                    n = cname_inp.value.strip()
                    if not n:
                        ui.notify("Name required", type="negative"); return
                    pid = p_options[p_sel.value]
                    await collection_manager.create(n, pid, cdesc_inp.value.strip(), user_id, acc_sel.value)
                    ui.notify(f"Collection '{n}' created", type="positive")
                    cname_inp.value = cdesc_inp.value = ""
                    await refresh_colls()

                ui.button("Create", icon="add", on_click=create_coll
                           ).classes("bg-blue-600 text-white").props("dense")

    coll_container = ui.column().classes("w-full gap-2")

    async def refresh_colls():
<<<<<<< HEAD
        colls = await collection_manager.list(owner_id=user_id, role=role)
=======
        colls = await collection_manager.list(owner_id=user_id)
>>>>>>> origin/main
        coll_container.clear()
        with coll_container:
            if not colls:
                ui.label("No collections yet.").classes("text-gray-400")
                return
            for c in colls:
                with ui.card().classes("w-full"):
                    with ui.row().classes("items-center gap-3"):
                        ui.icon("storage", size="1.4rem").classes("text-green-500")
                        with ui.column().classes("flex-1 gap-0"):
                            ui.label(c["name"]).classes("font-semibold")
                            ui.label(
                                f"{c['document_count']} docs · {c['chunk_count']} chunks · "
                                f"{c['access_level']} · {c['status']}"
                            ).classes("text-xs text-gray-500")
                            # Embedding model + retrieval strategy
                            em_model  = c.get("index_embedding_model") or c.get("embedding_model") or ""
                            em_prov   = c.get("index_embedding_provider") or c.get("embedding_provider") or ""
                            em_dim    = c.get("embedding_dimensions") or 0
                            preferred = c.get("preferred_retrieval_method") or ""
                            if em_model:
                                dim_str  = f" · {em_dim}d" if em_dim else ""
                                prov_str = f" [{em_prov}]" if em_prov and em_prov != "local" else ""
                                ui.label(
                                    f"{em_model}{prov_str}{dim_str}"
                                ).classes("text-xs text-blue-400 font-mono")
                            if preferred:
                                _ret_color = "text-green-600" if preferred == "hybrid" else "text-blue-500"
                                ui.label(
                                    f"retrieval: {preferred} (enforced)"
                                ).classes(f"text-xs {_ret_color} font-mono")
                        async def open_coll(col=c):
                            await _collection_dialog(col, user_id)
                            await refresh_colls()
                        async def del_c(col=c):
                            await collection_manager.delete(col["collection_id"])
                            try:
                                ui.notify(f"Deleted '{col['name']}'", type="positive")
                            except RuntimeError:
                                pass
                            await refresh_colls()
                        ui.button("Manage", icon="folder_open", on_click=open_coll
                                   ).props("flat dense").classes("text-blue-600")
                        ui.button(icon="delete", on_click=del_c
                                   ).props("flat round dense").classes("text-red-400")

    await refresh_colls()

<<<<<<< HEAD
    # ── Collection Access Management (admin only) ────────────────────────
    if _is_admin:
        ui.separator().classes("my-4")
        with ui.row().classes("items-center gap-2 mb-1"):
            ui.icon("lock", size="1.2rem").classes("text-orange-500")
            ui.label("Collection Access Control").classes("font-semibold text-sm text-gray-700")
            ui.label("(Admin Only — assign collections to agents or users)").classes("text-xs text-gray-400")

        from database.init_db import get_connection

        async def _render_access_panel():
            all_colls = await collection_manager.list()  # admin sees all
            if not all_colls:
                ui.label("No collections.").classes("text-gray-400 text-sm")
                return

            # Fetch all users for the dropdown
            async with get_connection() as db:
                ucur = await db.execute(
                    "SELECT id, username, role FROM users WHERE is_active=1 ORDER BY username"
                )
                all_users = [dict(r) for r in await ucur.fetchall()]

            # Built-in agent ids
            builtin_agents = ["researcher", "coder", "document_agent", "ansa_agent",
                               "animator_agent", "cae_orchestrator"]

            # Fetch custom agents
            async with get_connection() as db:
                acur = await db.execute(
                    "SELECT agent_id, name FROM agent_definitions ORDER BY name"
                )
                custom_agents = [dict(r) for r in await acur.fetchall()]

            agent_options = {a: a for a in builtin_agents}
            agent_options.update({a["name"]: a["agent_id"] for a in custom_agents})

            for coll in all_colls:
                cid = coll["collection_id"]
                with ui.card().classes("w-full mb-2"):
                    with ui.expansion(
                        f"{coll['name']} — {coll.get('access_level','private')}",
                        icon="storage",
                    ).classes("w-full"):
                        # Show current grants
                        grants = await collection_manager.list_access(cid)
                        grants_lbl = ui.label(
                            "No access grants — visible to all admin-owned resource holders." if not grants
                            else f"{len(grants)} access grant(s):"
                        ).classes("text-xs text-gray-500 mb-1")

                        grants_col = ui.column().classes("w-full gap-1 mb-2")

                        async def _refresh_grants(coll_id=cid, gc=grants_col, gl=grants_lbl):
                            g = await collection_manager.list_access(coll_id)
                            gc.clear()
                            with gc:
                                for gr in g:
                                    label = f"{gr['target_type'].upper()}: {gr['target_id']}"
                                    if gr.get("granted_by_name"):
                                        label += f"  (granted by {gr['granted_by_name']})"
                                    with ui.row().classes("items-center gap-2"):
                                        ui.label(label).classes("text-xs flex-1")
                                        async def _revoke(coll_id2=coll_id, tt=gr["target_type"], tid=gr["target_id"], cb=_refresh_grants):
                                            await collection_manager.revoke_access(coll_id2, tt, tid)
                                            ui.notify("Access revoked", type="warning")
                                            await cb()
                                        ui.button(icon="remove_circle", on_click=_revoke
                                                   ).props("flat round dense size=xs").classes("text-red-400")
                            gl.text = (
                                "No access grants." if not g
                                else f"{len(g)} access grant(s):"
                            )

                        with grants_col:
                            for gr in grants:
                                label = f"{gr['target_type'].upper()}: {gr['target_id']}"
                                if gr.get("granted_by_name"):
                                    label += f"  (granted by {gr['granted_by_name']})"
                                with ui.row().classes("items-center gap-2"):
                                    ui.label(label).classes("text-xs flex-1")
                                    async def _revoke_init(coll_id2=cid, tt=gr["target_type"], tid=gr["target_id"], rg=_refresh_grants):
                                        await collection_manager.revoke_access(coll_id2, tt, tid)
                                        ui.notify("Access revoked", type="warning")
                                        await rg()
                                    ui.button(icon="remove_circle", on_click=_revoke_init
                                               ).props("flat round dense size=xs").classes("text-red-400")

                        # Grant UI
                        ui.label("Grant access:").classes("text-xs font-semibold text-gray-600 mt-2")
                        with ui.row().classes("items-center gap-2 flex-wrap"):
                            grant_type = ui.select(
                                {"agent": "Agent", "user": "User"},
                                value="agent", label="Type",
                            ).props("outlined dense").style("width:90px")

                            agent_sel = ui.select(
                                list(agent_options.keys()),
                                label="Agent",
                                value=list(agent_options.keys())[0] if agent_options else None,
                            ).props("outlined dense").style("width:180px")

                            user_sel = ui.select(
                                {u["username"]: str(u["id"]) for u in all_users},
                                label="User",
                                value=all_users[0]["username"] if all_users else None,
                            ).props("outlined dense").style("width:160px")
                            user_sel.visible = False

                            def _toggle_selects(e, ag=agent_sel, us=user_sel):
                                ag.visible = (e.value == "agent")
                                us.visible = (e.value == "user")
                            grant_type.on_value_change(_toggle_selects)

                            async def _grant(
                                coll_id=cid, gt=grant_type, ag=agent_sel, us=user_sel,
                                ao=agent_options, rg=_refresh_grants,
                            ):
                                ttype = gt.value
                                if ttype == "agent":
                                    tid = ao.get(ag.value, ag.value)
                                else:
                                    user_map = {u["username"]: str(u["id"]) for u in all_users}
                                    tid = user_map.get(us.value, str(us.value))
                                await collection_manager.grant_access(
                                    coll_id, ttype, tid, granted_by=user_id
                                )
                                ui.notify(f"Access granted to {ttype}: {tid}", type="positive")
                                await rg()

                            ui.button("Grant", icon="add", on_click=_grant
                                       ).props("dense").classes("bg-green-600 text-white")

        await _render_access_panel()

=======
>>>>>>> origin/main

async def _collection_dialog(coll: dict, user_id: int):
    from rag.collection_manager import collection_manager

    # Browser accept= needs comma-separated extensions; display label uses spaces.
    SUPPORTED_EXTS   = [
        ".pdf", ".docx", ".pptx", ".xlsx", ".xls",
        ".csv", ".txt", ".md", ".json", ".ndjson", ".html", ".htm",
        ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif",
    ]
    SUPPORTED_ACCEPT = ",".join(SUPPORTED_EXTS)          # for <input accept="…">
    SUPPORTED_STR    = " ".join(SUPPORTED_EXTS)           # for the label text

    with ui.dialog() as dlg, ui.card().classes("w-full max-w-2xl"):
        with ui.row().classes("items-center gap-2 mb-3"):
            ui.icon("storage").classes("text-green-500")
            ui.label(coll["name"]).classes("text-lg font-semibold flex-1")
            ui.label(f"Pipeline: {coll['pipeline_id'][:8]}…").classes("text-xs text-gray-400")

        docs_cont = ui.column().classes("w-full gap-1")
        upload_lbl = ui.label("").classes("text-sm text-gray-500 mt-1")

        _IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif"}

        async def _get_thumbnail(doc_id: str) -> str:
            """Fetch the image_b64 thumbnail for an image document from ChromaDB."""
            try:
                client = __import__("chromadb").PersistentClient(
                    path=str(__import__("pathlib").Path(
                        __import__("config").BASE_DIR,
                        __import__("config").settings.storage.vectors,
                    ))
                )
                col = client.get_collection(coll["chroma_name"])
                res = col.get(where={"doc_id": doc_id}, include=["metadatas"])
                metas = res.get("metadatas") or []
                if metas:
                    return metas[0].get("image_b64", "")
            except Exception:
                pass
            return ""

        async def refresh_docs():
            docs = await collection_manager.list_documents(coll["collection_id"])
            docs_cont.clear()
            with docs_cont:
                if not docs:
                    ui.label("No documents yet.").classes("text-gray-400 text-sm")
                    return
                for d in docs:
                    ext = (d.get("file_type") or "").lower()
                    is_img = ext in _IMAGE_EXTS
                    with ui.row().classes("items-center gap-2 py-1 border-b border-gray-100"):
                        if is_img:
                            thumb = await _get_thumbnail(d["doc_id"])
                            if thumb:
                                ui.image(f"data:image/jpeg;base64,{thumb}").style(
                                    "width:40px;height:40px;object-fit:cover;border-radius:4px;"
                                )
                            else:
                                ui.icon("image", size="1.5rem").classes("text-blue-400")
                        else:
                            ui.icon("insert_drive_file", size="1rem").classes("text-gray-400")
                        with ui.column().classes("flex-1 gap-0"):
                            ui.label(d["filename"]).classes("text-sm")
                            if is_img:
                                ui.label("image · vision-described").classes("text-xs text-blue-400")
                        ui.label(f"{d['chunk_count']} chunks").classes("text-xs text-gray-400")
                        async def del_doc(dd=d):
                            await collection_manager.delete_document(
                                coll["collection_id"], dd["doc_id"]
                            )
                            ui.notify(f"Removed '{dd['filename']}'", type="positive")
                            await refresh_docs()
                        ui.button(icon="delete", on_click=del_doc
                                   ).props("flat round dense size=xs").classes("text-red-400")

        async def handle_upload(e: events.UploadEventArguments):
            try:
                upload_lbl.text = f"Processing {e.name}…"
            except RuntimeError:
                return  # dialog already closed
            suffix = Path(e.name).suffix.lower()
            if suffix not in SUPPORTED_EXTS:
                upload_lbl.text = f"✗ Unsupported file type: {suffix}"
                ui.notify(f"Unsupported file type '{suffix}'", type="negative")
                return
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(e.content.read())
                tmp_path = Path(tmp.name)
            try:
                result = await collection_manager.ingest_file(
                    coll["collection_id"], tmp_path, e.name, user_id
                )
                if result["success"]:
                    _safe_notify(f"Indexed {e.name} ({result['chunks']} chunks)", "positive")
                    try:
                        upload_lbl.text = f"✓ {e.name}: {result['chunks']} chunks"
                    except RuntimeError:
                        pass
                    await refresh_docs()
                else:
                    _safe_notify(result["error"], "negative")
                    try:
                        upload_lbl.text = f"✗ {result['error']}"
                    except RuntimeError:
                        pass
            finally:
                tmp_path.unlink(missing_ok=True)

        with ui.card().classes("w-full bg-gray-50 mb-2 p-3"):
            ui.label("Upload Documents").classes("font-semibold text-sm mb-1")
            ui.label(f"Supported: {SUPPORTED_STR}").classes("text-xs text-gray-400 mb-1")
            ui.upload(multiple=True, on_upload=handle_upload,
                      label="Drop files here or click to browse"
                      ).classes("w-full").props(f'accept="{SUPPORTED_ACCEPT}"')
            upload_lbl

        # ── Index from HTML docs folder ───────────────────────────────
        with ui.card().classes("w-full bg-blue-50 mb-2 p-3"):
            # Current version badge (async load)
            _cur_ver = await collection_manager.get_current_version(coll["collection_id"])
            with ui.row().classes("items-center gap-2 mb-2 flex-wrap"):
                ui.label("Index HTML Docs Folder").classes("font-semibold text-sm")
                if _cur_ver:
                    ui.badge(
                        f"Active: {_cur_ver['version_label']}",
                        color="green",
                    ).classes("text-xs")
                    ui.label(
                        f"({_cur_ver['file_count']} files, {_cur_ver['chunk_count']} chunks"
                        f" — {_cur_ver['indexed_at'][:10]})"
                    ).classes("text-xs text-gray-400")
                else:
                    ui.badge("Not versioned", color="grey").classes("text-xs")

            ui.label(
                "Point to a folder of Sphinx-generated HTML files (e.g. ANSA API docs). "
                "Uses the rich ToolSpec parser when available — stores typed param lists, "
                "signatures, and example code alongside each chunk."
            ).classes("text-xs text-gray-500 mb-2")

            with ui.grid(columns=2).classes("w-full gap-2"):
                folder_inp  = ui.input(
                    label="Docs root path",
                    placeholder=r"C:\...\generated",
                ).classes("w-full")
                pattern_inp = ui.input(label="File pattern", value="*.html").classes("w-full")
                version_inp = ui.input(
                    label="Version label (optional)",
                    placeholder="e.g. ANSA v23.0",
                ).classes("w-full")
                notes_inp   = ui.input(
                    label="Notes (optional)",
                    placeholder="Initial indexing / upgrade from v22",
                ).classes("w-full")

            with ui.row().classes("items-center gap-3 mt-1"):
                clear_chk = ui.checkbox(
                    "Full update — clear all existing HTML docs first",
                    value=False,
                )

            with ui.row().classes("w-full items-center gap-2 mt-1"):
                folder_progress = ui.linear_progress(value=0, show_value=False).classes("flex-1")
                folder_pct_lbl  = ui.label("").classes("text-xs text-gray-500 w-20 text-right")
            folder_log = ui.log(max_lines=12).classes(
                "w-full h-28 text-xs font-mono bg-white border rounded mt-1"
            )
            with ui.row().classes("gap-2 mt-1"):
                folder_btn = ui.button("Index Folder", icon="folder_special").classes(
                    "bg-blue-600 text-white"
                )
                ver_hist_btn = ui.button("Version History", icon="history").props(
                    "flat dense"
                ).classes("text-blue-600")

            def _safe_notify(msg: str, ntype: str = "info") -> None:
                try:
                    ui.notify(msg, type=ntype)
                except RuntimeError:
                    logger.warning(f"[rag_studio] notify skipped (dialog closed): {msg}")

            def _safe_push(log_widget, msg: str) -> None:
                try:
                    log_widget.push(msg)
                except RuntimeError:
                    pass

            def _safe_props(widget, *args, **kwargs) -> None:
                try:
                    widget.props(*args, **kwargs)
                except RuntimeError:
                    pass

            async def _index_folder() -> None:
                import asyncio
                from tasks.task_manager import task_manager
                path     = folder_inp.value.strip()
                pattern  = pattern_inp.value.strip() or "*.html"
                ver      = version_inp.value.strip()
                notes    = notes_inp.value.strip()
                do_clear = clear_chk.value
                if not path:
                    ui.notify("Enter a docs root path", type="negative")
                    return
                docs_root = Path(path)
                if not docs_root.exists():
                    ui.notify(f"Path not found: {path}", type="negative")
                    return

                task_id = task_manager.create(
                    name    = f"HTML index: {docs_root.name}" + (f" [{ver}]" if ver else ""),
                    type    = "rag_html_index",
                    user_id = user_id,
                    meta    = {"collection": coll["name"], "folder": str(docs_root),
                               "pattern": pattern, "version": ver,
                               "clear_first": do_clear},
                )
                folder_log.clear()
                folder_progress.set_value(0)
                folder_pct_lbl.text = "Starting..."

                def _on_html_progress(current: int, total: int) -> None:
                    task_manager.update(task_id,
                        progress=current / total if total else 0,
                        current=current, total=total)
                    try:
                        folder_progress.set_value(current / total)
                        folder_pct_lbl.text = f"{current} / {total}"
                        folder_log.push(f"  {current}/{total} files processed")
                    except RuntimeError:
                        pass

                async def _run():
                    await collection_manager.ingest_html_docs_bg(
                        task_id, coll["collection_id"], docs_root, pattern, user_id,
                        clear_first=do_clear,
                        version_label=ver,
                        notes=notes,
                    )

                asyncio.create_task(_run())
                ui.notify(
                    "HTML indexing started in background — "
                    "watch the Dashboard for live progress.",
                    type="info",
                )

            folder_btn.on("click", _index_folder)

            async def _show_version_history() -> None:
                versions = await collection_manager.list_versions(coll["collection_id"])
                with ui.dialog() as vdlg, ui.card().classes("w-full max-w-3xl"):
                    with ui.row().classes("items-center gap-2 mb-3"):
                        ui.icon("history").classes("text-blue-500")
                        ui.label(f"Version History — {coll['name']}").classes(
                            "text-base font-semibold flex-1"
                        )
                    if not versions:
                        ui.label(
                            "No versions recorded yet. "
                            "Set a version label in the Index form and run indexing."
                        ).classes("text-gray-400 text-sm")
                    else:
                        cols = [
                            {"name": "label",   "label": "Version",   "field": "version_label", "align": "left"},
                            {"name": "date",    "label": "Indexed",   "field": "indexed_at",    "align": "left"},
                            {"name": "files",   "label": "Files",     "field": "file_count"},
                            {"name": "chunks",  "label": "Chunks",    "field": "chunk_count"},
                            {"name": "active",  "label": "Active",    "field": "is_current"},
                            {"name": "path",    "label": "Docs Path", "field": "docs_path",     "align": "left"},
                            {"name": "notes",   "label": "Notes",     "field": "notes",         "align": "left"},
                        ]
                        rows = [
                            {
                                "version_label": v["version_label"] or "(unlabelled)",
                                "indexed_at":    v["indexed_at"][:16],
                                "file_count":    v["file_count"],
                                "chunk_count":   v["chunk_count"],
                                "is_current":    "YES" if v["is_current"] else "",
                                "docs_path":     v["docs_path"],
                                "notes":         v["notes"] or "",
                            }
                            for v in versions
                        ]
                        ui.table(
                            columns=cols, rows=rows, row_key="indexed_at"
                        ).classes("w-full text-xs")
                    ui.button("Close", on_click=vdlg.close).props("flat").classes("mt-3")
                vdlg.open()

            ver_hist_btn.on("click", _show_version_history)

        # ── Index any folder (all supported types) ────────────────────
        with ui.card().classes("w-full bg-green-50 mb-2 p-3"):
            ui.label("Index Folder").classes("font-semibold text-sm mb-1")
            ui.label(
                "Index all supported files from a folder. "
                f"Supported: {SUPPORTED_STR} .ndjson"
            ).classes("text-xs text-gray-500 mb-2")
            with ui.grid(columns=2).classes("w-full gap-2"):
                gfolder_inp = ui.input(
                    label="Folder path",
                    placeholder=r"C:\path\to\folder",
                ).classes("w-full")
                with ui.row().classes("items-center gap-2"):
                    grecursive_chk = ui.checkbox("Include sub-folders", value=True)
            with ui.row().classes("w-full items-center gap-2 mt-1"):
                gfolder_progress = ui.linear_progress(value=0, show_value=False).classes("flex-1")
                gfolder_pct_lbl  = ui.label("").classes("text-xs text-gray-500 w-20 text-right")
            gfolder_log = ui.log(max_lines=12).classes(
                "w-full h-28 text-xs font-mono bg-white border rounded mt-1"
            )
            gfolder_btn = ui.button("Index Folder", icon="folder_open").classes(
                "bg-green-600 text-white mt-1"
            )

            async def _index_generic_folder() -> None:
                import asyncio
                from tasks.task_manager import task_manager
                path = gfolder_inp.value.strip()
                if not path:
                    ui.notify("Enter a folder path", type="negative")
                    return
                folder_root = Path(path)
                if not folder_root.exists():
                    ui.notify(f"Path not found: {path}", type="negative")
                    return

                task_id = task_manager.create(
                    name    = f"Index folder: {folder_root.name}",
                    type    = "rag_index",
                    user_id = user_id,
                    meta    = {"collection": coll["name"], "folder": str(folder_root),
                               "recursive": grecursive_chk.value},
                )
                gfolder_log.clear()
                gfolder_progress.set_value(0)
                gfolder_pct_lbl.text = "Starting…"

                def _on_progress(current: int, total: int) -> None:
                    task_manager.update(task_id,
                        progress=current / total if total else 0,
                        current=current, total=total)
                    try:
                        gfolder_progress.set_value(current / total)
                        gfolder_pct_lbl.text = f"{current} / {total}"
                        gfolder_log.push(f"  {current}/{total} files processed")
                    except RuntimeError:
                        pass

                async def _run():
                    await collection_manager.ingest_folder_bg(
                        task_id, coll["collection_id"], folder_root,
                        recursive=grecursive_chk.value, user_id=user_id,
                    )

                asyncio.create_task(_run())
                ui.notify(
                    f"Indexing started in background — "
                    f"watch the Dashboard for live progress.",
                    type="info",
                )

            gfolder_btn.on("click", _index_generic_folder)

        with ui.row().classes("items-center gap-2 mb-1"):
            ui.label("Indexed Documents").classes("font-semibold text-sm")
            ui.button(icon="refresh", on_click=refresh_docs).props("flat round dense size=xs")
        await refresh_docs()
        ui.button("Close", on_click=dlg.close).props("flat").classes("mt-3 self-end")

    dlg.open()
    while dlg.value:
        await asyncio.sleep(0.5)


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Embedding Models
# ─────────────────────────────────────────────────────────────────────────────

async def _tab_embeddings():
    from rag.embedding_registry import embedding_registry

    _section("Embedding Model Registry", "model_training")

    # ── project models directory banner ─────────────────────────────────────
    from config import settings as _cfg, BASE_DIR as _BASE_DIR
    from pathlib import Path as _P
    _models_abs = str(_P(_BASE_DIR) / (_cfg.embeddings.local_models_dir or "storage/models"))
    _offline_txt = "OFFLINE MODE ON" if _cfg.embeddings.offline_mode else "downloads once, then offline"
    with ui.card().classes("w-full mb-3 bg-blue-50 border-blue-200 border"):
        with ui.row().classes("items-center gap-3 p-2 flex-wrap"):
            ui.icon("folder_special", size="1.4rem").classes("text-blue-600 flex-shrink-0")
            with ui.column().classes("flex-1 gap-0"):
                ui.label("Embedding Models Directory (project-local)").classes(
                    "text-sm font-semibold text-blue-800"
                )
                ui.label(
                    "Models are stored inside this project. "
                    "First use downloads from HuggingFace and saves here. "
                    "All subsequent uses load from disk — no internet needed."
                ).classes("text-xs text-blue-600")
                ui.label(_models_abs).classes("text-xs font-mono text-blue-700 mt-0.5")
            ui.badge(
                _offline_txt,
                color="red" if _cfg.embeddings.offline_mode else "green"
            ).classes("text-xs flex-shrink-0")

    with ui.card().classes("w-full mb-3"):
        with ui.expansion("Register Model", icon="add_circle").classes("w-full"):
            with ui.column().classes("w-full gap-3 pt-2"):

                # ── source toggle ──────────────────────────────────────────
                with ui.card().classes("w-full bg-gray-50 p-3"):
                    ui.label("Model Source").classes("text-xs font-bold text-gray-500 uppercase mb-2")
                    source_tabs = ui.tabs().classes("text-sm")
                    with source_tabs:
                        src_local  = ui.tab("Local Path",      icon="folder")
                        src_hub    = ui.tab("HuggingFace Hub", icon="cloud_download")
                        src_ollama = ui.tab("Ollama",          icon="smart_toy")

                    with ui.tab_panels(source_tabs, value=src_local).classes("w-full pt-2"):

                        # ── OPTION 1: Local Path ───────────────────────────
                        with ui.tab_panel(src_local):
                            with ui.card().classes("w-full bg-green-50 border-green-200 border p-3 mb-2"):
                                with ui.row().classes("items-start gap-2"):
                                    ui.icon("check_circle", size="1rem").classes("text-green-600 mt-0.5")
                                    ui.label(
                                        "Fully offline — model files must already be on disk. "
                                        "No internet required. Recommended for corporate environments."
                                    ).classes("text-xs text-green-800")
                            path_inp = ui.input(
                                "Model folder path *",
                                placeholder=r"C:\models\all-MiniLM-L6-v2  or  /opt/models/bge-small-en-v1.5",
                            ).props("outlined dense").classes("w-full")
                            ui.label(
                                "Tip: download on an internet machine with  "
                                "python -c \"from sentence_transformers import SentenceTransformer; "
                                "SentenceTransformer('all-MiniLM-L6-v2').save('C:/models/all-MiniLM-L6-v2')\""
                            ).classes("text-xs text-gray-500 mt-1")

                        # ── OPTION 2: HuggingFace Hub ──────────────────────
                        with ui.tab_panel(src_hub):
                            with ui.card().classes("w-full bg-yellow-50 border-yellow-200 border p-3 mb-2"):
                                with ui.row().classes("items-start gap-2"):
                                    ui.icon("wifi", size="1rem").classes("text-yellow-600 mt-0.5")
                                    ui.label(
                                        "Downloads on first use from huggingface.co, "
                                        "then caches locally. Requires internet on first load only."
                                    ).classes("text-xs text-yellow-800")
                            mn_inp = ui.select(
                                LOCAL_MODELS,
                                label="Model Name (HuggingFace Hub ID)",
                                value="all-MiniLM-L6-v2",
                            ).props("outlined dense use-input input-debounce=0").classes("w-full")
                            ui.label(
                                "You can type any valid HF model ID, e.g. sentence-transformers/all-MiniLM-L6-v2"
                            ).classes("text-xs text-gray-500 mt-1")

                        # ── OPTION 3: Ollama ───────────────────────────────
                        with ui.tab_panel(src_ollama):
                            with ui.card().classes("w-full bg-purple-50 border-purple-200 border p-3 mb-2"):
                                with ui.row().classes("items-start gap-2"):
                                    ui.icon("smart_toy", size="1rem").classes("text-purple-600 mt-0.5")
                                    ui.label(
                                        "Uses Ollama running locally. Pull an embedding model first: "
                                        "ollama pull nomic-embed-text"
                                    ).classes("text-xs text-purple-800")

                            ollama_url_inp = ui.input(
                                "Ollama base URL",
                                value="http://localhost:11434",
                            ).props("outlined dense").classes("w-full mb-2")

                            # Model picker — populated from Ollama /api/tags
                            ollama_model_opts: list = []
                            ollama_model_sel = ui.select(
                                [], label="Pulled model *",
                                value=None,
                            ).props("outlined dense use-input input-debounce=0").classes("w-full")

                            ollama_status = ui.label("").classes("text-xs text-gray-500")

                            async def _load_ollama_models() -> None:
                                import httpx
                                url = (ollama_url_inp.value or "http://localhost:11434").rstrip("/")
                                try:
                                    async with httpx.AsyncClient(timeout=5) as c:
                                        r = await c.get(f"{url}/api/tags")
                                        data = r.json()
                                    pulled = [m["name"] for m in data.get("models", [])]
                                    if not pulled:
                                        ollama_status.text = "No models found. Run: ollama pull nomic-embed-text"
                                        return
                                    ollama_model_opts.clear()
                                    ollama_model_opts.extend(pulled)
                                    ollama_model_sel.options = pulled
                                    ollama_model_sel.value   = pulled[0]
                                    ollama_status.text = f"{len(pulled)} model(s) available"
                                    ui.notify("Ollama models loaded", type="positive")
                                except Exception as exc:
                                    ollama_status.text = f"Cannot reach Ollama: {exc}"

                            async def _detect_dims() -> None:
                                model = ollama_model_sel.value
                                if not model:
                                    ui.notify("Select a model first", type="warning"); return
                                url = (ollama_url_inp.value or "http://localhost:11434").rstrip("/")
                                import httpx
                                try:
                                    async with httpx.AsyncClient(timeout=30) as c:
                                        r = await c.post(
                                            f"{url}/api/embeddings",
                                            json={"model": model, "prompt": "test"},
                                        )
                                        if r.status_code == 200:
                                            vec = r.json().get("embedding", [])
                                            if vec:
                                                dim_inp.value  = len(vec)
                                                en_inp.value   = en_inp.value or model
                                                prov_sel2.value = "ollama"
                                                ollama_status.text = f"Detected: {len(vec)} dimensions"
                                                ui.notify(f"Dimensions detected: {len(vec)}", type="positive")
                                                return
                                    ollama_status.text = f"Embed test failed (status {r.status_code})"
                                except Exception as exc:
                                    ollama_status.text = f"Error: {exc}"

                            with ui.row().classes("gap-2 mt-1"):
                                ui.button("Load models", icon="refresh",
                                          on_click=_load_ollama_models).props("flat dense").classes("text-purple-600")
                                ui.button("Detect dimensions", icon="straighten",
                                          on_click=_detect_dims).props("flat dense").classes("text-blue-600")
                            ollama_status

                            # Recommended models info
                            with ui.card().classes("w-full bg-gray-50 p-2 mt-2"):
                                ui.label("Recommended embedding models:").classes("text-xs font-semibold text-gray-600 mb-1")
                                for name_, dim_, size_ in [
                                    ("nomic-embed-text",  "768d",  "274 MB"),
                                    ("mxbai-embed-large", "1024d", "669 MB"),
                                    ("bge-large",         "1024d", "1.2 GB"),
                                    ("all-minilm",        "384d",  " 46 MB"),
                                ]:
                                    with ui.row().classes("items-center gap-2"):
                                        ui.label(f"ollama pull {name_}").classes("text-xs font-mono text-purple-700 flex-1")
                                        ui.label(f"{dim_}  {size_}").classes("text-xs text-gray-400")

                # ── common fields ──────────────────────────────────────────
                with ui.row().classes("w-full gap-2 flex-wrap items-end"):
                    en_inp    = ui.input("Display Name *").props("outlined dense").classes("flex-1 min-w-40")
                    prov_sel2 = ui.select(PROVIDERS, label="Provider",
                                          value="local").props("outlined dense").classes("w-36")
                    dim_inp   = ui.number("Dimensions", value=384, min=64, max=4096).props("outlined dense").classes("w-28")
                    maxt_inp  = ui.number("Max Tokens",  value=512, min=32, max=32768).props("outlined dense").classes("w-28")

                async def register_model():
                    n = en_inp.value.strip()
                    if not n:
                        ui.notify("Display name required", type="negative"); return

                    # Determine model_name, provider, and config from active tab
                    # NiceGUI returns tab names as strings — compare with str, not tab object
                    _src = source_tabs.value  # e.g. "Local Path", "Ollama", "HuggingFace Hub"

                    if _src == "Local Path":
                        raw_path = path_inp.value.strip()
                        if not raw_path:
                            ui.notify("Model folder path required for Local Path option", type="negative")
                            return
                        import os as _os
                        if not _os.path.exists(raw_path):
                            ui.notify(f"Path not found: {raw_path}", type="warning")
                        model_name_val = _os.path.basename(raw_path.rstrip("/\\"))
                        cfg_extra      = {"model_path": raw_path}

                    elif _src == "Ollama":
                        model_name_val = (ollama_model_sel.value or "").strip()
                        if not model_name_val:
                            ui.notify("Select an Ollama model first", type="negative"); return
                        prov_sel2.value = "ollama"
                        base_url_val    = (ollama_url_inp.value or "http://localhost:11434").strip()
                        cfg_extra       = {"base_url": base_url_val}
                        if not en_inp.value.strip():
                            en_inp.value = model_name_val

                    else:  # HuggingFace Hub
                        model_name_val = mn_inp.value or "all-MiniLM-L6-v2"
                        cfg_extra      = {}

                    await embedding_registry.register(
                        name=en_inp.value.strip() or model_name_val,
                        provider=prov_sel2.value,
                        model_name=model_name_val,
                        dimensions=int(dim_inp.value),
                        max_tokens=int(maxt_inp.value),
                        config=cfg_extra,
                    )
                    ui.notify(f"Registered '{en_inp.value.strip() or model_name_val}'", type="positive")
                    en_inp.value = ""
                    if _src == "Local Path":
                        path_inp.value = ""
                    await refresh_models()

                ui.button("Register", icon="add", on_click=register_model
                           ).classes("bg-blue-600 text-white").props("dense")

    bench_ids: list = []
    model_container = ui.column().classes("w-full gap-2")

    async def refresh_models():
        nonlocal bench_ids
        bench_ids.clear()
        models = await embedding_registry.list_models()
        model_container.clear()
        with model_container:
            if not models:
                with ui.row().classes("items-center gap-2"):
                    ui.icon("info", color="blue")
                    ui.label("No models registered. Click 'Register Model' or restart to seed defaults.").classes("text-gray-400")
                return
            for m in models:
                bdata = {}
                try:
                    bdata = json.loads(m.get("benchmark_data", "{}") or "{}")
                except Exception:
                    pass
                with ui.card().classes("w-full"):
                    with ui.row().classes("items-center gap-3"):
                        ui.icon("memory", size="1.4rem").classes(
                            "text-green-500" if m["is_enabled"] else "text-gray-400"
                        )
                        with ui.column().classes("flex-1 gap-0"):
                            with ui.row().classes("items-center gap-2"):
                                ui.label(m["name"]).classes("font-semibold")
                                mcfg = {}
                                try:
                                    mcfg = json.loads(m.get("config", "{}") or "{}")
                                except Exception:
                                    pass
                                if m["provider"] == "ollama":
                                    ui.badge("ollama", color="purple").classes("text-xs")
                                elif mcfg.get("model_path"):
                                    ui.badge("local path", color="green").classes("text-xs")
                                else:
                                    ui.badge("HF hub", color="blue").classes("text-xs")
                            ui.label(
                                f"{m['provider']} · {m['model_name']} · "
                                f"dim={m['dimensions']} · max={m['max_tokens']} tokens"
                            ).classes("text-xs text-gray-500")
                            if mcfg.get("model_path"):
                                ui.label(f"📁 {mcfg['model_path']}").classes(
                                    "text-xs font-mono text-green-700 truncate max-w-sm"
                                )
                            else:
                                # Show where it will be auto-saved on first use
                                _bname = m["model_name"].split("/")[-1]
                                _save_path = str(
                                    _P(_BASE_DIR) /
                                    (_cfg.embeddings.local_models_dir or "storage/models") /
                                    _bname
                                )
                                ui.label(f"📁 {_save_path}").classes(
                                    "text-xs font-mono text-gray-400 truncate max-w-sm"
                                )
                            if bdata.get("latency_ms"):
                                ui.label(
                                    f"Latency: {bdata['latency_ms']}ms · "
                                    f"Throughput: {bdata.get('throughput',0)} docs/s"
                                ).classes("text-xs text-blue-400")

                        async def toggle_m(mid=m["model_id"], en=m["is_enabled"]):
                            await embedding_registry.set_enabled(mid, not en)
                            await refresh_models()

                        async def test_m(mid=m["model_id"]):
                            result = await embedding_registry.test_model(mid)
                            if result["success"]:
                                ui.notify(
                                    f"✓ {result['dimensions']}d · {result['latency_ms']}ms",
                                    type="positive"
                                )
                            else:
                                ui.notify(f"Error: {result['error']}", type="negative")

                        async def del_m(mid=m["model_id"], mname=m["name"]):
                            await embedding_registry.delete(mid)
                            ui.notify(f"Removed '{mname}'", type="positive")
                            await refresh_models()

                        ui.button(
                            "Disable" if m["is_enabled"] else "Enable",
                            on_click=toggle_m
                        ).props("flat dense").classes(
                            "text-orange-500" if m["is_enabled"] else "text-green-500"
                        )
                        ui.button("Test", icon="science", on_click=test_m
                                   ).props("flat dense").classes("text-blue-500")
                        ui.checkbox("Bench", on_change=lambda e, mid=m["model_id"]: (
                            bench_ids.append(mid) if e.value else bench_ids.remove(mid)
                            if mid in bench_ids else None
                        ))
                        ui.button(icon="delete", on_click=del_m
                                   ).props("flat round dense").classes("text-red-400")

    await refresh_models()

    ui.separator().classes("my-2")

    async def run_benchmark():
        if not bench_ids:
            ui.notify("Select at least one model to benchmark", type="warning"); return
        ui.notify("Benchmarking…", type="info")
        results = await embedding_registry.benchmark_models(bench_ids)
        with ui.dialog() as bdlg, ui.card().classes("w-full max-w-2xl"):
            ui.label("Benchmark Results").classes("text-lg font-semibold mb-3")
            cols = [
                {"name": "name",        "label": "Model",       "field": "name"},
                {"name": "provider",    "label": "Provider",    "field": "provider"},
                {"name": "dimensions",  "label": "Dims",        "field": "dimensions"},
                {"name": "latency_ms",  "label": "Latency (ms)","field": "latency_ms"},
                {"name": "throughput",  "label": "docs/s",      "field": "throughput"},
                {"name": "storage_kb",  "label": "Storage KB",  "field": "storage_kb"},
            ]
            rows = [
                {k: r.get(k, "—") for k in ("name","provider","dimensions","latency_ms","throughput","storage_kb")}
                for r in results
            ]
            ui.table(columns=cols, rows=rows, row_key="name").classes("w-full text-xs")
            ui.button("Close", on_click=bdlg.close).props("flat").classes("mt-3")
        bdlg.open()
        await refresh_models()

    ui.button("Run Benchmark", icon="speed", on_click=run_benchmark
               ).props("flat dense").classes("text-purple-600")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Chunking Studio
# ─────────────────────────────────────────────────────────────────────────────

async def _tab_chunking():
    from rag.chunking_engine import chunking_engine

    _section("Chunking Studio", "content_cut")

    with ui.row().classes("w-full gap-3 items-start"):
        with ui.column().classes("w-64 gap-2"):
            strat_sel = ui.select(CHUNKING_STRATEGIES, label="Strategy",
                                   value="fixed").props("outlined dense")
            size_inp  = ui.number("Chunk Size", value=512).props("outlined dense")
            olap_inp  = ui.number("Overlap",    value=64).props("outlined dense")
            sim_inp   = ui.number("Semantic Threshold", value=0.5, min=0.0, max=1.0, step=0.05
                                   ).props("outlined dense")
            ui.label("Sample Text:").classes("text-xs text-gray-500 mt-2")
            text_inp  = ui.textarea(placeholder="Paste sample text here…"
                                     ).classes("w-full").props("outlined rows=8")

            async def preview():
                t = text_inp.value.strip()
                if not t:
                    ui.notify("Enter sample text first", type="warning"); return
                cfg = {
                    "chunk_size": int(size_inp.value),
                    "chunk_overlap": int(olap_inp.value),
                    "similarity_threshold": float(sim_inp.value),
                }
                result_cont.clear()
                with result_cont:
                    ui.label("Chunking…").classes("text-gray-400 text-sm")
                preview_result = chunking_engine.preview(t, strat_sel.value, cfg)
                result_cont.clear()
                with result_cont:
                    with ui.row().classes("gap-3 flex-wrap mb-2"):
                        ui.chip(f"Total: {preview_result['total_chunks']}", color="blue")
                        ui.chip(f"Avg size: {preview_result['avg_size']} chars", color="green")
                        ui.chip(f"Min: {preview_result['min_size']}", color="grey")
                        ui.chip(f"Max: {preview_result['max_size']}", color="grey")

                    for i, c in enumerate(preview_result["chunks"], 1):
                        with ui.card().classes("w-full bg-gray-50 text-gray-900"):
                            with ui.row().classes("items-center gap-2 mb-1"):
                                ui.badge(f"#{i}").props("color=blue rounded")
                                ui.label(f"{len(c)} chars").classes("text-xs text-gray-400")
                            ui.label(c[:400] + ("…" if len(c) > 400 else "")
<<<<<<< HEAD
                                      ).style("font-size:.8rem;white-space:pre-wrap;font-family:monospace;color:#111827;")
=======
                                      ).classes("text-sm whitespace-pre-wrap font-mono")
>>>>>>> origin/main
                    if preview_result["total_chunks"] > 5:
                        ui.label(f"… and {preview_result['total_chunks'] - 5} more chunks"
                                  ).classes("text-gray-400 text-sm")

            ui.button("Preview Chunks", icon="visibility", on_click=preview
                       ).classes("bg-blue-600 text-white w-full").props("dense")

        result_cont = ui.column().classes("flex-1 gap-2")
        with result_cont:
            ui.label("Preview will appear here.").classes("text-gray-300")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Index Management
# ─────────────────────────────────────────────────────────────────────────────

<<<<<<< HEAD
async def _tab_index(user_id: int, role: str = "viewer"):
=======
async def _tab_index(user_id: int):
>>>>>>> origin/main
    from rag.collection_manager import collection_manager

    _section("Index Management", "hub")

<<<<<<< HEAD
    colls = await collection_manager.list(owner_id=user_id, role=role)
=======
    colls = await collection_manager.list(owner_id=user_id)
>>>>>>> origin/main
    if not colls:
        ui.label("No collections found.").classes("text-gray-400")
        return

    for c in colls:
        with ui.card().classes("w-full"):
            with ui.row().classes("items-center gap-3"):
                status_color = "text-green-500" if c["status"] == "active" else "text-orange-500"
                ui.icon("storage", size="1.4rem").classes(status_color)
                with ui.column().classes("flex-1 gap-0"):
                    ui.label(c["name"]).classes("font-semibold")
                    ui.label(
                        f"Chunks: {c['chunk_count']} · Docs: {c['document_count']} · "
                        f"Status: {c['status']}"
                    ).classes("text-xs text-gray-500")

                async def rebuild_idx(col=c):
                    result = await collection_manager.rebuild(col["collection_id"])
                    if result["success"]:
                        ui.notify("Collection rebuilt (re-upload documents to re-index)", type="positive")
                    else:
                        ui.notify(f"Rebuild failed: {result['error']}", type="negative")

                ui.button("Rebuild Index", icon="build_circle", on_click=rebuild_idx
                           ).props("flat dense").classes("text-orange-500")

    ui.separator().classes("my-3")
    _section("Index Strategies Guide", "info")
    with ui.card().classes("w-full bg-gray-50 text-gray-900"):
        ui.markdown("""
| Strategy | Description | Best For |
|----------|------------|---------|
| **dense** | ChromaDB HNSW cosine similarity | Semantic queries, conceptual search |
| **bm25** | BM25 keyword matching | Exact keyword search, technical terms |
| **hybrid** | Weighted RRF fusion of dense + BM25 | Best overall — combines both strengths |
        """).classes("text-sm text-gray-900")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Retrieval Lab
# ─────────────────────────────────────────────────────────────────────────────

<<<<<<< HEAD
async def _tab_retrieval_lab(user_id: int, role: str = "viewer"):
=======
async def _tab_retrieval_lab(user_id: int):
>>>>>>> origin/main
    from rag.collection_manager import collection_manager
    from rag.reranker_engine import reranker_engine
    from rag.embedding_registry import embedding_registry

    _section("Retrieval Lab", "manage_search")

<<<<<<< HEAD
    colls = await collection_manager.list(owner_id=user_id, role=role)
=======
    colls = await collection_manager.list(owner_id=user_id)
>>>>>>> origin/main
    if not colls:
        ui.label("No collections. Create a collection and ingest documents first.").classes("text-orange-500")
        return

    coll_opts = {c["name"]: c["collection_id"] for c in colls}
    # Map collection_id → {embedding_model, embedding_provider} from the list JOIN
    _coll_index_model: dict[str, dict] = {
        c["collection_id"]: {
            "model":    c.get("embedding_model", "all-MiniLM-L6-v2") or "all-MiniLM-L6-v2",
            "provider": c.get("embedding_provider", "local") or "local",
        }
        for c in colls
    }

    # Build retrieval model options from registry (for the optional expert override)
    _reg_models = await embedding_registry.list_models()
    _ret_model_opts: dict[str, dict] = {}   # label → {model_name, provider}
    for m in _reg_models:
        prov = m.get("provider", "local")
        dim  = m.get("dimensions", 0)
        lbl  = f"{m['model_name']}  [{prov}  {dim}d]" if dim else f"{m['model_name']}  [{prov}]"
        _ret_model_opts[lbl] = {"model_name": m["model_name"], "provider": prov}
    if not _ret_model_opts:
        for ml in LOCAL_MODELS:
            _ret_model_opts[f"{ml}  [local]"] = {"model_name": ml, "provider": "local"}

    _auto_label = "(Auto — use collection's index model)"
    _ret_model_labels = [_auto_label] + list(_ret_model_opts.keys())

    with ui.row().classes("w-full gap-3 items-start"):
        with ui.column().classes("w-80 gap-2"):
            coll_sel = ui.select(list(coll_opts.keys()), label="Collection",
                                  value=list(coll_opts.keys())[0]).props("outlined dense")

            # Show which embedding model was used to index the selected collection
            _first_cid  = coll_opts[list(coll_opts.keys())[0]]
            _first_info = _coll_index_model.get(_first_cid, {})
            index_model_badge = ui.label(
                f"Index model: {_first_info.get('model','?')}  [{_first_info.get('provider','local')}]"
            ).classes("text-xs text-blue-600 bg-blue-50 rounded px-2 py-0.5 font-mono")

            def _on_coll_change(_e=None):
                cid  = coll_opts.get(coll_sel.value, "")
                info = _coll_index_model.get(cid, {})
                index_model_badge.set_text(
                    f"Index model: {info.get('model','?')}  [{info.get('provider','local')}]"
                )

            coll_sel.on("update:model-value", _on_coll_change)

            meth_sel = ui.select(RETRIEVAL_METHODS, label="Retrieval Method",
                                  value="similarity").props("outlined dense")
            topk_inp = ui.number("Top-K", value=5, min=1, max=20).props("outlined dense")
            rr_sel2  = ui.select(RERANKERS, label="Reranker",
                                  value="none").props("outlined dense")

            ui.separator().classes("my-1")
            ui.label("Query Model Override").classes("text-xs font-semibold text-gray-500 uppercase tracking-wide")
            ui.label("Default: automatically matches the collection's index model. Override only for experimentation.").classes("text-xs text-gray-400")
            ret_model_sel = ui.select(
                _ret_model_labels,
                label="Query Model",
                value=_auto_label,
            ).props("outlined dense use-input input-debounce=0")
            ret_prov_sel = ui.select(
                PROVIDERS, label="Query Provider", value="local"
            ).props("outlined dense")
            ret_prov_sel.set_visibility(False)

            def _on_ret_model_change(_e=None):
                sel = ret_model_sel.value
                if sel == _auto_label:
                    ret_prov_sel.set_visibility(False)
                else:
                    meta = _ret_model_opts.get(sel, {})
                    ret_prov_sel.value = meta.get("provider", "local")
                    ret_prov_sel.set_visibility(True)

            ret_model_sel.on("update:model-value", _on_ret_model_change)

            ui.separator().classes("my-1")
            query_inp = ui.textarea("Query", placeholder="Enter your search query…"
                                     ).classes("w-full").props("outlined rows=4")

            results_store: list = []

            async def run_search():
                q = query_inp.value.strip()
                if not q:
                    ui.notify("Enter a query", type="warning"); return
                cid  = coll_opts[coll_sel.value]
                info = _coll_index_model.get(cid, {})
                trace_cont.clear()
                with trace_cont:
                    ui.label("Searching…").classes("text-gray-400 text-sm")

                # Resolve query model: None = auto (uses collection's index model in backend)
                _ret_sel = ret_model_sel.value
                _qmodel  = None
                _qprov   = None
                if _ret_sel != _auto_label:
                    _meta    = _ret_model_opts.get(_ret_sel, {})
                    _qmodel  = _meta.get("model_name") or _ret_sel.split("[")[0].strip()
                    _qprov   = ret_prov_sel.value or _meta.get("provider", "local")

                import time
                t0   = time.perf_counter()
                hits = await collection_manager.search(
                    cid, q,
                    top_k=int(topk_inp.value),
                    method=meth_sel.value,
                    query_model=_qmodel,
                    query_provider=_qprov,
                )
                retrieve_ms = int((time.perf_counter() - t0) * 1000)
                results_store.clear()
                results_store.extend(hits)

                reranked = hits
                rerank_ms = 0
                if rr_sel2.value != "none":
                    t1 = time.perf_counter()
                    reranked = await reranker_engine.rerank(q, hits, rr_sel2.value)
                    rerank_ms = int((time.perf_counter() - t1) * 1000)

                # Effective model shown in trace (override or auto-detected index model)
                _effective_model = _qmodel or info.get("model", "?")

                trace_cont.clear()
                with trace_cont:
                    with ui.row().classes("gap-2 flex-wrap mb-2"):
                        ui.chip(f"Method: {meth_sel.value}", color="blue").props("outline")
                        ui.chip(f"Embed: {_effective_model}", color="purple").props("outline")
                        ui.chip(f"Retrieve: {retrieve_ms}ms", color="green").props("outline")
                        if rerank_ms:
                            ui.chip(f"Rerank: {rerank_ms}ms", color="orange").props("outline")
                        ui.chip(f"Results: {len(reranked)}", color="teal").props("outline")

                    if not reranked:
                        ui.label("No results found.").classes("text-gray-400")
                        return

                    for i, h in enumerate(reranked, 1):
                        with ui.card().classes("w-full"):
                            with ui.row().classes("items-center gap-2 mb-1"):
                                ui.badge(f"#{i}").props("color=blue rounded")
                                sc = h.get("score", 0)
                                sc_color = "text-green-600" if sc > 0.7 else "text-orange-500" if sc > 0.4 else "text-red-500"
                                ui.label(f"Score: {sc:.4f}").classes(f"text-sm font-mono {sc_color}")
                                if "orig_score" in h:
                                    ui.label(f"(was {h['orig_score']:.4f})").classes("text-xs text-gray-400")
                                ui.label(f"Source: {h.get('source','?')}").classes("text-xs text-gray-400 ml-auto")
                                ui.label(f"Chunk #{h.get('chunk_index',0)}").classes("text-xs text-gray-400")
                            with ui.expansion("Content", icon="text_snippet").classes("w-full"):
<<<<<<< HEAD
                                ui.label(h["content"]).style(
                                    "font-size:.8rem;white-space:pre-wrap;font-family:monospace;"
                                    "background:#f9fafb;color:#111827;padding:8px;"
                                    "border-radius:4px;display:block;width:100%;line-height:1.5;"
                                )
=======
                                ui.label(h["content"]).classes("text-sm whitespace-pre-wrap font-mono bg-gray-50 text-gray-900 p-2 rounded w-full")
>>>>>>> origin/main

            ui.button("Search", icon="search", on_click=run_search
                       ).classes("bg-blue-600 text-white w-full").props("dense")

        trace_cont = ui.column().classes("flex-1 gap-2")
        with trace_cont:
            ui.label("Results will appear here.").classes("text-gray-300")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Reranking Lab
# ─────────────────────────────────────────────────────────────────────────────

<<<<<<< HEAD
async def _tab_reranking_lab(user_id: int, role: str = "viewer"):
=======
async def _tab_reranking_lab(user_id: int):
>>>>>>> origin/main
    from rag.collection_manager import collection_manager
    from rag.reranker_engine import reranker_engine

    _section("Reranking Lab — Before vs After", "compare_arrows")

<<<<<<< HEAD
    colls = await collection_manager.list(owner_id=user_id, role=role)
=======
    colls = await collection_manager.list(owner_id=user_id)
>>>>>>> origin/main
    if not colls:
        ui.label("No collections available.").classes("text-orange-500"); return

    coll_opts = {c["name"]: c["collection_id"] for c in colls}

    coll_sel3 = ui.select(list(coll_opts.keys()), label="Collection",
                           value=list(coll_opts.keys())[0]).props("outlined dense").classes("w-64")
    query_inp3 = ui.textarea("Query").classes("w-full").props("outlined rows=3")
    rr_sel3    = ui.select(
        [r for r in RERANKERS if r != "none"],
        label="Reranker", value="cross_encoder"
    ).props("outlined dense").classes("w-48")
    topk_inp3  = ui.number("Top-K", value=5, min=1, max=20).props("outlined dense").classes("w-24")

    compare_cont = ui.row().classes("w-full gap-3 mt-3")

    async def run_compare():
        q = query_inp3.value.strip()
        if not q:
            ui.notify("Enter a query", type="warning"); return
        cid  = coll_opts[coll_sel3.value]
        hits = await collection_manager.search(cid, q, top_k=int(topk_inp3.value))
        if not hits:
            ui.notify("No results found", type="warning"); return

        comp = await reranker_engine.compare(q, hits, rr_sel3.value)

        compare_cont.clear()
        with compare_cont:
            for label, data in [("Before Reranking", comp["before"]), ("After Reranking", comp["after"])]:
                with ui.column().classes("flex-1"):
                    ui.label(label).classes("font-semibold text-sm mb-2")
                    for h in data:
                        with ui.card().classes("w-full mb-1"):
                            with ui.row().classes("items-center gap-2"):
                                ui.badge(f"#{h['rank']}").props("color=blue rounded")
                                ui.label(f"{h.get('score', 0):.4f}").classes("text-sm font-mono text-blue-600")
                                ui.label(h.get("source", "?")).classes("text-xs text-gray-400 ml-auto")
<<<<<<< HEAD
                            ui.label(h["content"][:120] + "…").style("font-size:.75rem;color:#4b5563;")
=======
                            ui.label(h["content"][:120] + "…").classes("text-xs text-gray-600")
>>>>>>> origin/main

        ui.notify(f"Reranked in {comp['latency_ms']}ms", type="positive")

    ui.button("Compare", icon="compare_arrows", on_click=run_compare
               ).classes("bg-purple-600 text-white").props("dense")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Evaluation Center
# ─────────────────────────────────────────────────────────────────────────────

<<<<<<< HEAD
async def _tab_evaluation(user_id: int, role: str = "viewer"):
=======
async def _tab_evaluation(user_id: int):
>>>>>>> origin/main
    from rag.evaluator import rag_evaluator
    from rag.collection_manager import collection_manager

    _section("Evaluation Center", "fact_check")

<<<<<<< HEAD
    colls    = await collection_manager.list(owner_id=user_id, role=role)
=======
    colls    = await collection_manager.list(owner_id=user_id)
>>>>>>> origin/main
    coll_opts = {c["name"]: c["collection_id"] for c in colls}
    datasets = await rag_evaluator.list_datasets(owner_id=user_id)

    with ui.row().classes("w-full gap-3"):
        # Left: dataset creation
        with ui.column().classes("w-80 gap-2"):
            ui.label("Create Dataset").classes("font-semibold text-sm")
            ds_name  = ui.input("Dataset Name").props("outlined dense")
            _coll_keys = list(coll_opts.keys()) or ["(no collections)"]
            ds_coll  = ui.select(_coll_keys,
                                  label="Target Collection",
                                  value=_coll_keys[0]
                                  ).props("outlined dense")

            async def create_ds():
                n = ds_name.value.strip()
                if not n:
                    ui.notify("Name required", type="negative"); return
                cid = coll_opts.get(ds_coll.value, "")
                await rag_evaluator.create_dataset(n, collection_id=cid, owner_id=user_id)
                ui.notify(f"Dataset '{n}' created", type="positive")
                ds_name.value = ""
                await refresh_eval()

            ui.button("Create Dataset", icon="add", on_click=create_ds
                       ).classes("bg-blue-600 text-white").props("dense")

            ui.separator().classes("my-2")
            ui.label("Add Question to Dataset").classes("font-semibold text-sm")
            if datasets:
                dset_sel = ui.select(
                    {d["name"]: d["dataset_id"] for d in datasets},
                    label="Dataset"
                ).props("outlined dense")
                q_inp  = ui.textarea("Question").props("outlined rows=2").classes("w-full")
                ref_inp = ui.textarea("Reference text (will be matched against retrieved chunks)"
                                       ).props("outlined rows=3").classes("w-full")

                async def add_q():
                    if not q_inp.value.strip():
                        ui.notify("Question required", type="negative"); return
                    dsid = list({d["name"]: d["dataset_id"] for d in datasets}.values())[0]
                    if dset_sel.value:
                        dsid = dset_sel.value
                    await rag_evaluator.add_question(
                        dsid, q_inp.value.strip(),
                        reference_chunks=[ref_inp.value.strip()] if ref_inp.value.strip() else [],
                    )
                    ui.notify("Question added", type="positive")
                    q_inp.value = ref_inp.value = ""
                    await refresh_eval()

                ui.button("Add Question", icon="add", on_click=add_q
                           ).props("flat dense").classes("text-blue-600")
            else:
                ui.label("Create a dataset first.").classes("text-gray-400 text-xs")

        # Right: run evaluation
        with ui.column().classes("flex-1 gap-2"):
            ui.label("Run Evaluation").classes("font-semibold text-sm")
            eval_cont = ui.column().classes("w-full gap-2")

            async def refresh_eval():
                nonlocal datasets
                datasets = await rag_evaluator.list_datasets(owner_id=user_id)
                eval_cont.clear()
                with eval_cont:
                    if not datasets:
                        ui.label("No datasets yet.").classes("text-gray-400"); return
                    for d in datasets:
                        with ui.card().classes("w-full"):
                            with ui.row().classes("items-center gap-2"):
                                ui.label(d["name"]).classes("font-semibold flex-1")
                                ui.label(f"{d['question_count']} questions").classes("text-xs text-gray-400")
                                if coll_opts:
                                    async def run_eval(did=d["dataset_id"], cname=list(coll_opts.keys())[0]):
                                        cid = coll_opts.get(cname, "")
                                        if not cid:
                                            ui.notify("Select a collection first", type="warning"); return
                                        ui.notify("Evaluating…", type="info")
                                        result = await rag_evaluator.evaluate_dataset(did, cid, k=5)
                                        if "error" in result:
                                            ui.notify(result["error"], type="negative"); return
                                        with ui.dialog() as rdlg, ui.card().classes("w-full max-w-lg"):
                                            ui.label("Evaluation Results").classes("text-lg font-semibold mb-2")
                                            metrics = [
                                                ("Recall@5",    f"{result['recall_at_k']:.3f}"),
                                                ("Precision@5", f"{result['precision_at_k']:.3f}"),
                                                ("MRR",         f"{result['mrr']:.3f}"),
                                                ("NDCG@5",      f"{result['ndcg']:.3f}"),
                                                ("Hit Rate",    f"{result['hit_rate']:.3f}"),
                                                ("Avg Latency", f"{result['avg_latency_ms']:.0f}ms"),
                                            ]
                                            with ui.row().classes("flex-wrap gap-2 mb-3"):
                                                for lbl, val in metrics:
                                                    with ui.card().classes("bg-blue-50 p-2"):
                                                        ui.label(val).classes("text-lg font-bold text-blue-700")
                                                        ui.label(lbl).classes("text-xs text-gray-500")
                                            ui.button("Close", on_click=rdlg.close).props("flat")
                                        rdlg.open()

                                    ui.button("Run Eval", icon="play_arrow", on_click=run_eval
                                               ).props("flat dense").classes("text-green-600")

                                async def del_ds(did=d["dataset_id"]):
                                    await rag_evaluator.delete_dataset(did)
                                    ui.notify("Dataset deleted", type="positive")
                                    await refresh_eval()

                                ui.button(icon="delete", on_click=del_ds
                                           ).props("flat round dense").classes("text-red-400")

            await refresh_eval()


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Data Quality
# ─────────────────────────────────────────────────────────────────────────────

<<<<<<< HEAD
async def _tab_data_quality(user_id: int, role: str = "viewer"):
=======
async def _tab_data_quality(user_id: int):
>>>>>>> origin/main
    from rag.collection_manager import collection_manager
    from rag.data_quality import data_quality

    _section("Data Quality Center", "verified")

<<<<<<< HEAD
    colls = await collection_manager.list(owner_id=user_id, role=role)
=======
    colls = await collection_manager.list(owner_id=user_id)
>>>>>>> origin/main
    if not colls:
        ui.label("No collections found.").classes("text-gray-400"); return

    coll_opts = {c["name"]: c["collection_id"] for c in colls}
    coll_sel4 = ui.select(list(coll_opts.keys()), label="Collection",
                           value=list(coll_opts.keys())[0]).props("outlined dense").classes("w-64")

    dq_cont = ui.column().classes("w-full gap-3 mt-2")

    async def run_analysis():
        cid = coll_opts[coll_sel4.value]
        dq_cont.clear()
        with dq_cont:
            ui.label("Analyzing…").classes("text-gray-400 text-sm")
        report = await data_quality.analyze_collection(cid)
        dq_cont.clear()
        with dq_cont:
            qs = report["quality_score"]
            qs_color = "text-green-600" if qs >= 90 else "text-orange-500" if qs >= 70 else "text-red-500"
            with ui.row().classes("gap-3 flex-wrap mb-2"):
                ui.label(f"Quality Score: {qs}%").classes(f"text-2xl font-bold {qs_color}")
                ui.chip(f"Total chunks: {report['total_chunks']}", color="blue").props("outline")
                ui.chip(f"Issues: {len(report['issues'])}", color="orange" if report["issues"] else "green").props("outline")

            if report["issues"]:
                for issue in report["issues"]:
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("warning", color="orange", size="1rem")
                        ui.label(issue).classes("text-sm")
            else:
                with ui.row().classes("items-center gap-2"):
                    ui.icon("check_circle", color="green", size="1rem")
                    ui.label("No issues detected.").classes("text-green-600 text-sm")

            ui.separator().classes("my-2")
            with ui.row().classes("gap-2 flex-wrap"):
                async def fix_empty():
                    n = await data_quality.fix_empty_chunks(cid)
                    ui.notify(f"Removed {n} empty chunks", type="positive")
                    await run_analysis()

                async def fix_dupes():
                    n = await data_quality.fix_duplicates(cid)
                    ui.notify(f"Removed {n} duplicate chunks", type="positive")
                    await run_analysis()

                if report["empty_chunks"]:
                    ui.button(f"Remove {len(report['empty_chunks'])} Empty Chunks",
                               icon="delete_sweep", on_click=fix_empty
                               ).props("flat dense").classes("text-orange-500")
                if report["exact_duplicates"]:
                    ui.button(f"Remove {len(report['exact_duplicates'])} Duplicates",
                               icon="content_copy", on_click=fix_dupes
                               ).props("flat dense").classes("text-orange-500")
                if report["near_duplicates"]:
                    ui.label(f"⚠ {len(report['near_duplicates'])} near-duplicate pairs (manual review recommended)"
                              ).classes("text-orange-500 text-sm self-center")

    with ui.row().classes("gap-2"):
        ui.button("Analyze", icon="analytics", on_click=run_analysis
                   ).classes("bg-blue-600 text-white").props("dense")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Monitoring
# ─────────────────────────────────────────────────────────────────────────────

async def _tab_monitoring():
    from rag.monitor import rag_monitor

    _section("RAG Monitoring", "monitor_heart")

    stats = await rag_monitor.get_query_stats(hours=24)
    with ui.row().classes("w-full gap-3 flex-wrap mb-3"):
        _card_stat("Queries (24h)",  str(stats["total_queries"]),      "forum",     "blue")
        _card_stat("Avg Latency",    f"{stats['avg_latency_ms']} ms",  "speed",     "green")
        _card_stat("Max Latency",    f"{stats['max_latency_ms']} ms",  "slow_motion_video", "orange")
        _card_stat("Avg Results",    str(stats["avg_results"]),         "list",      "purple")

    top_q = await rag_monitor.get_top_queries(limit=10)
    if top_q:
        _section("Top Queries", "trending_up")
        cols = [
            {"name": "query",      "label": "Query",       "field": "query"},
            {"name": "count",      "label": "Count",       "field": "count"},
            {"name": "avg_latency","label": "Avg Lat (ms)","field": "avg_latency"},
        ]
        ui.table(columns=cols, rows=top_q, row_key="query").classes("w-full text-xs")

    ui.separator().classes("my-3")
    _section("Hourly Query Volume (24h)", "timeline")
    series = await rag_monitor.get_hourly_series(hours=24)
    if series:
        labels = [s["hour"][-5:] for s in series]   # HH:00
        values = [s["queries"] for s in series]
        with ui.card().classes("w-full bg-gray-50 p-3"):
            if sum(values) == 0:
                ui.label("No query activity in last 24 hours.").classes("text-gray-400 text-sm")
            else:
                max_v = max(values) or 1
                with ui.row().classes("items-end gap-1 h-24"):
                    for lbl, val in zip(labels, values):
                        pct = int(val / max_v * 100)
                        with ui.column().classes("items-center gap-0"):
                            ui.label(str(val) if val else "").classes("text-xs text-gray-500")
                            ui.element("div").classes(
                                f"w-6 bg-blue-400 rounded-t"
                            ).style(f"height:{max(4, pct)}%;min-height:4px")
                            ui.label(lbl).classes("text-xs text-gray-400")


# ─────────────────────────────────────────────────────────────────────────────
# TAB: Cost Analytics
# ─────────────────────────────────────────────────────────────────────────────

async def _tab_cost():
    from rag.cost_tracker import cost_tracker

    _section("Cost Analytics", "payments")

    summary = await cost_tracker.get_summary(days=30)
    with ui.row().classes("w-full gap-3 flex-wrap mb-3"):
        _card_stat("Total Tokens (30d)", f"{summary['total_tokens']:,}", "numbers",   "blue")
        _card_stat("Total Cost (30d)",   f"${summary['total_cost_usd']:.4f}", "attach_money", "green")
        _card_stat("Events",             str(summary["total_events"]),  "receipt",   "purple")

    if summary["by_event_type"]:
        _section("Cost by Event Type", "category")
        cols = [
            {"name": "type",   "label": "Event",  "field": "type"},
            {"name": "tokens", "label": "Tokens", "field": "tokens"},
            {"name": "cost",   "label": "Cost $",  "field": "cost"},
        ]
        ui.table(columns=cols, rows=summary["by_event_type"], row_key="type").classes("w-full text-xs")

    per_coll = await cost_tracker.get_per_collection(days=30)
    if per_coll:
        ui.separator().classes("my-3")
        _section("Cost per Collection (30d)", "storage")
        cols2 = [
            {"name": "name",     "label": "Collection", "field": "name"},
            {"name": "tokens",   "label": "Tokens",     "field": "tokens"},
            {"name": "cost_usd", "label": "Cost $",     "field": "cost_usd"},
        ]
        ui.table(columns=cols2, rows=per_coll, row_key="name").classes("w-full text-xs")
    else:
        ui.label("No cost events recorded yet. Cost is tracked automatically during embedding and retrieval.").classes("text-gray-400 text-sm mt-2")


# ─────────────────────────────────────────────────────────────────────────────
# Main page
# ─────────────────────────────────────────────────────────────────────────────

@ui.page("/rag")
async def rag_studio_page():
<<<<<<< HEAD
    from ui.dashboard import require_panel
    if not require_panel("rag"):
=======
    if not _require_auth():
>>>>>>> origin/main
        return

    # Fix: dark-mode NiceGUI inherits white text everywhere.
    # Force dark text on any element that has a light pastel background so content
    # is readable regardless of the host theme.
    ui.add_css("""
        .bg-gray-50, .bg-gray-100,
        .bg-blue-50, .bg-green-50, .bg-teal-50, .bg-orange-50,
        .bg-purple-50, .bg-pink-50, .bg-yellow-50,
        .bg-indigo-50, .bg-cyan-50 {
<<<<<<< HEAD
            color: #111827 !important;
=======
            color: #111827 !important;   /* gray-900 */
>>>>>>> origin/main
        }
        .bg-gray-50 *, .bg-gray-100 *,
        .bg-blue-50 *, .bg-green-50 *, .bg-teal-50 *, .bg-orange-50 *,
        .bg-purple-50 *, .bg-pink-50 *, .bg-yellow-50 *,
        .bg-indigo-50 *, .bg-cyan-50 * {
            color: inherit;
        }
<<<<<<< HEAD
        /* Explicit colour values — avoid 'revert' which resolves to white in dark mode */
        .text-gray-900 { color: #111827 !important; }
        .text-gray-800 { color: #1f2937 !important; }
        .text-gray-700 { color: #374151 !important; }
        .text-gray-600 { color: #4b5563 !important; }
        .text-gray-500 { color: #6b7280 !important; }
        .text-gray-400 { color: #9ca3af !important; }
        .text-blue-600  { color: #2563eb !important; }
        .text-blue-700  { color: #1d4ed8 !important; }
        .text-green-600 { color: #16a34a !important; }
        .text-green-700 { color: #15803d !important; }
        .text-teal-600  { color: #0d9488 !important; }
        .text-purple-600{ color: #9333ea !important; }
        .text-orange-500{ color: #f97316 !important; }
        .text-orange-600{ color: #ea580c !important; }
        .text-red-500   { color: #ef4444 !important; }
        .text-red-600   { color: #dc2626 !important; }
        .text-white     { color: #ffffff !important; }
=======
        /* Keep coloured labels/icons readable against their own colour class */
        .text-blue-600, .text-blue-700,
        .text-green-600, .text-green-700,
        .text-teal-600, .text-teal-700,
        .text-purple-600, .text-purple-700,
        .text-orange-500, .text-orange-600,
        .text-pink-600, .text-pink-700,
        .text-red-500, .text-red-600,
        .text-yellow-600, .text-yellow-700,
        .text-indigo-600, .text-indigo-700,
        .text-cyan-600, .text-cyan-700,
        .text-gray-400, .text-gray-500,
        .text-gray-600, .text-gray-700,
        .text-gray-800, .text-gray-900,
        .text-white {
            color: revert !important;
        }
>>>>>>> origin/main
    """)

    from ui.dashboard import nav_bar
    nav_bar("rag")

    from rag.embedding_registry import embedding_registry
    try:
        await embedding_registry.seed_defaults()
    except Exception:
        pass

    user_id = app.storage.user.get("user_id", 1)
<<<<<<< HEAD
    _role   = app.storage.user.get("role", "viewer")
=======
>>>>>>> origin/main

    with ui.column().classes("w-full p-4 gap-2"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("hub", size="2rem").classes("text-blue-600")
            ui.label("RAG Studio").classes("text-2xl font-bold text-gray-800")
            ui.label("Production-Grade Retrieval Engineering Platform"
                      ).classes("text-sm text-gray-500 ml-2")

<<<<<<< HEAD
        _help("RAG Studio — Knowledge Retrieval", [
            "RAG (Retrieval-Augmented Generation) lets agents search your documents for accurate answers.",
            "Step 1: Upload documents in the Documents page (/documents) — they are chunked and indexed automatically.",
            "Step 2: Create a Collection here to group related documents (e.g. 'Product Manuals', 'ANSA Docs').",
            "Step 3: Search the collection to verify retrieval quality — relevant chunks should surface for your queries.",
            "Step 4: Enable the RAG tool in Agent Builder → Tools tab so the agent can search during conversations.",
        ], tips=[
            "Collections are searched by semantic similarity — use natural language queries, not keywords.",
            "Chunk size (set at upload time) affects precision: smaller chunks = more precise, larger = more context.",
            "Re-index a collection after adding new documents to include them in search results.",
        ])

=======
>>>>>>> origin/main
        with ui.tabs().classes("w-full") as tabs:
            t_overview  = ui.tab("Overview",     icon="dashboard")
            t_pipelines = ui.tab("Pipelines",    icon="account_tree")
            t_colls     = ui.tab("Collections",  icon="storage")
            t_embed     = ui.tab("Embeddings",   icon="model_training")
            t_chunk     = ui.tab("Chunking",     icon="content_cut")
            t_index     = ui.tab("Index",        icon="hub")
            t_retrieval = ui.tab("Retrieval Lab",icon="manage_search")
            t_rerank    = ui.tab("Reranking",    icon="compare_arrows")
            t_eval      = ui.tab("Evaluation",   icon="fact_check")
            t_dq        = ui.tab("Data Quality", icon="verified")
            t_mon       = ui.tab("Monitoring",   icon="monitor_heart")
            t_cost      = ui.tab("Cost",         icon="payments")

        with ui.tab_panels(tabs, value=t_overview).classes("w-full"):
            with ui.tab_panel(t_overview):
                await _tab_overview()
            with ui.tab_panel(t_pipelines):
                await _tab_pipelines(user_id)
            with ui.tab_panel(t_colls):
<<<<<<< HEAD
                await _tab_collections(user_id, _role)
=======
                await _tab_collections(user_id)
>>>>>>> origin/main
            with ui.tab_panel(t_embed):
                await _tab_embeddings()
            with ui.tab_panel(t_chunk):
                await _tab_chunking()
            with ui.tab_panel(t_index):
<<<<<<< HEAD
                await _tab_index(user_id, _role)
            with ui.tab_panel(t_retrieval):
                await _tab_retrieval_lab(user_id, _role)
            with ui.tab_panel(t_rerank):
                await _tab_reranking_lab(user_id, _role)
            with ui.tab_panel(t_eval):
                await _tab_evaluation(user_id, _role)
            with ui.tab_panel(t_dq):
                await _tab_data_quality(user_id, _role)
=======
                await _tab_index(user_id)
            with ui.tab_panel(t_retrieval):
                await _tab_retrieval_lab(user_id)
            with ui.tab_panel(t_rerank):
                await _tab_reranking_lab(user_id)
            with ui.tab_panel(t_eval):
                await _tab_evaluation(user_id)
            with ui.tab_panel(t_dq):
                await _tab_data_quality(user_id)
>>>>>>> origin/main
            with ui.tab_panel(t_mon):
                await _tab_monitoring()
            with ui.tab_panel(t_cost):
                await _tab_cost()
