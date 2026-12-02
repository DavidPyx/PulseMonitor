"""CPU utilization collection."""

import platform
import sys

import psutil


def get_cpu_usage() -> float:
    """Return the system-wide CPU utilization percentage."""
    return psutil.cpu_percent(interval=None)


def get_cpu_model() -> str | None:
    """Return the processor model using the current platform's system interface."""
    if sys.platform.startswith("linux"):
        from src.monitoring.platforms.linux import get_cpu_model as get_linux_cpu_model

        return get_linux_cpu_model()
    if sys.platform == "win32":
        from src.monitoring.platforms.windows import (
            get_cpu_model as get_windows_cpu_model,
        )

        return get_windows_cpu_model()

    processor = platform.processor().strip()
    return processor or None
