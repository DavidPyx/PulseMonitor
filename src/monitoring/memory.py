"""Memory usage collection."""

import psutil

from src.monitoring.usage import ResourceUsage


def get_memory_usage() -> ResourceUsage:
    """Return current virtual memory usage."""
    memory = psutil.virtual_memory()
    return ResourceUsage(
        percent=memory.percent,
        used_bytes=memory.used,
        total_bytes=memory.total,
    )
