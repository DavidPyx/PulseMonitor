"""GPU monitor interface with platform-specific backend selection."""

import sys
from dataclasses import dataclass
from typing import Any, Protocol

from PySide6.QtCore import QObject, Signal


@dataclass(frozen=True)
class GpuSample:
    """Peak engine utilization and shared memory reported by a backend."""

    peak_engine_usage_percent: float
    shared_memory_used_bytes: int | None
    process_usage_percent_by_pid: tuple[tuple[int, float], ...] = ()


class _GpuBackend(Protocol):
    model: str | None
    sample_updated: Any
    status_changed: Any

    def start(self) -> None: ...

    def stop(self) -> None: ...


class GpuMonitor(QObject):
    """Forward telemetry from the current platform's GPU backend."""

    sample_updated = Signal(object)
    status_changed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.model: str | None = None
        self._backend: _GpuBackend | None = None

        if sys.platform.startswith("linux"):
            from src.monitoring.platforms.linux_gpu import IntelGpuTopMonitor

            backend = IntelGpuTopMonitor(self)
            self._backend = backend
            self.model = backend.model
            backend.sample_updated.connect(self.sample_updated.emit)
            backend.status_changed.connect(self.status_changed.emit)

    def start(self) -> None:
        if self._backend is None:
            self.status_changed.emit("GPU telemetry is not supported on this platform")
            return
        self._backend.start()

    def stop(self) -> None:
        if self._backend is not None:
            self._backend.stop()
