import sys
from types import ModuleType, SimpleNamespace

import pytest

from than.monitor.gpu import NO_READING, RETRY_S, GpuReader


class FakeNvmlError(Exception):
    def __init__(self, value):
        super().__init__(value)
        self.value = value


class FakeNvml(ModuleType):
    """A fake pynvml. Set `errors[function name]` to make that function raise."""

    NVMLError = FakeNvmlError
    NVML_ERROR_NOT_SUPPORTED = 3
    NVML_ERROR_GPU_IS_LOST = 15
    NVML_TEMPERATURE_GPU = 0

    def __init__(self):
        super().__init__("pynvml")
        self.calls = []
        self.errors = {}

    def _call(self, name, result=None):
        self.calls.append(name)
        if name in self.errors:
            raise self.errors[name]
        return result

    def nvmlInit(self):
        self._call("init")

    def nvmlShutdown(self):
        self._call("shutdown")

    def nvmlDeviceGetHandleByIndex(self, index):
        return self._call("handle", f"gpu{index}")

    def nvmlDeviceGetUtilizationRates(self, handle):
        assert handle == "gpu0"
        return self._call("util", SimpleNamespace(gpu=42, memory=7))

    def nvmlDeviceGetTemperature(self, handle, sensor):
        assert (handle, sensor) == ("gpu0", self.NVML_TEMPERATURE_GPU)
        return self._call("temp", 66)


@pytest.fixture
def nvml(monkeypatch):
    fake = FakeNvml()
    monkeypatch.setitem(sys.modules, "pynvml", fake)
    return fake


@pytest.fixture
def clock():
    return SimpleNamespace(now=1000.0)


@pytest.fixture
def reader(clock):
    return GpuReader(clock=lambda: clock.now)


def test_reads_percent_and_temperature(nvml, reader):
    assert reader.read(on_battery=False) == (42.0, 66.0)


def test_init_is_lazy_and_happens_once(nvml, reader):
    assert nvml.calls == []
    reader.read(on_battery=False)
    reader.read(on_battery=False)
    assert nvml.calls.count("init") == 1


def test_battery_never_touches_nvml(nvml, reader):
    assert reader.read(on_battery=True) == NO_READING
    assert nvml.calls == []


def test_unplugging_closes_nvml_once_and_replugging_reopens_at_once(nvml, reader):
    reader.read(on_battery=False)
    for _ in range(3):
        assert reader.read(on_battery=True) == NO_READING
    assert nvml.calls.count("shutdown") == 1
    assert reader.read(on_battery=False) != NO_READING
    assert nvml.calls.count("init") == 2


def test_no_driver_retries_once_per_interval(nvml, reader, clock):
    nvml.errors["init"] = FakeNvmlError(9)
    for _ in range(5):
        assert reader.read(on_battery=False) == NO_READING
    clock.now += RETRY_S - 1
    reader.read(on_battery=False)
    assert nvml.calls == ["init"]

    del nvml.errors["init"]
    clock.now += 1
    assert reader.read(on_battery=False).temp == 66.0


def test_missing_package(monkeypatch, reader):
    monkeypatch.setitem(sys.modules, "pynvml", None)  # importing it raises ImportError
    assert reader.read(on_battery=False) == NO_READING


def test_no_gpu_releases_nvml(nvml, reader):
    nvml.errors["handle"] = FakeNvmlError(6)
    assert reader.read(on_battery=False) == NO_READING
    assert nvml.calls == ["init", "handle", "shutdown"]


@pytest.mark.parametrize(("broken", "expected"), [("util", (None, 66.0)), ("temp", (42.0, None))])
def test_unsupported_metric_only_loses_itself(nvml, reader, broken, expected):
    nvml.errors[broken] = FakeNvmlError(nvml.NVML_ERROR_NOT_SUPPORTED)
    assert reader.read(on_battery=False) == expected
    assert "shutdown" not in nvml.calls


def test_lost_gpu_closes_then_recovers(nvml, reader, clock):
    reader.read(on_battery=False)
    nvml.errors["temp"] = FakeNvmlError(nvml.NVML_ERROR_GPU_IS_LOST)
    assert reader.read(on_battery=False) == NO_READING
    assert nvml.calls[-1] == "shutdown"

    del nvml.errors["temp"]
    assert reader.read(on_battery=False) == NO_READING  # not 60 seconds yet
    clock.now += RETRY_S
    assert reader.read(on_battery=False) == (42.0, 66.0)


def test_shutdown_error_is_swallowed(nvml, reader):
    reader.read(on_battery=False)
    nvml.errors["shutdown"] = FakeNvmlError(1)
    reader.close()
    reader.close()
    assert nvml.calls.count("shutdown") == 1


def test_repeated_failure_logs_once(nvml, reader, clock, caplog):
    caplog.set_level("INFO")
    nvml.errors["init"] = FakeNvmlError(9)
    for _ in range(3):
        reader.read(on_battery=False)
        clock.now += RETRY_S
    assert len(caplog.records) == 1
