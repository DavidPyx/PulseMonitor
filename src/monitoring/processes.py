"""Local process enumeration and graceful stop requests."""

import os
import platform
from dataclasses import dataclass

import psutil

from src.monitoring.platforms.windows_process import (
    WindowsProcessStopError,
    request_windows_graceful_stop,
)


class ProcessMonitoringError(RuntimeError):
    """Raised when the process list cannot be collected."""


class ProcessActionError(RuntimeError):
    """Raised when a process cannot be safely stopped."""


@dataclass(frozen=True)
class ProcessSnapshot:
    pid: int
    name: str
    cpu_percent: float | None
    memory_bytes: int | None
    create_time: float | None
    memory_percent: float | None = None


class ProcessMonitor:
    """Read process resource usage and request graceful termination."""

    def sample(self) -> tuple[ProcessSnapshot, ...]:
        snapshots: list[ProcessSnapshot] = []
        try:
            total_memory_bytes = psutil.virtual_memory().total
            processes = psutil.process_iter(
                attrs=("pid", "name", "cpu_percent", "memory_info", "create_time"),
                ad_value=None,
            )
            for process in processes:
                info = process.info
                pid = info["pid"]
                if pid is None:
                    continue
                memory_info = info["memory_info"]
                snapshots.append(
                    ProcessSnapshot(
                        pid=pid,
                        name=info["name"] or f"PID {pid}",
                        cpu_percent=info["cpu_percent"],
                        memory_bytes=(
                            memory_info.rss if memory_info is not None else None
                        ),
                        create_time=info["create_time"],
                        memory_percent=(
                            memory_info.rss / total_memory_bytes * 100
                            if memory_info is not None and total_memory_bytes > 0
                            else None
                        ),
                    )
                )
        except psutil.Error as error:
            raise ProcessMonitoringError(
                "Unable to collect the process list"
            ) from error

        snapshots.sort(
            key=lambda snapshot: (
                snapshot.cpu_percent is None,
                -(snapshot.cpu_percent or 0.0),
            )
        )
        return tuple(snapshots)

    def terminate(self, snapshot: ProcessSnapshot) -> None:
        if snapshot.pid in (1, os.getpid()):
            raise ProcessActionError("PulseMonitor and the system process are protected")
        if snapshot.create_time is None:
            raise ProcessActionError(
                "This process cannot be safely identified. Refresh the list and try again."
            )

        try:
            process = psutil.Process(snapshot.pid)
            if process.create_time() != snapshot.create_time:
                raise ProcessActionError(
                    "The process changed since it was listed. Refresh the list and try again."
                )
            if platform.system() == "Windows":
                request_windows_graceful_stop(snapshot.pid)
            else:
                process.terminate()
        except psutil.NoSuchProcess as error:
            raise ProcessActionError("The process is no longer running") from error
        except psutil.AccessDenied as error:
            raise ProcessActionError(
                "Permission was denied while requesting the process stop"
            ) from error
        except WindowsProcessStopError as error:
            raise ProcessActionError(str(error)) from error
