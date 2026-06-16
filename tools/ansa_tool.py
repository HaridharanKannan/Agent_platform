"""
ANSA API dynamic tool calling via platform RAG + MCP.

ansa_discover      — semantic search over the ANSA API docs stored in the
                     platform 'ansa_api' RAG collection (ChromaDB).
                     Uses the collection's configured embedding model and
                     retrieval method (set in RAG Studio pipelines).
ansa_dynamic_call  — takes a full dotted name (from ansa_discover) and dispatches
                     via a single 'ansa_dynamic_call' MCP tool on the ANSA server.

Workflow for the agent:
  1. ansa_discover("mesh shell elements")
     → returns: ansa.mesh.Mesh — signature, params, example
  2. ansa_dynamic_call("ansa.mesh.Mesh", {"type_option": "SHELL", ...})
     → parsed: module="mesh", function_name="Mesh"
     → MCP: ansa_dynamic_call(module, function_name, args_json=[...])

One-time setup:
  Index HTML docs via RAG Studio → Collections → ansa_api → Index HTML Docs Folder.
  The ANSA MCP server must be registered in MCP Manager.
"""
from __future__ import annotations

import json
from loguru import logger

_COLLECTION_NAME = "ansa_api"          # platform RAG collection name
_MCP_SERVER_HINT = "ansa"              # substring match for MCP server name
_DISPATCHER_TOOL = "ansa_dynamic_call" # single MCP dispatcher tool


# ── Helpers ────────────────────────────────────────────────────────────────────

async def _find_collection_id() -> str | None:
    from rag.collection_manager import collection_manager
    cols = await collection_manager.list()
    for c in cols:
        if c["name"] == _COLLECTION_NAME:
            return c["collection_id"]
    return None


async def _find_ansa_server_id() -> str | None:
    """Return server_id of the first ANSA MCP server; prefer connected ones."""
    from mcp.registry import mcp_registry
    servers = await mcp_registry.list_servers()
    for s in servers:
        if _MCP_SERVER_HINT.lower() in s["name"].lower() and s.get("is_connected"):
            return s["server_id"]
    for s in servers:
        if _MCP_SERVER_HINT.lower() in s["name"].lower():
            return s["server_id"]
    return None


def _parse_method(method: str) -> tuple[str, str]:
    """Parse a dotted ANSA name into (module, function_name).

    'ansa.base.CollectEntities'          → ('base', 'CollectEntities')
    'ansa.base.checks.geometry.CheckSI'  → ('base.checks.geometry', 'CheckSI')
    'ansa.ImportCode'                    → ('', 'ImportCode')

    Strips the leading 'ansa.' prefix; everything between it and the final
    segment becomes the module path passed to the MCP dispatcher.
    """
    parts = method.strip().split(".")
    if len(parts) < 2:
        return ("", method.strip())
    function_name = parts[-1]
    module = ".".join(parts[1:-1])   # strip 'ansa.' prefix AND function name
    return module, function_name


def _build_args(spec: dict | None, arguments: dict) -> list:
    """Build a positional args list for the ANSA MCP server.

    The server calls ``target(*json.loads(args_json))``, so we must send a
    JSON array.  Passing a dict would iterate over its KEYS and pass them as
    positional strings — e.g. ``func("filename")`` instead of
    ``func("C:\\path\\file.pc")``.

    Resolution per spec parameter:
    1. Exact name match in arguments.
    2. Fuzzy match — strips underscores, checks substrings both ways
       (handles LLM aliases like ``file`` → ``filename``).
    3. Unmatched argument values are backfilled into any remaining None slots
       in order — catches cases where the LLM used a different key name than
       the spec (e.g. ``filepath`` vs ``filename``).
    4. Trailing Nones for optional params are trimmed so ANSA uses C defaults.

    A None at a non-trailing required-parameter position is NOT removed here —
    ``ansa_dynamic_call`` validates the result and returns a helpful error
    before the MCP call is made.
    """
    if not arguments:
        return []

    if not (spec and spec.get("parameters")):
        # No spec — values in insertion order, trailing Nones trimmed
        vals = [v for v in arguments.values()]
        while vals and vals[-1] is None:
            vals.pop()
        return vals

    used: set = set()
    result: list = []
    arg_keys = list(arguments.keys())

    for p in spec["parameters"]:
        name = (p.get("name") or "").strip()
        # 1. Exact match
        if name in arguments:
            result.append(arguments[name])
            used.add(name)
            continue
        # 2. Fuzzy match — normalise underscores/case and check substring both ways
        nl = name.lower().replace("_", "")
        fuzzy = None
        for k in arg_keys:
            if k in used:
                continue
            kl = k.lower().replace("_", "")
            if kl == nl or kl in nl or nl in kl:
                fuzzy = k
                break
        if fuzzy is not None:
            result.append(arguments[fuzzy])
            used.add(fuzzy)
        else:
            result.append(None)

    # Safety net A: all-None despite real args → use values positionally
    if arguments and all(v is None for v in result):
        result = list(arguments.values())
    else:
        # Safety net B: backfill interior/leading Nones with leftover values.
        # When the LLM names its arg differently from the spec (e.g. "filepath"
        # vs "filename"), the fuzzy match may miss and leave a None at a
        # required position while the real value sits unused in `arguments`.
        # Fill left-to-right so the most important (first) params are covered.
        unused_vals = [v for k, v in arguments.items() if k not in used and v is not None]
        if unused_vals:
            leftover = iter(unused_vals)
            for i, v in enumerate(result):
                if v is None:
                    try:
                        result[i] = next(leftover)
                    except StopIteration:
                        break

    # Extended trim: remove trailing Nones from the end while the corresponding
    # spec parameter is optional (or there is no spec entry).  A None at a
    # required position is intentionally left in place so the caller can
    # surface a meaningful error rather than silently passing garbage to ANSA.
    params = spec.get("parameters", []) if spec else []
    while result:
        last_idx = len(result) - 1
        if result[last_idx] is not None:
            break
        param_at_end = params[last_idx] if last_idx < len(params) else None
        is_optional = param_at_end is None or param_at_end.get("optional", True)
        if is_optional:
            result.pop()
        else:
            break  # required param is None — leave for caller to validate

    return result


# ── ansa_discover ──────────────────────────────────────────────────────────────

async def ansa_discover(query: str = "", top_k: int = 5, **_ignored) -> str:
    """
    Semantic search over the ANSA Python API documentation.

    Searches the platform 'ansa_api' RAG collection in ChromaDB using the
    embedding model and retrieval method configured in RAG Studio — no
    hardcoded model, no separate index.

    Args:
        query: REQUIRED. Natural-language keywords, e.g. 'import PAMCrash file'.
        top_k: Number of results (1–20, default 5).
    """
    if not query or not query.strip():
        return (
            "[ANSA discover] The 'query' argument is required and must not be empty.\n"
            "Correct usage: ansa_discover(query='your search keywords')\n"
            "Example:       ansa_discover(query='import PAMCrash file')"
        )

    try:
        top_k = max(1, min(int(top_k), 20))
        from rag.collection_manager import collection_manager

        cid = await _find_collection_id()
        if not cid:
            return (
                f"[ANSA] No RAG collection named '{_COLLECTION_NAME}' found.\n"
                "Create a collection named 'ansa_api' in RAG Studio and index "
                "the ANSA HTML docs folder."
            )

        coll     = await collection_manager.get(cid)
        doc_count = (coll or {}).get("document_count", 0)
        if not doc_count:
            return (
                f"[ANSA] Collection '{_COLLECTION_NAME}' exists but has no documents.\n"
                "Index the ANSA HTML docs folder via RAG Studio → Collections → "
                f"'{_COLLECTION_NAME}' → Index HTML Docs Folder."
            )

        em   = (coll or {}).get("index_embedding_model", "?")
        prov = (coll or {}).get("index_embedding_provider", "")
        logger.info(
            f"ansa_discover: collection='{_COLLECTION_NAME}' "
            f"model='{em}' provider='{prov}' query='{query[:60]}'"
        )

        # ── Step 1: Identifier-only presence check ───────────────────────────
        # Verify that the query contains a specific API identifier that is
        # actually present in the indexed chunks.  This catches "function was
        # never indexed" early without running the full hybrid search.
        #
        # IMPORTANT: only identifier-style tokens are checked — words that
        # contain at least one uppercase letter or a dot-separated module path
        # (e.g. "InputPamCrash", "ansa.base.InputPamCrash").
        # Plain natural-language queries like "import pamcrash file" or
        # "retry loading a crash file" contain NO identifiers and therefore
        # always skip this gate and go straight to hybrid retrieval.
        # This prevents false "not indexed" responses for valid queries where
        # the user's wording differs from the API function name.
        from database.init_db import get_connection
        from rag.retrieval_engine import _bm25_tokenize

        _common = {"input", "output", "return", "returns", "value", "values",
                   "the", "an", "if", "on", "or", "off", "default", "accepted"}

        # Extract only words that look like API identifiers
        _id_words = [w for w in query.split()
                     if any(c.isupper() for c in w) or ("." in w and len(w) > 3)]
        _id_tokens = {t for t in _bm25_tokenize(" ".join(_id_words)) if t not in _common}

        missing_terms: list[str] = []
        for term in _id_tokens:
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT COUNT(*) n FROM rag_chunks WHERE collection_id=? "
                    "AND LOWER(content) LIKE ?",
                    (cid, f"%{term}%"),
                )
                row = await cur.fetchone()
            if (row["n"] if row else 0) == 0:
                missing_terms.append(term)

        if missing_terms:
            return (
                f"[ANSA] API identifier(s) {missing_terms} not found in any indexed chunk.\n\n"
                f"The function you are looking for is likely in an HTML file that has "
                f"not been indexed yet.\n\n"
                f"To fix:\n"
                f"1. Go to RAG Studio → Collections → {_COLLECTION_NAME} → "
                f"'Index HTML Docs Folder'\n"
                f"2. Point it to the folder containing the full ANSA base module HTML "
                f"(e.g. ansa.base.html, not just the sub-module check files)\n\n"
                f"Indexed document count: {doc_count}"
            )

<<<<<<< HEAD
        # ── Step 2: Hybrid retrieval (forced) ────────────────────────────────
        # Always use hybrid (BM25 + dense) for ANSA discovery — BM25 strongly
        # prefers chunks whose text contains the exact keyword (e.g. "imports"
        # in InputPamCrash) over semantically similar but directionally wrong
        # chunks (e.g. OutputPamCrash).  Fetch 2× results to give the
        # directional reranker below more candidates to work with.
        results = await collection_manager.search(
            cid, query, top_k=top_k * 2, method="hybrid"
        )
        if not results:
            return f"No matching ANSA API items found for: '{query}'."

        # ── Step 3: Directional reranking (Input* vs Output* disambiguation) ─
        # Semantic embeddings treat "InputPamCrash" and "OutputPamCrash" as
        # nearly identical (same structure, same parameters, only one word differs).
        # When the query contains an import/load/read signal, push Input* functions
        # to the top; when it contains export/write/save, push Output* to the top.
        _q_words = set(query.lower().split())
        _import_signals = {"import", "read", "load", "input", "open", "fetch", "bring", "ingest"}
        _export_signals = {"export", "write", "save", "output", "dump", "store", "generate", "create"}

        def _direction_boost(r: dict) -> float:
            fn = (r.get("metadata", {}).get("full_name", "") or "").lower()
            fn_leaf = fn.split(".")[-1] if fn else ""   # e.g. "inputpamcrash"
            if _q_words & _import_signals and fn_leaf.startswith("input"):
                return 2.0
            if _q_words & _export_signals and fn_leaf.startswith("output"):
                return 2.0
            # Penalise the opposite direction so it doesn't appear above relevant results
            if _q_words & _import_signals and fn_leaf.startswith("output"):
                return -1.0
            if _q_words & _export_signals and fn_leaf.startswith("input"):
                return -1.0
            return 0.0

        results = sorted(
            results,
            key=lambda r: (-_direction_boost(r), -r.get("score", 0.0)),
        )[:top_k]

=======
        # ── Step 2: Hybrid retrieval ──────────────────────────────────────────
        results = await collection_manager.search(cid, query, top_k=top_k)
        if not results:
            return f"No matching ANSA API items found for: '{query}'."

>>>>>>> origin/main
        lines = [f"Found {len(results)} ANSA API match(es) for '{query}':\n"]
        for i, r in enumerate(results, 1):
            meta      = r.get("metadata", {})
            full_name = meta.get("full_name", "") or meta.get("tool_id", "")
            signature = meta.get("signature", "")
            ex        = meta.get("example_code", "")

            lines.append(f"### {i}. `{full_name or 'unknown'}`  score={r['score']:.3f}")
            if signature:
                lines.append(f"**Signature:** `{signature}`")

            params_json_str = meta.get("params_json", "")
            if params_json_str:
                try:
                    params = json.loads(params_json_str)
                    if params:
                        plist = ", ".join(
                            f"`{p['name']}`{'?' if p.get('optional') else ''}: {p.get('type','any')}"
                            for p in params if p.get("name")
                        )
                        lines.append(f"**Params:** {plist}")
                except Exception:
                    pass

            if ex:
                lines.append(f"**Example:**\n```python\n{ex}\n```")
            elif r.get("content"):
                lines.append(r["content"])
            if full_name:
                lines.append(f"\n**To call:** `ansa_dynamic_call(\"{full_name}\", {{...}})`")
            lines.append("")
        return "\n".join(lines)

    except Exception as exc:
        logger.error(f"ansa_discover error: {exc}")
        return f"[ANSA discover error: {exc}]"


# ── ansa_dynamic_call ──────────────────────────────────────────────────────────

async def ansa_dynamic_call(
    method: str = "",
    arguments: dict | None = None,
    **_extra,
) -> str:
    """
    Dynamically call any ANSA Python API method via the ANSA MCP server.

    Routes all calls through a single MCP dispatcher, so the ANSA MCP server
    only needs to expose one tool regardless of how many ANSA functions exist.

    Use ansa_discover first to get the correct full dotted method name and its
    parameter signature. Then pass the name and an argument dict here.

    Method name is parsed to module + function:
      ansa.base.CollectEntities  →  module="base", fn="CollectEntities"
      ansa.mesh.Mesh             →  module="mesh", fn="Mesh"
      ansa.ImportCode            →  module="",     fn="ImportCode"

    Args:
        method:    REQUIRED. Full dotted ANSA API name from ansa_discover,
                   e.g. 'ansa.base.CollectEntities'.
        arguments: Dict of named arguments matching the method signature.
                   Use {} for zero-argument methods.
    """
    # ── Normalise common LLM argument mistakes ─────────────────────────────────
    # 1. method accidentally nested inside arguments dict
    if not method and isinstance(arguments, dict) and "method" in arguments:
        arguments = dict(arguments)
        method = arguments.pop("method", "")

    # 2. "parameters" used as alias for "arguments"
    if arguments is None and "parameters" in _extra:
        arguments = _extra.pop("parameters")

    # 3. ANSA function args passed at top level instead of inside arguments
    _known = {"method", "arguments", "mcp_server_name"}
    ansa_extras = {k: v for k, v in _extra.items() if k not in _known}
    if ansa_extras:
        arguments = dict(arguments or {})
        arguments.update(ansa_extras)

    if not method or not method.strip():
        return (
            "[ANSA dynamic_call] The 'method' argument is required.\n"
            "Correct usage: ansa_dynamic_call(method='ansa.module.FunctionName', arguments={...})\n"
            "Example:       ansa_dynamic_call(method='ansa.base.CollectEntities', "
            "arguments={'deck': 'NASTRAN', 'entity_type': 'PART'})"
        )

    try:
        import asyncio as _asyncio
        from mcp.registry import mcp_registry

        server_id = await _find_ansa_server_id()
        if not server_id:
            return (
                "[ANSA] No ANSA MCP server found in registry.\n"
                "Register the ANSA MCP server in MCP Manager (Admin → MCP Servers)."
            )

        _client = mcp_registry.get_client(server_id)
        if not (_client and _client.is_connected):
            ok, err = await mcp_registry.connect(server_id)
            if not ok:
                return (
                    f"[ANSA] Cannot connect to ANSA MCP server '{server_id[:8]}': {err}\n"
                    "Ensure the ANSA MCP server is running and accessible."
                )

        # Parse 'ansa.base.CollectEntities' → module='base', fn='CollectEntities'
        module, function_name = _parse_method(method.strip())

        # Look up parameter ordering from the platform RAG collection metadata
        spec: dict | None = None
        try:
            from rag.collection_manager import collection_manager
            _cid = await _find_collection_id()
            if _cid:
                meta = await collection_manager.get_doc_spec(_cid, method.strip())
                if meta and meta.get("params_json"):
                    spec = {"parameters": json.loads(meta["params_json"])}
        except Exception:
            pass

        # Build positional args list — server does func(*json.loads(args_json))
        args = _build_args(spec, arguments or {})

        # ── None guard (works with AND without spec) ──────────────────────────
        # ANSA's C API raises "argument N must be <type>, not None" for any typed
        # positional parameter that receives None — whether the spec was found
        # or not.  Catch it here with a clear, actionable message so the LLM can
        # fix the call instead of hitting a 422.
        params = (spec or {}).get("parameters", [])
        for _i, _val in enumerate(args):
            if _val is not None:
                continue
            # Determine name and optionality from spec (if available)
            _param   = params[_i] if _i < len(params) else {}
            _optional = _param.get("optional", False)  # default: required
            if _optional:
                continue  # optional + None is fine; _build_args should have trimmed it
            _pname = (
                _param.get("name")
                or (list((arguments or {}).keys())[_i] if _i < len(arguments or {}) else None)
                or f"argument_{_i + 1}"
            )
            return (
                f"[ANSA] Parameter '{_pname}' (position {_i + 1}) for "
                f"'{function_name}' must not be None — "
                f"ANSA's C API requires an explicit {_param.get('type', 'value')} here.\n"
                f"Provided keys: {list((arguments or {}).keys())}\n"
                f"Use ansa_discover(query='{function_name}') to review the full "
                f"signature, then retry with every required parameter set explicitly."
            )

        args_json = json.dumps(args)

        # Include credential sentinel keys so mcp/client.py auto-injects them.
        # 'user_id' / 'api_key' → filled from auth context or session storage.
        # 'session_id'          → triggers ANSA session pool management.
        mcp_arguments = {
            "user_id":       "",   # auto-filled by mcp/client.py
            "api_key":       "",   # auto-filled by mcp/client.py
            "session_id":    "",   # triggers ANSA session management
            "module":        module,
            "function_name": function_name,
            "args_json":     args_json,
        }

        from auth.context import current_user_id
        user_id = current_user_id.get()

        def _is_startup_error(r: str) -> bool:
            """True when the ANSA MCP server reports that ANSA itself failed to start."""
            low = r.lower()
            return (
                "ansa failed to start" in low
                or "launcher exited early" in low
                or "before socket was ready" in low
            )

        result  = await mcp_registry.call_tool(
            server_id      = server_id,
            tool_name      = _DISPATCHER_TOOL,
            arguments      = mcp_arguments,
            caller_user_id = user_id,
        )

        # ANSA orchestrator shuts down the ANSA process after an idle period.
        # On the next call the launcher restarts it asynchronously, but the
        # socket may not be ready before the call arrives.  Wait and retry once.
        if isinstance(result, str) and _is_startup_error(result):
            _wait = 20
            logger.warning(
                f"[ansa_dynamic_call] ANSA is starting up (idle restart). "
                f"Waiting {_wait}s then retrying …"
            )
            await _asyncio.sleep(_wait)
            # Force a fresh connection — the session pool is stale after restart.
            await mcp_registry.disconnect(server_id)
            ok, err = await mcp_registry.connect(server_id)
            if not ok:
                return (
                    f"[ANSA] ANSA is still starting up after {_wait}s: {err}\n"
                    "Please retry the request in a few seconds."
                )
            result = await mcp_registry.call_tool(
                server_id      = server_id,
                tool_name      = _DISPATCHER_TOOL,
                arguments      = mcp_arguments,
                caller_user_id = user_id,
            )

        # ANSA convention: 0 = failure, 1 or None = success.
        # Return a clearly labelled message so the LLM never confuses 0 with success.
        if result == 0:
            msg = (
                f"[ANSA FAILURE] {function_name} returned 0 — operation failed.\n"
                "ANSA returns 0 for failure, 1 for success.\n"
                "Possible causes: file path does not exist, wrong format, or ANSA internal error.\n"
                "Do NOT report this as success. Ask the user to check the file path."
            )
            logger.warning(f"ANSA call returned 0 (failure): {method} args={args}")
            return msg

        result_str = str(result) if result is not None else "(void — completed successfully)"
        logger.info(
            f"ANSA dynamic call ok: {method} → "
            f"module={module!r} fn={function_name!r} args={args}"
        )
        return f"SUCCESS: {function_name} executed.\nResult: {result_str[:600]}"

    except Exception as exc:
        logger.error(f"ansa_dynamic_call error: {exc}")
        return f"[ANSA dynamic call error: {exc}]"


# ── Registration ───────────────────────────────────────────────────────────────

def register_ansa_tools(registry) -> None:
<<<<<<< HEAD
    from tools.registry import ToolCategory, ToolType
    _kw = dict(tool_type=ToolType.PLATFORM, category=ToolCategory.CAE,
               source="tools.ansa_tool", owner="ansa_agent", tags=["ansa", "cae", "simulation"])
=======
>>>>>>> origin/main
    registry.register(
        name        = "ansa_discover",
        description = (
            "Search the ANSA Python API documentation using natural language. "
            "Returns matching API methods with full dotted names "
            "(e.g. 'ansa.base.CollectEntities'), signatures, parameter lists, "
            "and example code. Use the returned full name in ansa_dynamic_call."
        ),
        permission  = "tools:ansa:discover",
        handler     = ansa_discover,
<<<<<<< HEAD
        metadata    = {
            "param_query": (
                "Natural language search query describing the ANSA operation "
                "(e.g. 'collect entities by type', 'import geometry', 'create connection')"
            ),
            "param_top_k": "Number of top matching API methods to return (default: 5)",
        },
        **_kw,
=======
>>>>>>> origin/main
    )
    registry.register(
        name             = "ansa_dynamic_call",
        description      = (
            "Dynamically call any ANSA Python API method via the ANSA MCP server. "
            "Use ansa_discover first to get the method's full dotted name "
            "(e.g. 'ansa.base.CollectEntities'). "
            "Pass the arguments dict matching the method signature. "
            "Internally routes to a single MCP dispatcher — no per-function tools needed."
        ),
        permission       = "tools:ansa:execute",
        handler          = ansa_dynamic_call,
        requires_approval= True,
<<<<<<< HEAD
        metadata         = {
            "param_method":    (
                "Full dotted ANSA API method name obtained from ansa_discover "
                "(e.g. 'ansa.base.CollectEntities', 'ansa.mesh.Mesh')"
            ),
            "param_arguments": (
                "Dictionary of keyword arguments matching the method's parameter signature "
                "(e.g. {'deck': 0, 'type': 'SHELL'}). Use ansa_discover to get the correct signature."
            ),
        },
        **_kw,
=======
>>>>>>> origin/main
    )
    logger.info("Registered ANSA tools: ansa_discover, ansa_dynamic_call")
