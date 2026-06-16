"""Filesystem tool: read, write, list — scoped to workspace."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import aiofiles
from loguru import logger

from config import settings, BASE_DIR


def _safe_path(workspace: str, relative: str) -> Path:
    """Resolve path inside workspace, reject path-traversal attempts."""
    ws_root = BASE_DIR / settings.storage.workspaces / workspace
    ws_root.mkdir(parents=True, exist_ok=True)
    target = (ws_root / relative).resolve()
    # Prevent escaping workspace
    if not str(target).startswith(str(ws_root.resolve())):
        raise PermissionError(f"Path '{relative}' escapes workspace.")
    return target


async def fs_read(path: str, workspace: str = "default") -> str:
    target = _safe_path(workspace, path)
    if not target.exists():
        return f"[Error: File not found: {path}]"
    if not target.is_file():
        return f"[Error: Not a file: {path}]"
    async with aiofiles.open(target, "r", encoding="utf-8", errors="replace") as f:
        content = await f.read()
    logger.info(f"FS read: {target}")
    return content


async def fs_write(path: str, content: str, workspace: str = "default") -> str:
    target = _safe_path(workspace, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    async with aiofiles.open(target, "w", encoding="utf-8") as f:
        await f.write(content)
    logger.info(f"FS write: {target} ({len(content)} chars)")
    return f"File written: {path}"


async def fs_list(path: str = ".", workspace: str = "default") -> str:
    target = _safe_path(workspace, path)
    if not target.exists():
        return f"[Error: Directory not found: {path}]"
    entries = []
    for item in sorted(target.iterdir()):
        kind = "DIR " if item.is_dir() else "FILE"
        size = item.stat().st_size if item.is_file() else 0
        entries.append(f"{kind}  {item.name}  ({size} bytes)")
    return "\n".join(entries) if entries else "(empty directory)"


async def fs_delete(path: str, workspace: str = "default") -> str:
    target = _safe_path(workspace, path)
    if not target.exists():
        return f"[Error: Not found: {path}]"
    if target.is_file():
        target.unlink()
        logger.warning(f"FS delete: {target}")
        return f"Deleted: {path}"
    return f"[Error: Cannot delete directory via this tool]"


def register_filesystem_tools(registry) -> None:
<<<<<<< HEAD
    from tools.registry import ToolCategory, ToolType
    _kw = dict(tool_type=ToolType.PLATFORM, category=ToolCategory.FILES, source="tools.filesystem_tool")
=======
>>>>>>> origin/main
    registry.register(
        name="fs_read",
        description="Read a file from the workspace",
        permission="tools:filesystem:read",
        handler=fs_read,
<<<<<<< HEAD
        tags=["filesystem", "read"],
        metadata={
            "param_path":      "Relative path to the file inside the workspace (e.g. 'results/run1.binout')",
            "param_workspace": "Workspace name that scopes the file access (default: 'default')",
        },
        **_kw,
=======
>>>>>>> origin/main
    )
    registry.register(
        name="fs_write",
        description="Write content to a file in the workspace",
        permission="tools:filesystem:write",
        handler=fs_write,
<<<<<<< HEAD
        tags=["filesystem", "write"],
        metadata={
            "param_path":      "Relative file path to write inside the workspace (e.g. 'scripts/batch.py')",
            "param_content":   "Full text content to write to the file",
            "param_workspace": "Workspace name that scopes the file access (default: 'default')",
        },
        **_kw,
=======
>>>>>>> origin/main
    )
    registry.register(
        name="fs_list",
        description="List files and directories in the workspace",
        permission="tools:filesystem:read",
        handler=fs_list,
<<<<<<< HEAD
        tags=["filesystem", "list"],
        metadata={
            "param_path":      "Relative directory path to list (default: '.' = workspace root)",
            "param_workspace": "Workspace name that scopes the directory access (default: 'default')",
        },
        **_kw,
=======
>>>>>>> origin/main
    )
    registry.register(
        name="fs_delete",
        description="Delete a file from the workspace (requires approval)",
        permission="tools:filesystem:delete",
        handler=fs_delete,
        requires_approval=True,
<<<<<<< HEAD
        tags=["filesystem", "delete"],
        metadata={
            "param_path":      "Relative path to the file to delete inside the workspace",
            "param_workspace": "Workspace name that scopes the file access (default: 'default')",
        },
        **_kw,
=======
>>>>>>> origin/main
    )
