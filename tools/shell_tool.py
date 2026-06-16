"""Shell tool: execute commands with workspace isolation (always requires approval)."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from loguru import logger

from config import settings, BASE_DIR


async def shell_execute(
    command: str,
    workspace: str = "default",
    timeout: int = 30,
) -> str:
    """Execute a shell command inside the workspace directory."""
    ws_dir = BASE_DIR / settings.storage.workspaces / workspace
    ws_dir.mkdir(parents=True, exist_ok=True)

    logger.warning(f"Shell execute in {ws_dir}: {command}")

    try:
        if sys.platform == "win32":
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(ws_dir),
            )
        else:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(ws_dir),
                env={**os.environ, "HOME": str(ws_dir)},
            )

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
        except asyncio.TimeoutError:
            proc.kill()
            return f"[Error: Command timed out after {timeout}s]"

        out = stdout.decode("utf-8", errors="replace").strip()
        err = stderr.decode("utf-8", errors="replace").strip()
        rc = proc.returncode

        parts = [f"Exit code: {rc}"]
        if out:
            parts.append(f"STDOUT:\n{out}")
        if err:
            parts.append(f"STDERR:\n{err}")
        return "\n".join(parts)

    except Exception as e:
        logger.error(f"Shell error: {e}")
        return f"[Error: {e}]"


def register_shell_tools(registry) -> None:
<<<<<<< HEAD
    from tools.registry import ToolCategory, ToolType
=======
>>>>>>> origin/main
    registry.register(
        name="shell_execute",
        description="Execute a shell command inside the workspace (ALWAYS requires approval)",
        permission="tools:shell:execute",
        handler=shell_execute,
        requires_approval=True,
        metadata={"risk_level": "high"},
<<<<<<< HEAD
        tool_type=ToolType.PLATFORM,
        category=ToolCategory.DEPLOYMENT,
        source="tools.shell_tool",
        tags=["shell", "command", "execution"],
=======
>>>>>>> origin/main
    )
