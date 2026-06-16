"""High-level monitoring service used by API routes and the UI."""

from __future__ import annotations

from loguru import logger


class MonitoringService:

    async def get_platform_summary(self) -> dict:
        """All-in-one summary for the monitoring overview card."""
        from monitoring.collector import metrics_collector
        from monitoring.tracker import agent_tracker, mcp_tracker, llm_tracker
        from monitoring.alerting import alert_manager

        hw = metrics_collector.get_current()
        agent_s = await agent_tracker.get_stats(hours=1)
        mcp_s = await mcp_tracker.get_stats(hours=1)
        llm_s = await llm_tracker.get_stats(hours=1)
        alerts = await alert_manager.get_active_count()

        return {
            "hardware": hw,
            "agents": agent_s.get("summary", {}),
            "mcp": mcp_s.get("summary", {}),
            "llm": llm_s.get("summary", {}),
            "active_alerts": alerts,
        }

    async def get_hardware_history(
        self,
        metric_type: str,
        metric_name: str,
        hours: int = 1,
    ) -> list[dict]:
        """Return time-series rows for a single metric, raw or hourly."""
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                if hours > 24:
                    cur = await db.execute(
                        """SELECT hour_bucket as timestamp,
                                  avg_value as value, min_value, max_value
                           FROM infra_metrics_hourly
                           WHERE metric_type=? AND metric_name=?
                           AND hour_bucket >= strftime('%Y-%m-%d %H', datetime('now', ?))
                           ORDER BY timestamp""",
                        (metric_type, metric_name, f"-{hours} hours"),
                    )
                else:
                    cur = await db.execute(
                        """SELECT timestamp, metric_value as value
                           FROM infra_metrics
                           WHERE metric_type=? AND metric_name=?
                           AND timestamp >= datetime('now', ?)
                           ORDER BY timestamp""",
                        (metric_type, metric_name, f"-{hours} hours"),
                    )
                return [dict(r) for r in await cur.fetchall()]
        except Exception as exc:
            logger.warning(f"MonitoringService hardware_history: {exc}")
            return []

    async def get_gpu_process_table(self) -> list[dict]:
        """Current GPU processes merged with system process names."""
        from monitoring.collector import metrics_collector
        hw = metrics_collector.get_current()
        rows: list[dict] = []
        for gpu in hw.get("gpu", []):
            for proc in gpu.get("active_processes", []):
                name = "unknown"
                try:
                    import psutil
                    name = psutil.Process(proc["pid"]).name()
                except Exception:
                    pass
                rows.append({
                    "gpu_name": gpu.get("gpu_name", "GPU"),
                    "pid": proc.get("pid", 0),
                    "process_name": name,
                    "gpu_memory_mb": proc.get("gpu_memory_mb", 0),
                })
        rows.sort(key=lambda r: r["gpu_memory_mb"], reverse=True)
        return rows

    async def get_disk_table(self) -> list[dict]:
        from monitoring.collector import metrics_collector
        hw = metrics_collector.get_current()
        return hw.get("disk", {}).get("partitions", [])

    async def get_system_uptime(self) -> str:
        try:
            import psutil, time
            boot = psutil.boot_time()
            up = int(time.time() - boot)
            d, r = divmod(up, 86400)
            h, r = divmod(r, 3600)
            m, _ = divmod(r, 60)
            return f"{d}d {h}h {m}m" if d else f"{h}h {m}m"
        except Exception:
            return "N/A"


monitoring_service = MonitoringService()
