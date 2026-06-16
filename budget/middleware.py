"""
Budget Mode Processor — LangGraph node that runs after memory_load_node.

Responsibilities:
  1. Load the user's BudgetConfig from DB
  2. Compress memory_context (if enabled)
  3. Attach budget_mode / tool_output_mode / budget_config to state
  4. Track memory_saved for later metrics recording
"""

from __future__ import annotations

import asyncio
from loguru import logger

from budget.config import BudgetConfig, BudgetMode, load_budget_config
from budget.token_counter import tokens_of


async def budget_processor_node(state: dict) -> dict:
    """LangGraph node: apply budget compression to memory context."""
    user_id    = state.get("user_id", 0)
    session_id = state.get("session_id", "")
    task       = state.get("task", "")

    try:
        cfg = await load_budget_config(user_id)
    except Exception:
        cfg = BudgetConfig.default()

    # Budget disabled or mode=OFF → pass through with metadata only
    if not cfg.budget_mode_enabled or cfg.default_mode == BudgetMode.OFF:
        return {
            "budget_mode":        BudgetMode.OFF.value,
            "tool_output_mode":   cfg.tool_output_mode.value,
            "budget_config":      cfg.to_dict(),
            "_budget_memory_saved": 0,
        }

    mode       = cfg.default_mode
    memory_ctx = state.get("memory_context") or {}
    memory_saved = 0

    if cfg.memory_compression and memory_ctx:
        try:
            from budget.memory_compressor import compress_memory_context
            memory_ctx, memory_saved = compress_memory_context(memory_ctx, mode, task)
        except Exception as exc:
            logger.warning(f"[budget] memory compression error (non-fatal): {exc}")

    logger.info(
        f"[budget] mode={mode.value} "
        f"tool_output={cfg.tool_output_mode.value} "
        f"memory_saved={memory_saved}tok "
        f"sid={session_id[:8]}"
    )

    return {
        "memory_context":       memory_ctx,
        "budget_mode":          mode.value,
        "tool_output_mode":     cfg.tool_output_mode.value,
        "budget_config":        cfg.to_dict(),
        "_budget_memory_saved": memory_saved,
    }
