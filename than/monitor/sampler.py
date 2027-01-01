"""Measures the PC with psutil, NVML and a few system calls."""

from __future__ import annotations

import logging
import os
import re
import sys
import time
from collections.abc import Callable
from typing import TypeVar

import psutil

from than import macos
from than.core.types import ProcInfo, Snapshot
from than.monitor import winapi
from than.monitor.gpu import NO_READING, GpuReader

log = logging.getLogger(__name__)
T = TypeVar("T")

native = macos if macos.ON_MAC else winapi

_GIB = 1024**3
_MIB = 1024**2
_IDLE_PROCESS = "System Idle Process"

# Virtual adapters always claim to be up, even with the cable out, so they don't count.
# "* 3" at the end is Windows' hidden Wi-Fi Direct adapter, in every display language.
_VIRTUAL_NIC = re.compile(
    r"loopback|vethernet|vmware|vmnet|virtualbox|vboxnet|hyper-v|wsl|bluetooth"
    r"|tailscale|zerotier|wireguard|openvpn|nordlynx|hamachi|radmin|vpn"
    r"|\*\s*\d+$|^(lo\d*$|docker|veth|virbr|br-|tun|tap|wg\d)",
    re.IGNORECASE,
)


class Sampler:
    """Use from a single thread: psutil keeps separate CPU baselines per thread."""

    def __init__(self, gpu: GpuReader | None = None, clock: Callable[[], float] = time.time) -> None:
        self._gpu = gpu or GpuReader()
        self._clock = clock
        self._cpu_primed = False
        self._failed: set[str] = set()
        self._procs: dict[int, psutil.Process] = {}

    def sample(self) -> Snapshot:
        """Take one sample, never raising. A broken sensor just leaves its field as None."""
        ram_percent, ram_used, ram_total = self._safe("ram", _ram, (None, None, None))
        battery, plugged = self._safe("battery", _battery, (None, None))
        gpu = NO_READING  # no Mac has an NVIDIA card any more
        if not macos.ON_MAC:
            gpu = self._safe("gpu", lambda: self._gpu.read(on_battery=plugged is False), NO_READING)
        return Snapshot(
            ts=self._clock(),
            cpu_percent=self._safe("cpu", self._cpu, None),
            gpu_percent=gpu.percent,
            gpu_temp=gpu.temp,
            heat=self._safe("heat", macos.heat_level, None),
            ram_percent=ram_percent,
            ram_used_gb=ram_used,
            ram_total_gb=ram_total,
            battery_percent=battery,
            plugged=plugged,
            disk_free_percent=self._safe("disk", _disk_free, None),
            net_ok=self._safe("net", _net_ok, None),
            idle_seconds=self._safe("idle", native.idle_seconds, 0.0),
            fullscreen=self._safe("fullscreen", native.is_fullscreen_app, False),
            screens=self._safe("screens", native.screen_count, None),
        )

    def top_processes(self, by: str = "ram", n: int = 7) -> list[ProcInfo]:
        """The n heaviest apps, with processes of the same name merged.

        CPU is the average since the previous call, so the first call always gives 0.
        """
        if by not in ("ram", "cpu"):
            raise ValueError(f"by must be 'ram' or 'cpu', not {by!r}")
        self._safe("pids", self._refresh_processes, None)
        infos = [info for proc in list(self._procs.values()) if (info := self._read_process(proc))]
        key = (lambda p: p.cpu_percent) if by == "cpu" else (lambda p: p.ram_mb)
        return sorted(_group_by_name(infos), key=key, reverse=True)[:n]

    def close(self) -> None:
        self._procs.clear()
        self._gpu.close()

    def _safe(self, name: str, read: Callable[[], T], default: T) -> T:
        """Run one measurement. On error return the default and log it only the first time."""
        try:
            return read()
        except Exception as exc:
            if name not in self._failed:
                self._failed.add(name)
                log.warning("Could not measure %s: %r", name, exc)
            return default

    def _cpu(self) -> float | None:
        # psutil compares with the previous call, so the first number is a meaningless 0
        value = psutil.cpu_percent(interval=None)
        if not self._cpu_primed:
            self._cpu_primed = True
            return None
        return value

    def _refresh_processes(self) -> None:
        """Keep old Process objects so cpu_percent has a baseline; drop dead ones and reused PIDs."""
        alive: dict[int, psutil.Process] = {}
        for pid in psutil.pids():
            if pid == 0:  # System Idle Process
                continue
            try:
                known = self._procs.get(pid)
                # is_running() also compares creation time, so it spots a PID given to another process
                alive[pid] = known if known is not None and known.is_running() else psutil.Process(pid)
            except psutil.Error:
                continue
        self._procs = alive

    def _read_process(self, proc: psutil.Process) -> ProcInfo | None:
        try:
            name = proc.name()
            if not name or name == _IDLE_PROCESS:
                return None
            cpu = proc.cpu_percent(interval=None) / (psutil.cpu_count() or 1)
            return ProcInfo(name, proc.pid, proc.memory_info().rss / _MIB, cpu)
        except psutil.NoSuchProcess:
            self._procs.pop(proc.pid, None)
        except (psutil.Error, OSError):  # usually AccessDenied on system processes
            pass
        return None


def _group_by_name(infos: list[ProcInfo]) -> list[ProcInfo]:
    """Add up RAM and CPU by name. The PID is that of the group's biggest RAM user."""
    groups: dict[str, list[ProcInfo]] = {}
    for info in infos:
        groups.setdefault(info.name, []).append(info)
    return [
        ProcInfo(
            name=name,
            pid=max(group, key=lambda p: p.ram_mb).pid,
            ram_mb=sum(p.ram_mb for p in group),
            cpu_percent=min(100.0, sum(p.cpu_percent for p in group)),
        )
        for name, group in groups.items()
    ]


def _ram() -> tuple[float | None, float | None, float | None]:
    mem = psutil.virtual_memory()
    return mem.percent, (mem.total - mem.available) / _GIB, mem.total / _GIB


def _battery() -> tuple[float | None, bool | None]:
    battery = psutil.sensors_battery()
    if battery is None:  # desktop PC
        return None, None
    return float(battery.percent), battery.power_plugged


def _system_drive() -> str:
    if sys.platform == "win32":
        return os.environ.get("SystemDrive", "C:") + "\\"  # noqa: SIM112 - the real name on Windows
    return "/"


def _disk_free() -> float | None:
    usage = psutil.disk_usage(_system_drive())
    return usage.free / usage.total * 100


def _net_ok() -> bool | None:
    """Whether a real network adapter is up. Only asks the OS and sends no packets."""
    if macos.ON_MAC:  # adapters on a Mac stay up without a cable or Wi-Fi
        return macos.is_online()
    real = [stats.isup for name, stats in psutil.net_if_stats().items() if not _VIRTUAL_NIC.search(name)]
    return any(real) if real else None
