"""Export monitoring data to CSV / JSON / Excel."""

from __future__ import annotations

import io
import json

from loguru import logger


class MonitoringExporter:

    async def export_hardware(self, hours: int = 24, fmt: str = "json") -> bytes:
        rows = await self._query(
            """SELECT timestamp, metric_type, metric_name, metric_value, dimensions
               FROM infra_metrics
               WHERE timestamp >= datetime('now', ?)
               ORDER BY timestamp""",
            (f"-{hours} hours",),
        )
        return self._serialize(rows, fmt)

    async def export_hardware_hourly(self, days: int = 7, fmt: str = "json") -> bytes:
        rows = await self._query(
            """SELECT hour_bucket as timestamp, metric_type, metric_name,
                      avg_value, min_value, max_value, sample_count, dimensions
               FROM infra_metrics_hourly
               WHERE hour_bucket >= strftime('%Y-%m-%d %H', datetime('now', ?))
               ORDER BY timestamp""",
            (f"-{days * 24} hours",),
        )
        return self._serialize(rows, fmt)

    async def export_agents(self, hours: int = 24, fmt: str = "json") -> bytes:
        rows = await self._query(
            """SELECT execution_id, agent_name, session_id, user_id,
                      start_time, end_time, duration_ms, status,
                      tokens_input, tokens_output, tools_called, error_msg, created_at
               FROM agent_exec_metrics
               WHERE created_at >= datetime('now', ?)
               ORDER BY created_at DESC""",
            (f"-{hours} hours",),
        )
        return self._serialize(rows, fmt)

    async def export_mcp(self, hours: int = 24, fmt: str = "json") -> bytes:
        rows = await self._query(
            """SELECT exec_id, mcp_server, tool_name, session_id, user_id,
                      execution_time_ms, success, error_message, created_at
               FROM mcp_exec_metrics
               WHERE created_at >= datetime('now', ?)
               ORDER BY created_at DESC""",
            (f"-{hours} hours",),
        )
        return self._serialize(rows, fmt)

    async def export_llm(self, hours: int = 24, fmt: str = "json") -> bytes:
        rows = await self._query(
            """SELECT request_id, model_name, provider, prompt_tokens,
                      completion_tokens, response_time_ms, success, session_id, created_at
               FROM llm_metrics
               WHERE created_at >= datetime('now', ?)
               ORDER BY created_at DESC""",
            (f"-{hours} hours",),
        )
        return self._serialize(rows, fmt)

    async def export_alerts(self, hours: int = 24, fmt: str = "json") -> bytes:
        rows = await self._query(
            """SELECT alert_id, rule_id, rule_name, metric_value, threshold,
                      severity, message, acknowledged, created_at, acknowledged_at
               FROM alert_history
               WHERE created_at >= datetime('now', ?)
               ORDER BY created_at DESC""",
            (f"-{hours} hours",),
        )
        return self._serialize(rows, fmt)

    # ── Internal helpers ──────────────────────────────────────────────────

    async def _query(self, sql: str, params: tuple) -> list[dict]:
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                cur = await db.execute(sql, params)
                return [dict(r) for r in await cur.fetchall()]
        except Exception as exc:
            logger.warning(f"MonitoringExporter query error: {exc}")
            return []

    def _serialize(self, rows: list[dict], fmt: str) -> bytes:
        if not rows:
            if fmt == "json":
                return b"[]"
            return b""

        if fmt == "json":
            return json.dumps(rows, indent=2, default=str).encode("utf-8")

        if fmt == "csv":
            import csv
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
            return buf.getvalue().encode("utf-8")

        if fmt == "excel":
            try:
                import openpyxl
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.append(list(rows[0].keys()))
                for row in rows:
                    ws.append([str(v) if v is not None else "" for v in row.values()])
                buf = io.BytesIO()
                wb.save(buf)
                return buf.getvalue()
            except ImportError:
                logger.warning("openpyxl not installed — exporting as JSON instead")
                return self._serialize(rows, "json")

        return b""


monitoring_exporter = MonitoringExporter()
