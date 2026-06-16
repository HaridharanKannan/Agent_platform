"""Budget Mode metrics — record and query token savings per session."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime


@dataclass
class BudgetMetricsEntry:
    session_id:    str = ""
    user_id:       int = 0
    agent_name:    str = ""
    budget_mode:   str = "OFF"
    tokens_before: int = 0
    tokens_after:  int = 0
    memory_saved:  int = 0
    tool_saved:    int = 0
    rag_saved:     int = 0
    context_saved: int = 0
    created_at:    str = field(default_factory=lambda: datetime.utcnow().isoformat())

    @property
    def total_saved(self) -> int:
        return max(0, self.tokens_before - self.tokens_after)

    @property
    def reduction_pct(self) -> float:
        if not self.tokens_before:
            return 0.0
        return round(100.0 * self.total_saved / self.tokens_before, 1)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["total_saved"]   = self.total_saved
        d["reduction_pct"] = self.reduction_pct
        return d


async def record_metrics(entry: BudgetMetricsEntry) -> None:
    """Persist a metrics entry to the DB (fire-and-forget safe)."""
    try:
        from database.init_db import get_db_path
        import aiosqlite
        async with aiosqlite.connect(str(get_db_path())) as db:
            await db.execute(
                """INSERT INTO budget_metrics
                   (session_id, user_id, agent_name, budget_mode,
                    tokens_before, tokens_after,
                    memory_saved, tool_saved, rag_saved, context_saved)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    entry.session_id, entry.user_id, entry.agent_name,
                    entry.budget_mode,
                    entry.tokens_before, entry.tokens_after,
                    entry.memory_saved, entry.tool_saved,
                    entry.rag_saved, entry.context_saved,
                ),
            )
            await db.commit()
    except Exception:
        pass


async def get_metrics_summary(user_id: int) -> dict:
    """Return aggregated metrics for the dashboard."""
    try:
        from database.init_db import get_db_path
        import aiosqlite
        async with aiosqlite.connect(str(get_db_path())) as db:
            async with db.execute(
                """SELECT budget_mode,
                          COUNT(*)          AS calls,
                          SUM(tokens_before) AS tb,
                          SUM(tokens_after)  AS ta,
                          SUM(memory_saved)  AS ms,
                          SUM(tool_saved)    AS ts,
                          SUM(rag_saved)     AS rs,
                          SUM(context_saved) AS cs
                   FROM budget_metrics
                   WHERE user_id = ?
                   GROUP BY budget_mode
                   ORDER BY calls DESC""",
                (user_id,),
            ) as cur:
                rows = await cur.fetchall()

        total_before = total_after = 0
        by_mode: list[dict] = []
        for r in rows:
            tb, ta = (r[2] or 0), (r[3] or 0)
            total_before += tb
            total_after  += ta
            by_mode.append({
                "mode":          r[0],
                "calls":         r[1],
                "tokens_before": tb,
                "tokens_after":  ta,
                "tokens_saved":  max(0, tb - ta),
                "memory_saved":  r[4] or 0,
                "tool_saved":    r[5] or 0,
                "rag_saved":     r[6] or 0,
                "context_saved": r[7] or 0,
            })

        total_saved = max(0, total_before - total_after)
        return {
            "total_calls":   sum(m["calls"] for m in by_mode),
            "tokens_before": total_before,
            "tokens_after":  total_after,
            "total_saved":   total_saved,
            "reduction_pct": round(100.0 * total_saved / total_before, 1) if total_before else 0.0,
            "by_mode":       by_mode,
        }
    except Exception:
        return {"total_calls": 0, "tokens_before": 0, "tokens_after": 0,
                "total_saved": 0, "reduction_pct": 0.0, "by_mode": []}


async def get_recent_metrics(user_id: int, limit: int = 20) -> list[dict]:
    """Return recent per-call metric rows."""
    try:
        from database.init_db import get_db_path
        import aiosqlite
        async with aiosqlite.connect(str(get_db_path())) as db:
            async with db.execute(
                """SELECT session_id, agent_name, budget_mode,
                          tokens_before, tokens_after,
                          memory_saved, tool_saved, rag_saved, context_saved,
                          created_at
                   FROM budget_metrics
                   WHERE user_id = ?
                   ORDER BY created_at DESC
                   LIMIT ?""",
                (user_id, limit),
            ) as cur:
                rows = await cur.fetchall()
        return [
            {
                "session_id":    r[0],
                "agent_name":    r[1],
                "budget_mode":   r[2],
                "tokens_before": r[3] or 0,
                "tokens_after":  r[4] or 0,
                "memory_saved":  r[5] or 0,
                "tool_saved":    r[6] or 0,
                "rag_saved":     r[7] or 0,
                "context_saved": r[8] or 0,
                "total_saved":   max(0, (r[3] or 0) - (r[4] or 0)),
                "reduction_pct": round(100.0 * max(0, (r[3] or 0) - (r[4] or 0)) / ((r[3] or 1)), 1),
                "created_at":    r[9],
            }
            for r in rows
        ]
    except Exception:
        return []


async def reset_metrics(user_id: int) -> None:
    """Delete all budget metrics rows for a user."""
    try:
        from database.init_db import get_db_path
        import aiosqlite
        async with aiosqlite.connect(str(get_db_path())) as db:
            await db.execute("DELETE FROM budget_metrics WHERE user_id = ?", (user_id,))
            await db.commit()
    except Exception:
        pass
