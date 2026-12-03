"""System uptime collection and display formatting."""

import math
import time

import psutil


def get_system_uptime_seconds() -> float:
    uptime = time.time() - psutil.boot_time()
    if not math.isfinite(uptime) or uptime < 0:
        raise ValueError(f"Invalid system uptime: {uptime}")
    return uptime


def format_system_uptime(seconds: float) -> str:
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"Invalid system uptime: {seconds}")

    total_minutes = int(seconds // 60)
    days, minutes_after_days = divmod(total_minutes, 24 * 60)
    hours, minutes = divmod(minutes_after_days, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"
