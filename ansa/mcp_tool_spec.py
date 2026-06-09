"""
Reference implementation of the `execute_ansa_api` MCP tool.

IMPORTANT: This file is meant to run on the *ANSA MCP server*, not on the
agent platform.  Copy it to your ANSA MCP server project and register the
tool with your FastMCP/MCP instance.

    from ansa.mcp_tool_spec import execute_ansa_api
    mcp.add_tool(execute_ansa_api)           # FastMCP
    # or
    server.register_tool(execute_ansa_api)   # plain MCP SDK

The tool dynamically imports the requested ANSA module and calls the
specified function/method, then returns a JSON-serialisable result dict.
ANSA must already be initialised (i.e. this code runs inside an ANSA
Python session or the ANSA libraries are on sys.path).
"""
from __future__ import annotations

import importlib
import json
import traceback
from typing import Any, Optional


def execute_ansa_api(
    module: str,
    method: str,
    class_name: str = "",
    arguments: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Dynamically execute any ANSA Python API method.

    Parameters
    ----------
    module : str
        Dotted module path, e.g. ``"ansa.base"`` or ``"ansa.analysis_tools"``.
    method : str
        Function or method name within the module / class, e.g. ``"get_entities"``.
    class_name : str, optional
        Class name when calling a *static* or *class* method directly, e.g.
        ``"BoundaryCondition"``.  Leave empty for module-level functions.
    arguments : dict, optional
        Keyword arguments forwarded to the callable.

    Returns
    -------
    dict
        ``{"success": bool, "result": any, "error": str | None}``
    """
    args = arguments or {}

    # ── import module ─────────────────────────────────────────────────
    try:
        mod = importlib.import_module(module)
    except ImportError as exc:
        return {"success": False, "result": None,
                "error": f"Module import failed: {exc}"}

    # ── resolve callable ──────────────────────────────────────────────
    try:
        if class_name:
            cls    = getattr(mod, class_name)
            target = getattr(cls, method)
        else:
            target = getattr(mod, method)
    except AttributeError as exc:
        return {"success": False, "result": None,
                "error": f"Attribute not found: {exc}"}

    # ── call ──────────────────────────────────────────────────────────
    try:
        raw = target(**args)
    except Exception as exc:
        return {
            "success": False,
            "result" : None,
            "error"  : f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=5)}",
        }

    # ── serialise ─────────────────────────────────────────────────────
    try:
        json.dumps(raw)                 # probe JSON-serialisability
        serialised = raw
    except (TypeError, ValueError):
        serialised = str(raw)

    return {"success": True, "result": serialised, "error": None}
