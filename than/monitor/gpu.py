"""Reads an NVIDIA GPU through NVML, without calling nvidia-smi."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any, NamedTuple

log = logging.getLogger(__name__)

RETRY_S = 60.0


class GpuReading(NamedTuple):
    percent: float | None = None
    temp: float | None = None


NO_READING = GpuReading()


class GpuReader:
    """Opens NVML on first use. With no GPU or driver it returns None and retries later."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._nvml: Any = None  # the pynvml module, set only while open
        self._handle: Any = None
        self._last_attempt: float | None = None
        self._logged = False

    def read(self, on_battery: bool) -> GpuReading:
        """Measure the first GPU. On battery NVML is closed so the discrete GPU can sleep."""
        if on_battery:
            self.close()
            self._last_attempt = None  # readings return as soon as it's plugged in
            return NO_READING
        if not self._ensure_open():
            return NO_READING
        try:
            return GpuReading(self._utilization(), self._temperature())
        except Exception as exc:  # GPU lost, driver just updated...
            self._log_once(exc)
            self.close()
            return NO_READING

    def close(self) -> None:
        nvml, self._nvml, self._handle = self._nvml, None, None
        if nvml is not None:
            _shutdown(nvml)

    def _ensure_open(self) -> bool:
        if self._nvml is not None:
            return True
        now = self._clock()
        if self._last_attempt is not None and now - self._last_attempt < RETRY_S:
            return False
        self._last_attempt = now
        return self._open()

    def _open(self) -> bool:
        try:
            import pynvml

            pynvml.nvmlInit()
        except Exception as exc:  # package missing, no driver
            self._log_once(exc)
            return False
        try:
            self._handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        except Exception as exc:  # driver but no GPU
            self._log_once(exc)
            _shutdown(pynvml)
            return False
        self._nvml = pynvml
        self._logged = False
        return True

    def _utilization(self) -> float | None:
        rates = self._query(self._nvml.nvmlDeviceGetUtilizationRates)
        return None if rates is None else float(rates.gpu)

    def _temperature(self) -> float | None:
        value = self._query(self._nvml.nvmlDeviceGetTemperature, self._nvml.NVML_TEMPERATURE_GPU)
        return None if value is None else float(value)

    def _query(self, func: Callable[..., Any], *args: Any) -> Any | None:
        """Call one NVML function. A metric the card doesn't support is the only one lost."""
        try:
            return func(self._handle, *args)
        except self._nvml.NVMLError as exc:
            if exc.value == self._nvml.NVML_ERROR_NOT_SUPPORTED:
                return None
            raise

    def _log_once(self, exc: Exception) -> None:
        if not self._logged:
            self._logged = True
            log.info("Could not read the NVIDIA GPU, will retry: %s", exc)


def _shutdown(nvml: Any) -> None:
    try:
        nvml.nvmlShutdown()
    except Exception as exc:
        log.debug("NVML did not shut down cleanly: %s", exc)
