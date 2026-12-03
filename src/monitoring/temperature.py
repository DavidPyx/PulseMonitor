"""Temperature monitoring interface."""

import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class TemperatureReading:
    """A temperature reported by one hardware sensor."""

    sensor_name: str
    label: str
    temperature_celsius: float


class TemperatureMonitoringUnavailable(RuntimeError):
    """Raised when this platform cannot provide temperature readings."""


def get_temperature_readings() -> tuple[TemperatureReading, ...]:
    """Return all readable temperature sensors on the current platform."""
    if sys.platform.startswith("linux"):
        from src.monitoring.platforms.linux_temperature import (
            get_temperature_readings as get_linux_temperature_readings,
        )

        return get_linux_temperature_readings()

    raise TemperatureMonitoringUnavailable(
        "Temperature monitoring is currently supported on Linux only"
    )
