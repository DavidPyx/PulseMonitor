"""Linux temperature collection through psutil sensor interfaces."""

import math

import psutil

from src.monitoring.temperature import (
    TemperatureMonitoringUnavailable,
    TemperatureReading,
)

_SENSOR_NAMES = {
    "acpitz": "System",
    "coretemp": "CPU",
    "nvme": "NVMe drive",
    "pch_cannonlake": "Chipset",
    "iwlwifi_1": "Wi-Fi",
}


def get_temperature_readings() -> tuple[TemperatureReading, ...]:
    """Return all finite temperature readings exposed by Linux sensors."""
    try:
        sensor_groups = psutil.sensors_temperatures(fahrenheit=False)
    except NotImplementedError as exc:
        raise TemperatureMonitoringUnavailable(
            "This Linux system does not expose temperature sensors"
        ) from exc

    readings: list[TemperatureReading] = []
    for sensor_name, sensors in sensor_groups.items():
        for index, sensor in enumerate(sensors, start=1):
            try:
                temperature_celsius = float(sensor.current)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(temperature_celsius) or temperature_celsius == 0.0:
                continue

            label = _display_reading_label(
                sensor_name,
                sensor.label.strip(),
                index,
            )
            readings.append(
                TemperatureReading(
                    sensor_name=_SENSOR_NAMES.get(
                        sensor_name,
                        sensor_name.replace("_", " ").title(),
                    ),
                    label=label,
                    temperature_celsius=temperature_celsius,
                )
            )

    return tuple(
        sorted(
            readings,
            key=lambda reading: (
                reading.sensor_name.casefold(),
                reading.label.casefold(),
            ),
        )
    )


def _display_reading_label(sensor_name: str, label: str, index: int) -> str:
    if sensor_name == "coretemp":
        if label.casefold().startswith("package id"):
            return "Package"
        if label.casefold().startswith("core "):
            return label.title()
    elif sensor_name == "acpitz":
        return f"Thermal zone {index}"
    elif sensor_name in ("pch_cannonlake", "iwlwifi_1"):
        return "Temperature"

    return label or f"Sensor {index}"
