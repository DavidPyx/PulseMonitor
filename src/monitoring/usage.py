"""Shared data types for system resource measurements."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ResourceUsage:
    """Current usage and capacity for a system resource."""

    percent: float
    used_bytes: int
    total_bytes: int
