"""Budget Mode configuration — enums, dataclass, and per-user DB config store."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from enum import Enum


class BudgetMode(str, Enum):
    OFF     = "OFF"      # no changes
    LOW     = "LOW"      # 10–20% reduction
    MEDIUM  = "MEDIUM"   # 30–50% reduction
    HIGH    = "HIGH"     # 50–75% reduction
    EXTREME = "EXTREME"  # 75–90% reduction


class ToolOutputMode(str, Enum):
    FULL           = "FULL"           # inject full tool output
    COMPACT        = "COMPACT"        # store full, inject summary
    ESSENTIAL      = "ESSENTIAL"      # inject task-relevant fields only
    REFERENCE_ONLY = "REFERENCE_ONLY" # replace with {tool_result_id, summary}
    EXCLUDE        = "EXCLUDE"        # do not inject tool output


@dataclass
class BudgetConfig:
    budget_mode_enabled:   bool          = False          # opt-in: OFF until user enables it
    default_mode:          BudgetMode    = BudgetMode.OFF
    tool_output_mode:      ToolOutputMode = ToolOutputMode.COMPACT
    memory_compression:    bool          = True
    knowledge_compression: bool          = True
    context_compression:   bool          = True
    warning_tokens:        int           = 5000
    compact_threshold:     int           = 10000
    reference_threshold:   int           = 20000

    def to_dict(self) -> dict:
        d = asdict(self)
        d["default_mode"]     = self.default_mode.value
        d["tool_output_mode"] = self.tool_output_mode.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "BudgetConfig":
        return cls(
            budget_mode_enabled=d.get("budget_mode_enabled", True),
            default_mode=BudgetMode(d.get("default_mode", "MEDIUM")),
            tool_output_mode=ToolOutputMode(d.get("tool_output_mode", "COMPACT")),
            memory_compression=d.get("memory_compression", True),
            knowledge_compression=d.get("knowledge_compression", True),
            context_compression=d.get("context_compression", True),
            warning_tokens=int(d.get("warning_tokens", 5000)),
            compact_threshold=int(d.get("compact_threshold", 10000)),
            reference_threshold=int(d.get("reference_threshold", 20000)),
        )

    @classmethod
    def default(cls) -> "BudgetConfig":
        return cls()


# ── Per-user config cache + DB store ─────────────────────────────────────────

_config_cache: dict[int, BudgetConfig] = {}
_GLOBAL_USER_ID = 0  # user_id=0 stores the global/platform-wide default


async def load_budget_config(user_id: int) -> BudgetConfig:
    """Load per-user budget config from DB, falling back to global default."""
    if user_id in _config_cache:
        return _config_cache[user_id]
    try:
        from database.init_db import get_db_path
        import aiosqlite
        db_path = str(get_db_path())

        # Try user-specific config first
        async with aiosqlite.connect(db_path) as db:
            async with db.execute(
                "SELECT config_json FROM budget_mode_config WHERE user_id = ?",
                (user_id,),
            ) as cur:
                row = await cur.fetchone()

        if row:
            cfg = BudgetConfig.from_dict(json.loads(row[0]))
            _config_cache[user_id] = cfg
            return cfg

        # Fall back to global config
        async with aiosqlite.connect(db_path) as db:
            async with db.execute(
                "SELECT config_json FROM budget_mode_config WHERE user_id = ?",
                (_GLOBAL_USER_ID,),
            ) as cur:
                row = await cur.fetchone()

        cfg = BudgetConfig.from_dict(json.loads(row[0])) if row else BudgetConfig.default()
    except Exception:
        cfg = BudgetConfig.default()

    _config_cache[user_id] = cfg
    return cfg


async def save_budget_config(user_id: int, cfg: BudgetConfig) -> None:
    """Persist budget config for a user (or global if user_id == 0)."""
    from database.init_db import get_db_path
    import aiosqlite
    async with aiosqlite.connect(str(get_db_path())) as db:
        await db.execute(
            """INSERT INTO budget_mode_config (user_id, config_json, updated_at)
               VALUES (?, ?, datetime('now'))
               ON CONFLICT(user_id) DO UPDATE SET
                   config_json = excluded.config_json,
                   updated_at  = excluded.updated_at""",
            (user_id, json.dumps(cfg.to_dict())),
        )
        await db.commit()
    _config_cache[user_id] = cfg


def invalidate_cache(user_id: int) -> None:
    _config_cache.pop(user_id, None)
