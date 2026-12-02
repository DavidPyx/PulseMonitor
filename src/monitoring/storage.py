"""Storage usage collection."""

from pathlib import Path

import psutil

from src.monitoring.usage import ResourceUsage


def get_storage_usage(path: str | Path | None = None) -> ResourceUsage:
    """Return usage for the filesystem containing the given path or home directory."""
    target = Path.home() if path is None else Path(path)
    storage = psutil.disk_usage(str(target))
    return ResourceUsage(
        percent=storage.percent,
        used_bytes=storage.used,
        total_bytes=storage.total,
    )
