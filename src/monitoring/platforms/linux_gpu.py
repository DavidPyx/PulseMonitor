"""Linux Intel GPU model detection and optional telemetry."""

import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QProcess, Signal

from src.monitoring.gpu import GpuSample


def get_intel_gpu_model() -> str | None:
    """Identify an Intel DRM device through sysfs and pciutils when available."""
    for card in Path("/sys/class/drm").glob("card[0-9]*"):
        if not re.fullmatch(r"card\d+", card.name):
            continue

        device_path = card / "device"
        vendor_path = device_path / "vendor"
        device_id_path = device_path / "device"
        if not vendor_path.is_file() or not device_id_path.is_file():
            continue

        vendor = vendor_path.read_text(encoding="ascii").strip()
        if vendor.lower() != "0x8086":
            continue

        device_id = device_id_path.read_text(encoding="ascii").strip()
        pci_address = device_path.resolve().name
        try:
            result = subprocess.run(
                ["lspci", "-s", pci_address],
                capture_output=True,
                check=False,
                text=True,
                timeout=2,
            )
        except (OSError, subprocess.TimeoutExpired):
            return f"Intel GPU ({device_id})"

        if result.returncode == 0:
            description = result.stdout.partition(": ")[2].strip()
            description = re.sub(r"\s+\(rev [^)]+\)$", "", description)
            product_names = [
                match
                for match in re.findall(r"\[([^\]]+)\]", description)
                if not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{4}", match)
            ]
            if product_names:
                return product_names[0]
            if description:
                return description
        return f"Intel GPU ({device_id})"

    return None


def parse_intel_gpu_sample(data: Any) -> GpuSample | None:
    """Extract aggregate engine utilization and shared memory from one JSON sample."""
    if not isinstance(data, dict):
        return None

    engines = data.get("engines")
    if not isinstance(engines, dict):
        return None

    busy_values = [
        value
        for engine in engines.values()
        if isinstance(engine, dict)
        if (value := _number(engine.get("busy"))) is not None
    ]
    if not busy_values:
        return None

    clients = data.get("clients")
    shared_memory = _shared_memory_used(clients)
    process_usage = _process_engine_usage(clients)
    return GpuSample(max(busy_values), shared_memory, process_usage)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _shared_memory_used(clients: Any) -> int | None:
    if not isinstance(clients, dict):
        return None

    total = 0
    found_memory = False
    for client in clients.values():
        if not isinstance(client, dict):
            continue
        memory = client.get("memory")
        if not isinstance(memory, dict):
            continue
        system_memory = memory.get("system")
        if not isinstance(system_memory, dict):
            continue
        resident = system_memory.get("resident")
        try:
            total += int(resident)
        except (TypeError, ValueError):
            continue
        found_memory = True
    return total if found_memory else None


def _process_engine_usage(clients: Any) -> tuple[tuple[int, float], ...]:
    if not isinstance(clients, dict):
        return ()

    usage_by_pid: dict[int, float] = {}
    for client in clients.values():
        if not isinstance(client, dict):
            continue
        try:
            pid = int(client.get("pid"))
        except (TypeError, ValueError):
            continue
        if pid <= 0:
            continue

        engine_classes = client.get("engine-classes")
        if not isinstance(engine_classes, dict):
            continue
        busy_values = [
            busy
            for engine in engine_classes.values()
            if isinstance(engine, dict)
            if (busy := _number(engine.get("busy"))) is not None
            and math.isfinite(busy)
        ]
        if busy_values:
            usage_by_pid[pid] = max(
                usage_by_pid.get(pid, 0.0),
                max(busy_values),
            )

    return tuple(sorted(usage_by_pid.items()))


class IntelGpuTopMonitor(QObject):
    """Read Intel GPU telemetry asynchronously from intel_gpu_top JSON output."""

    sample_updated = Signal(object)
    status_changed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.model = get_intel_gpu_model()
        self._process: QProcess | None = None
        self._buffer = ""
        self._stopping = False

    def start(self) -> None:
        if self.model is None:
            self.status_changed.emit("No supported Intel GPU was detected")
            return

        executable = shutil.which("intel_gpu_top")
        if executable is None:
            self.status_changed.emit(
                "Install intel-gpu-tools for usage; this integrated GPU uses shared RAM"
            )
            return

        if self._process is not None:
            if self._process.state() != QProcess.ProcessState.NotRunning:
                return

        self._stopping = False
        self._buffer = ""
        self._process = QProcess(self)
        self._process.readyReadStandardOutput.connect(self._read_output)
        self._process.errorOccurred.connect(self._process_error)
        self._process.finished.connect(self._process_finished)
        self._process.start(executable, ["-J", "-s", "1000"])
        self.status_changed.emit("Starting Intel GPU telemetry")

    def stop(self) -> None:
        self._stopping = True
        if self._process is None:
            return
        if self._process.state() == QProcess.ProcessState.NotRunning:
            return

        self._process.terminate()
        if not self._process.waitForFinished(500):
            self._process.kill()
            self._process.waitForFinished(1000)

    def _read_output(self) -> None:
        if self._process is None:
            return
        self._buffer += bytes(self._process.readAllStandardOutput()).decode(
            "utf-8",
            errors="replace",
        )
        self._consume_samples()

    def _consume_samples(self) -> None:
        decoder = json.JSONDecoder()
        while self._buffer:
            self._buffer = self._buffer.lstrip()
            if not self._buffer:
                return
            if self._buffer[0] in "[,":
                self._buffer = self._buffer[1:]
                continue
            if self._buffer[0] == "]":
                self._buffer = self._buffer[1:]
                continue

            try:
                data, end = decoder.raw_decode(self._buffer)
            except json.JSONDecodeError:
                return

            self._buffer = self._buffer[end:]
            sample = parse_intel_gpu_sample(data)
            if sample is not None:
                self.sample_updated.emit(sample)
            elif isinstance(data, dict) and "engines" in data:
                self.status_changed.emit("Intel GPU engine counters are unavailable")

    def _process_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self.status_changed.emit("Unable to start intel_gpu_top")

    def _process_finished(
        self,
        exit_code: int,
        exit_status: QProcess.ExitStatus,
    ) -> None:
        if self._stopping:
            return
        if exit_code != 0 or exit_status == QProcess.ExitStatus.CrashExit:
            if self._process is None:
                return
            error = bytes(self._process.readAllStandardError()).decode(
                "utf-8",
                errors="replace",
            ).strip()
            self.status_changed.emit(
                error or f"intel_gpu_top stopped with exit code {exit_code}"
            )
