from types import SimpleNamespace

import psutil
import pytest

from than.monitor import sampler as sampler_module
from than.monitor.gpu import GpuReading
from than.monitor.sampler import Sampler

GIB = 1024**3
MIB = 1024**2


class FakeGpu:
    def __init__(self):
        self.on_battery = []
        self.closed = False

    def read(self, on_battery):
        self.on_battery.append(on_battery)
        return GpuReading(30.0, 60.0)

    def close(self):
        self.closed = True


class FakeProcess:
    def __init__(self, pid, name, ram_mb=1, cpu=0.0, error=None):
        self.pid = pid
        self._name = name
        self._ram = ram_mb
        self._cpu = cpu
        self.error = error
        self.running = True

    def is_running(self):
        return self.running

    def name(self):
        if self.error:
            raise self.error
        return self._name

    def cpu_percent(self, interval=None):
        return self._cpu

    def memory_info(self):
        return SimpleNamespace(rss=self._ram * MIB)


@pytest.fixture
def machine(monkeypatch):
    """A healthy laptop, plugged in."""
    fakes = {
        "cpu_percent": lambda interval=None: 25.0,
        "cpu_count": lambda: 4,
        "virtual_memory": lambda: SimpleNamespace(percent=75.0, total=16 * GIB, available=4 * GIB),
        "sensors_battery": lambda: SimpleNamespace(percent=80, power_plugged=True),
        "disk_usage": lambda path: SimpleNamespace(total=200, free=50),
        "net_if_stats": lambda: {"Wi-Fi": SimpleNamespace(isup=True)},
    }
    for name, fake in fakes.items():
        monkeypatch.setattr(psutil, name, fake, raising=False)
    monkeypatch.setattr(sampler_module.macos, "ON_MAC", False)
    monkeypatch.setattr(sampler_module.macos, "heat_level", lambda: 0)
    monkeypatch.setattr(sampler_module.native, "idle_seconds", lambda: 12.0)
    monkeypatch.setattr(sampler_module.native, "is_fullscreen_app", lambda: True)
    monkeypatch.setattr(sampler_module.native, "screen_count", lambda: 2)
    return monkeypatch


@pytest.fixture
def gpu():
    return FakeGpu()


@pytest.fixture
def sampler(machine, gpu):
    return Sampler(gpu=gpu, clock=lambda: 123.0)


@pytest.fixture
def processes(machine):
    """A pid -> FakeProcess dict playing the process table."""
    table = {}
    machine.setattr(psutil, "pids", lambda: list(table))

    def open_process(pid):
        if pid not in table or table[pid] is None:
            raise psutil.NoSuchProcess(pid)
        return table[pid]

    machine.setattr(psutil, "Process", open_process)
    return table


def boom(*_args, **_kwargs):
    raise RuntimeError("broken sensor")


def test_healthy_sample(sampler):
    sampler.sample()
    snap = sampler.sample()
    assert snap.ts == 123.0
    assert snap.cpu_percent == 25.0
    assert snap.cpu_temp is None
    assert (snap.gpu_percent, snap.gpu_temp) == (30.0, 60.0)
    assert (snap.ram_percent, snap.ram_used_gb, snap.ram_total_gb) == (75.0, 12.0, 16.0)
    assert (snap.battery_percent, snap.plugged) == (80.0, True)
    assert snap.disk_free_percent == 25.0
    assert snap.net_ok is True
    assert (snap.idle_seconds, snap.fullscreen, snap.screens) == (12.0, True, 2)


def test_first_cpu_value_is_none(sampler):
    assert sampler.sample().cpu_percent is None
    assert sampler.sample().cpu_percent == 25.0


@pytest.mark.parametrize(
    ("sensor", "missing"),
    [
        ("cpu_percent", {"cpu_percent"}),
        ("virtual_memory", {"ram_percent", "ram_used_gb", "ram_total_gb"}),
        ("sensors_battery", {"battery_percent", "plugged"}),
        ("disk_usage", {"disk_free_percent"}),
        ("net_if_stats", {"net_ok"}),
    ],
)
def test_one_broken_sensor_only_loses_its_fields(machine, sampler, caplog, sensor, missing):
    sampler.sample()
    machine.setattr(psutil, sensor, boom)
    snaps = [sampler.sample() for _ in range(3)]
    fields = set(snaps[0].__dataclass_fields__) - {"cpu_temp"}
    assert {name for name in fields if getattr(snaps[-1], name) is None} == missing
    assert len(caplog.records) == 1


def test_everything_broken_still_returns_snapshot(machine, sampler, gpu):
    for name in ("cpu_percent", "virtual_memory", "sensors_battery", "disk_usage", "net_if_stats"):
        machine.setattr(psutil, name, boom)
    machine.setattr(sampler_module.native, "idle_seconds", boom)
    machine.setattr(sampler_module.native, "is_fullscreen_app", boom)
    gpu.read = boom
    snap = sampler.sample()
    assert (snap.ram_percent, snap.gpu_temp, snap.net_ok) == (None, None, None)
    assert (snap.idle_seconds, snap.fullscreen) == (0.0, False)


@pytest.mark.parametrize(
    ("battery", "expected"),
    [
        (None, False),  # desktop PC
        (SimpleNamespace(percent=50, power_plugged=True), False),
        (SimpleNamespace(percent=50, power_plugged=None), False),
        (SimpleNamespace(percent=50, power_plugged=False), True),
    ],
)
def test_gpu_is_told_about_battery(machine, sampler, gpu, battery, expected):
    machine.setattr(psutil, "sensors_battery", lambda: battery)
    sampler.sample()
    assert gpu.on_battery == [expected]


@pytest.mark.parametrize(
    ("cards", "expected"),
    [
        ({"Wi-Fi": True}, True),
        ({"Ethernet": False, "Wi-Fi": True}, True),
        ({"Ethernet": False, "vEthernet (Default Switch)": True}, False),
        ({"Wi-Fi": False, "Tailscale": True, "Local Area Connection* 2": True}, False),
        ({"Wi-Fi": False, "Kết nối Vùng Cục bộ* 1": True, "Kết nối Mạng Bluetooth": True}, False),
        ({"Loopback Pseudo-Interface 1": True, "VMware Network Adapter VMnet8": True}, None),
        ({"VirtualBox Host-Only Network": True, "lo": True, "docker0": True}, None),
        ({}, None),
    ],
)
def test_network(machine, sampler, cards, expected):
    stats = {name: SimpleNamespace(isup=isup) for name, isup in cards.items()}
    machine.setattr(psutil, "net_if_stats", lambda: stats)
    assert sampler.sample().net_ok is expected


@pytest.mark.parametrize(
    ("platform", "drive", "expected"),
    [("win32", "D:", "D:\\"), ("win32", None, "C:\\"), ("linux", "D:", "/")],
)
def test_system_drive(monkeypatch, platform, drive, expected):
    monkeypatch.setattr(sampler_module, "sys", SimpleNamespace(platform=platform))
    monkeypatch.delenv("SystemDrive", raising=False)
    if drive:
        monkeypatch.setenv("SystemDrive", drive)
    assert sampler_module._system_drive() == expected


def test_same_name_processes_are_grouped(sampler, processes):
    processes[1] = FakeProcess(1, "chrome.exe", ram_mb=100, cpu=40)
    processes[2] = FakeProcess(2, "chrome.exe", ram_mb=300, cpu=20)
    processes[3] = FakeProcess(3, "game.exe", ram_mb=350, cpu=200)
    chrome, game = sampler.top_processes(by="ram")
    assert (chrome.name, chrome.pid, chrome.ram_mb, chrome.cpu_percent) == ("chrome.exe", 2, 400, 15.0)
    assert (game.name, game.cpu_percent) == ("game.exe", 50.0)
    assert [p.name for p in sampler.top_processes(by="cpu", n=1)] == ["game.exe"]


def test_cpu_is_capped_at_100(sampler, processes):
    processes[1] = FakeProcess(1, "a", cpu=390)
    processes[2] = FakeProcess(2, "a", cpu=390)
    assert sampler.top_processes(by="cpu")[0].cpu_percent == 100.0


def test_idle_process_is_skipped(sampler, processes):
    processes[0] = FakeProcess(0, "System Idle Process", cpu=400)
    processes[9] = FakeProcess(9, "System Idle Process", cpu=400)
    processes[4] = FakeProcess(4, "System")
    assert [p.name for p in sampler.top_processes()] == ["System"]


def test_inaccessible_and_dead_processes(sampler, processes):
    processes[1] = FakeProcess(1, "ok")
    processes[2] = FakeProcess(2, "secret", error=psutil.AccessDenied(2))
    processes[3] = FakeProcess(3, "dead", error=psutil.NoSuchProcess(3))
    processes[5] = None  # gone right after being listed
    assert [p.name for p in sampler.top_processes()] == ["ok"]
    assert set(sampler._procs) == {1, 2}


def test_process_objects_are_kept_and_dropped(sampler, processes):
    first = processes[1] = FakeProcess(1, "a")
    processes[2] = FakeProcess(2, "b")
    sampler.top_processes()
    del processes[2]
    sampler.top_processes()
    assert sampler._procs == {1: first}


def test_reused_pid_gets_a_new_object(sampler, processes):
    old = processes[1] = FakeProcess(1, "old")
    sampler.top_processes()
    old.running = False
    processes[1] = FakeProcess(1, "new")
    assert [p.name for p in sampler.top_processes()] == ["new"]


def test_pid_listing_failure_keeps_going(machine, sampler, processes):
    machine.setattr(psutil, "pids", boom)
    assert sampler.top_processes() == []


def test_unknown_sort_key_is_rejected(sampler):
    with pytest.raises(ValueError, match="by"):
        sampler.top_processes(by="disk")


def test_close(sampler, gpu, processes):
    processes[1] = FakeProcess(1, "a")
    sampler.top_processes()
    sampler.close()
    assert gpu.closed
    assert sampler._procs == {}


def test_real_machine():
    """Uses the real psutil to catch differences between systems."""
    sampler = Sampler(gpu=FakeGpu())
    try:
        sampler.sample()
        snap = sampler.sample()
        assert snap.cpu_percent is not None
        assert 0 < snap.ram_percent <= 100
        assert 0 <= snap.disk_free_percent <= 100
        assert sampler.top_processes(n=1)[0].ram_mb > 0
    finally:
        sampler.close()
