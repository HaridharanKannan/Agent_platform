"""
Background hardware metrics collector.

Collects CPU, RAM, disk, network, GPU metrics every 5 seconds.
Stores raw data to DB, maintains an in-memory ring buffer, and
runs hourly aggregation automatically.  Designed for zero blocking
of agent execution: all DB writes are fire-and-forget tasks.
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

from loguru import logger

_RING_SIZE = 720   # 1 hour worth of 5-second samples


class MetricsCollector:
    def __init__(self) -> None:
        self._running = False
        self._task: asyncio.Task | None = None
        self._ring: dict[str, deque] = {}       # key → deque[(ts, value)]
        self._current: dict[str, Any] = {}      # latest full snapshot
        self._interval = 5                      # collection interval (seconds)
        self._agg_interval = 3600               # hourly aggregation (seconds)
        self._last_agg = 0.0

    # ── Public ──────────────────────────────────────────────────────────

    def get_current(self) -> dict:
        """Return the most recent hardware snapshot."""
        return dict(self._current)

    def get_ring(self, key: str, n: int = 60) -> list[tuple]:
        """Return last n (timestamp, value) samples for a metric key."""
        buf = self._ring.get(key, deque())
        items = list(buf)
        return items[-n:] if len(items) > n else items

    def get_sparkline(self, key: str, n: int = 30) -> tuple[list, list]:
        """Return (timestamps, values) lists for chart rendering."""
        ring = self.get_ring(key, n)
        if not ring:
            return [], []
        tss = [r[0][11:19] for r in ring]   # HH:MM:SS
        vals = [round(r[1], 2) for r in ring]
        return tss, vals

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._last_agg = time.monotonic()
        self._task = asyncio.ensure_future(self._loop())
        logger.info("MetricsCollector started.")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()

    # ── Collection loop ──────────────────────────────────────────────────

    async def _loop(self) -> None:
        while self._running:
            try:
                snapshot = await self._collect()
                self._current = snapshot
                self._update_rings(snapshot)
                asyncio.ensure_future(self._persist(snapshot))

                now = time.monotonic()
                if now - self._last_agg >= self._agg_interval:
                    asyncio.ensure_future(self._aggregate())
                    self._last_agg = now
            except Exception as exc:
                logger.debug(f"MetricsCollector loop error (non-fatal): {exc}")
            await asyncio.sleep(self._interval)

    # ── Hardware snapshot ────────────────────────────────────────────────

    async def _collect(self) -> dict:
        ts = datetime.now(timezone.utc).isoformat()
        snapshot: dict = {"timestamp": ts}

        # ── CPU ──────────────────────────────────────────────────────────
        try:
            import psutil
            cpu_pct = psutil.cpu_percent(interval=None)
            freq = psutil.cpu_freq()
            per_core = psutil.cpu_percent(interval=None, percpu=True)
            snapshot["cpu"] = {
                "usage_percent": cpu_pct,
                "frequency_mhz": round(freq.current, 1) if freq else 0,
                "logical_cores": psutil.cpu_count(logical=True) or 1,
                "physical_cores": psutil.cpu_count(logical=False) or 1,
                "per_core_percent": per_core or [],
                "temperature_celsius": self._cpu_temp(),
            }
        except Exception as exc:
            snapshot["cpu"] = {"usage_percent": 0, "temperature_celsius": 0,
                               "frequency_mhz": 0, "logical_cores": 0,
                               "physical_cores": 0, "per_core_percent": [],
                               "error": str(exc)}

        # ── RAM ──────────────────────────────────────────────────────────
        try:
            import psutil
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            snapshot["ram"] = {
                "total_gb": round(mem.total / 1e9, 2),
                "used_gb": round(mem.used / 1e9, 2),
                "available_gb": round(mem.available / 1e9, 2),
                "percent": mem.percent,
                "swap_used_gb": round(swap.used / 1e9, 2),
                "swap_total_gb": round(swap.total / 1e9, 2),
                "swap_percent": swap.percent,
            }
        except Exception as exc:
            snapshot["ram"] = {"percent": 0, "used_gb": 0, "total_gb": 0, "error": str(exc)}

        # ── Disk ─────────────────────────────────────────────────────────
        try:
            import psutil
            partitions = []
            for part in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    partitions.append({
                        "device": part.device,
                        "mountpoint": part.mountpoint,
                        "fstype": part.fstype,
                        "total_gb": round(usage.total / 1e9, 2),
                        "used_gb": round(usage.used / 1e9, 2),
                        "free_gb": round(usage.free / 1e9, 2),
                        "percent": usage.percent,
                    })
                except (PermissionError, OSError):
                    continue

            io = psutil.disk_io_counters()
            read_ps = write_ps = 0
            if io:
                prev_io = self._current.get("_disk_io", {})
                prev_ts = self._current.get("_disk_io_ts", 0)
                now_ts = time.monotonic()
                dt = (now_ts - prev_ts) if prev_ts else self._interval
                if prev_io and dt > 0:
                    read_ps = max(0, (io.read_bytes - prev_io.get("rb", 0)) / dt)
                    write_ps = max(0, (io.write_bytes - prev_io.get("wb", 0)) / dt)
                snapshot["_disk_io"] = {"rb": io.read_bytes, "wb": io.write_bytes}
                snapshot["_disk_io_ts"] = now_ts

            snapshot["disk"] = {
                "partitions": partitions,
                "read_mb_s": round(read_ps / 1e6, 3),
                "write_mb_s": round(write_ps / 1e6, 3),
                "read_iops": 0,
                "write_iops": 0,
            }
        except Exception as exc:
            snapshot["disk"] = {"partitions": [], "read_mb_s": 0, "write_mb_s": 0, "error": str(exc)}

        # ── Network ──────────────────────────────────────────────────────
        try:
            import psutil
            net = psutil.net_io_counters()
            try:
                conns = len(psutil.net_connections(kind="inet"))
            except Exception:
                conns = 0
            prev_net = self._current.get("_net_io", {})
            prev_net_ts = self._current.get("_net_io_ts", 0)
            now_ts2 = time.monotonic()
            dt2 = (now_ts2 - prev_net_ts) if prev_net_ts else self._interval
            upload_mbps = download_mbps = 0
            if prev_net and dt2 > 0:
                upload_mbps = round(max(0, (net.bytes_sent - prev_net.get("bs", 0)) / dt2) / 1e6 * 8, 3)
                download_mbps = round(max(0, (net.bytes_recv - prev_net.get("br", 0)) / dt2) / 1e6 * 8, 3)
            snapshot["network"] = {
                "bytes_sent_total": net.bytes_sent,
                "bytes_recv_total": net.bytes_recv,
                "upload_mbps": upload_mbps,
                "download_mbps": download_mbps,
                "active_connections": conns,
            }
            snapshot["_net_io"] = {"bs": net.bytes_sent, "br": net.bytes_recv}
            snapshot["_net_io_ts"] = now_ts2
        except Exception as exc:
            snapshot["network"] = {"upload_mbps": 0, "download_mbps": 0,
                                   "active_connections": 0, "error": str(exc)}

        # ── GPU ──────────────────────────────────────────────────────────
        snapshot["gpu"] = await self._collect_gpu()

        return snapshot

    def _cpu_temp(self) -> float:
        try:
            import psutil
            temps = psutil.sensors_temperatures() or {}
            for name, entries in temps.items():
                n = name.lower()
                if "cpu" in n or "core" in n or "package" in n or "k10" in n:
                    return round(max((e.current for e in entries if e.current), default=0), 1)
        except Exception:
            pass
        return 0.0

    async def _collect_gpu(self) -> list[dict]:
        gpus: list[dict] = []

        # ── NVIDIA via pynvml ──────────────────────────────────────────
        try:
            import pynvml  # type: ignore
            pynvml.nvmlInit()
            count = pynvml.nvmlDeviceGetCount()
            for i in range(count):
                h = pynvml.nvmlDeviceGetHandleByIndex(i)
                name = pynvml.nvmlDeviceGetName(h)
                if isinstance(name, bytes):
                    name = name.decode()
                mem = pynvml.nvmlDeviceGetMemoryInfo(h)
                util = pynvml.nvmlDeviceGetUtilizationRates(h)
                try:
                    temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
                except Exception:
                    temp = 0
                try:
                    power = pynvml.nvmlDeviceGetPowerUsage(h) / 1000.0
                except Exception:
                    power = 0
                try:
                    fan = pynvml.nvmlDeviceGetFanSpeed(h)
                except Exception:
                    fan = 0
                procs: list[dict] = []
                try:
                    for p in pynvml.nvmlDeviceGetComputeRunningProcesses(h):
                        procs.append({"pid": p.pid,
                                      "gpu_memory_mb": round(p.usedGpuMemory / 1e6, 1)})
                except Exception:
                    pass
                vram_pct = round(mem.used / mem.total * 100, 1) if mem.total else 0
                gpus.append({
                    "index": i, "gpu_name": name, "vendor": "NVIDIA",
                    "gpu_utilization_percent": util.gpu,
                    "vram_total_mb": round(mem.total / 1e6, 1),
                    "vram_used_mb": round(mem.used / 1e6, 1),
                    "vram_free_mb": round(mem.free / 1e6, 1),
                    "vram_percent": vram_pct,
                    "temperature_celsius": temp,
                    "power_draw_watts": round(power, 1),
                    "fan_speed_percent": fan,
                    "active_processes": procs,
                })
            if gpus:
                return gpus
        except Exception:
            pass

        # ── AMD via rocm-smi ───────────────────────────────────────────
        try:
            import subprocess
            import json as _j
            r = subprocess.run(
                ["rocm-smi", "--showuse", "--showmemuse", "--showtemp", "--json"],
                capture_output=True, text=True, timeout=3
            )
            if r.returncode == 0:
                data = _j.loads(r.stdout)
                for card_id, info in data.items():
                    if not card_id.startswith("card"):
                        continue
                    gpus.append({
                        "index": len(gpus),
                        "gpu_name": info.get("Card series", "AMD GPU"),
                        "vendor": "AMD",
                        "gpu_utilization_percent": float(info.get("GPU use (%)", 0)),
                        "vram_total_mb": 0,
                        "vram_used_mb": 0,
                        "vram_free_mb": 0,
                        "vram_percent": float(info.get("GPU memory use (%)", 0)),
                        "temperature_celsius": float(info.get("Temperature (Sensor junction) (C)", 0)),
                        "power_draw_watts": 0,
                        "fan_speed_percent": 0,
                        "active_processes": [],
                    })
            if gpus:
                return gpus
        except Exception:
            pass

        # ── Intel via intel_gpu_top (optional) ────────────────────────
        try:
            import subprocess
            r = subprocess.run(
                ["intel_gpu_top", "-J", "-s", "1"],
                capture_output=True, text=True, timeout=3
            )
            if r.returncode == 0 and r.stdout.strip():
                import json as _j
                data = _j.loads(r.stdout.strip().split("\n")[0])
                engines = data.get("engines", {})
                render_pct = engines.get("Render/3D/0", {}).get("busy", 0)
                gpus.append({
                    "index": 0, "gpu_name": "Intel Integrated GPU", "vendor": "Intel",
                    "gpu_utilization_percent": render_pct,
                    "vram_total_mb": 0, "vram_used_mb": 0, "vram_free_mb": 0,
                    "vram_percent": 0, "temperature_celsius": 0,
                    "power_draw_watts": data.get("power", {}).get("GPU", 0),
                    "fan_speed_percent": 0, "active_processes": [],
                })
        except Exception:
            pass

        return gpus

    # ── Ring buffer ──────────────────────────────────────────────────────

    def _update_rings(self, snapshot: dict) -> None:
        ts = snapshot.get("timestamp", "")

        def _add(key: str, value: float) -> None:
            if key not in self._ring:
                self._ring[key] = deque(maxlen=_RING_SIZE)
            self._ring[key].append((ts, round(float(value), 3)))

        cpu = snapshot.get("cpu", {})
        _add("cpu.usage_percent", cpu.get("usage_percent", 0))
        _add("cpu.temperature_celsius", cpu.get("temperature_celsius", 0))
        _add("cpu.frequency_mhz", cpu.get("frequency_mhz", 0))

        ram = snapshot.get("ram", {})
        _add("ram.percent", ram.get("percent", 0))
        _add("ram.used_gb", ram.get("used_gb", 0))

        net = snapshot.get("network", {})
        _add("network.upload_mbps", net.get("upload_mbps", 0))
        _add("network.download_mbps", net.get("download_mbps", 0))
        _add("network.active_connections", net.get("active_connections", 0))

        disk = snapshot.get("disk", {})
        _add("disk.read_mb_s", disk.get("read_mb_s", 0))
        _add("disk.write_mb_s", disk.get("write_mb_s", 0))

        for gpu in snapshot.get("gpu", []):
            idx = gpu.get("index", 0)
            _add(f"gpu.{idx}.vram_percent", gpu.get("vram_percent", 0))
            _add(f"gpu.{idx}.utilization", gpu.get("gpu_utilization_percent", 0))
            _add(f"gpu.{idx}.temperature", gpu.get("temperature_celsius", 0))
            _add(f"gpu.{idx}.power_watts", gpu.get("power_draw_watts", 0))

    # ── Persistence ──────────────────────────────────────────────────────

    async def _persist(self, snapshot: dict) -> None:
        try:
            from database.init_db import get_connection
            import json as _j

            ts = snapshot.get("timestamp", "")
            rows: list[tuple] = []

            cpu = snapshot.get("cpu", {})
            if cpu and "error" not in cpu:
                rows += [
                    (ts, "cpu", "usage_percent", cpu.get("usage_percent", 0), "{}"),
                    (ts, "cpu", "temperature_celsius", cpu.get("temperature_celsius", 0), "{}"),
                    (ts, "cpu", "frequency_mhz", cpu.get("frequency_mhz", 0), "{}"),
                ]

            ram = snapshot.get("ram", {})
            if ram and "error" not in ram:
                rows += [
                    (ts, "ram", "percent", ram.get("percent", 0), "{}"),
                    (ts, "ram", "used_gb", ram.get("used_gb", 0), "{}"),
                    (ts, "ram", "available_gb", ram.get("available_gb", 0), "{}"),
                    (ts, "ram", "swap_used_gb", ram.get("swap_used_gb", 0), "{}"),
                ]

            net = snapshot.get("network", {})
            if net and "error" not in net:
                rows += [
                    (ts, "network", "upload_mbps", net.get("upload_mbps", 0), "{}"),
                    (ts, "network", "download_mbps", net.get("download_mbps", 0), "{}"),
                    (ts, "network", "active_connections", net.get("active_connections", 0), "{}"),
                ]

            disk = snapshot.get("disk", {})
            if disk and "error" not in disk:
                rows += [
                    (ts, "disk", "read_mb_s", disk.get("read_mb_s", 0), "{}"),
                    (ts, "disk", "write_mb_s", disk.get("write_mb_s", 0), "{}"),
                ]
                for part in disk.get("partitions", []):
                    dim = _j.dumps({"device": part.get("device", ""), "mount": part.get("mountpoint", "")})
                    rows.append((ts, "disk", "partition_percent", part.get("percent", 0), dim))
                    rows.append((ts, "disk", "partition_used_gb", part.get("used_gb", 0), dim))

            for gpu in snapshot.get("gpu", []):
                idx = gpu.get("index", 0)
                dim = _j.dumps({"index": idx, "name": gpu.get("gpu_name", ""), "vendor": gpu.get("vendor", "")})
                rows += [
                    (ts, "gpu", "vram_used_mb", gpu.get("vram_used_mb", 0), dim),
                    (ts, "gpu", "vram_total_mb", gpu.get("vram_total_mb", 0), dim),
                    (ts, "gpu", "vram_percent", gpu.get("vram_percent", 0), dim),
                    (ts, "gpu", "utilization_percent", gpu.get("gpu_utilization_percent", 0), dim),
                    (ts, "gpu", "temperature_celsius", gpu.get("temperature_celsius", 0), dim),
                    (ts, "gpu", "power_draw_watts", gpu.get("power_draw_watts", 0), dim),
                    (ts, "gpu", "fan_speed_percent", gpu.get("fan_speed_percent", 0), dim),
                ]

            if rows:
                async with get_connection() as db:
                    await db.executemany(
                        "INSERT INTO infra_metrics "
                        "(timestamp, metric_type, metric_name, metric_value, dimensions) "
                        "VALUES (?,?,?,?,?)",
                        rows,
                    )
                    await db.commit()
        except Exception as exc:
            logger.debug(f"MetricsCollector persist error (non-fatal): {exc}")

    async def _aggregate(self) -> None:
        """Roll raw samples into hourly aggregates and prune old raw rows."""
        try:
            from database.init_db import get_connection
            async with get_connection() as db:
                await db.execute("""
                    INSERT OR REPLACE INTO infra_metrics_hourly
                        (hour_bucket, metric_type, metric_name,
                         avg_value, min_value, max_value, sample_count, dimensions)
                    SELECT
                        strftime('%Y-%m-%d %H', timestamp) AS hour_bucket,
                        metric_type, metric_name,
                        AVG(metric_value), MIN(metric_value), MAX(metric_value),
                        COUNT(*), dimensions
                    FROM infra_metrics
                    WHERE timestamp >= datetime('now', '-25 hours')
                    GROUP BY hour_bucket, metric_type, metric_name, dimensions
                """)
                await db.execute(
                    "DELETE FROM infra_metrics WHERE timestamp < datetime('now', '-24 hours')"
                )
                await db.commit()
            logger.info("Metrics hourly aggregation complete.")
        except Exception as exc:
            logger.warning(f"MetricsCollector aggregation error: {exc}")


metrics_collector = MetricsCollector()
