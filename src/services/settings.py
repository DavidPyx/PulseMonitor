"""Persistent, user-local application preferences."""

import re
from collections.abc import Mapping
from typing import Literal

from PySide6.QtCore import QByteArray, QSettings

from src.core.temperature_units import TemperatureUnit

ThemeName = Literal[
    "dark",
    "light",
    "ocean",
    "forest",
    "sunset",
    "midnight",
    "aurora",
    "rose",
    "sand",
    "liquid_glass",
    "custom",
]

CUSTOM_THEME_COLOR_DEFAULTS: dict[str, str] = {
    "background": "#0b1020",
    "surface": "#111a2b",
    "text": "#f4f6ff",
    "accent": "#9bc5ff",
    "graph_cpu": "#8d9cff",
    "graph_memory": "#20a39e",
    "graph_storage": "#d18b27",
    "graph_download": "#20a36a",
    "graph_upload": "#d65b7b",
    "graph_gpu": "#e36a4e",
    "graph_temperature": "#d18b27",
}


class SettingsService:
    """Read and write PulseMonitor preferences using the platform settings store."""

    SUPPORTED_THEMES: tuple[ThemeName, ...] = (
        "dark",
        "light",
        "ocean",
        "forest",
        "sunset",
        "midnight",
        "aurora",
        "rose",
        "sand",
        "liquid_glass",
        "custom",
    )
    REFRESH_INTERVALS_MS = (1000, 2000, 5000)
    DEFAULT_REFRESH_INTERVAL_MS = 1000
    PROCESS_REFRESH_INTERVALS_MS = (1000, 2000, 5000)
    DEFAULT_PROCESS_REFRESH_INTERVAL_MS = 5000
    PROCESS_CPU_ALERT_THRESHOLD_RANGE = (1, 1000)
    DEFAULT_PROCESS_CPU_ALERT_THRESHOLD_PERCENT = 90
    PROCESS_MEMORY_ALERT_THRESHOLD_RANGE = (1, 100)
    DEFAULT_PROCESS_MEMORY_ALERT_THRESHOLD_PERCENT = 10
    OVERHEAT_ALERT_THRESHOLD_RANGE_C = (50, 120)
    OVERHEAT_ALERT_THRESHOLD_RANGE_F = (122, 248)
    DEFAULT_OVERHEAT_ALERT_THRESHOLD_C = 85
    DEFAULT_TEMPERATURE_UNIT: TemperatureUnit = "celsius"
    DEFAULT_THEME: ThemeName = "dark"

    def __init__(self, settings: QSettings | None = None) -> None:
        self._settings = (
            settings
            if settings is not None
            else QSettings("PulseMonitor", "PulseMonitor")
        )

    def refresh_interval_ms(self) -> int:
        interval = self._settings.value(
            "monitoring/refresh_interval_ms",
            self.DEFAULT_REFRESH_INTERVAL_MS,
            type=int,
        )
        if interval not in self.REFRESH_INTERVALS_MS:
            raise ValueError(f"Unsupported refresh interval stored: {interval}")
        return interval

    def set_refresh_interval_ms(self, interval: int) -> None:
        if interval not in self.REFRESH_INTERVALS_MS:
            raise ValueError(f"Unsupported refresh interval: {interval}")
        self._settings.setValue("monitoring/refresh_interval_ms", interval)
        self._sync()

    def process_refresh_interval_ms(self) -> int:
        interval = self._settings.value(
            "monitoring/process_refresh_interval_ms",
            self.DEFAULT_PROCESS_REFRESH_INTERVAL_MS,
            type=int,
        )
        if interval not in self.PROCESS_REFRESH_INTERVALS_MS:
            raise ValueError(
                f"Unsupported process refresh interval stored: {interval}"
            )
        return interval

    def set_process_refresh_interval_ms(self, interval: int) -> None:
        if interval not in self.PROCESS_REFRESH_INTERVALS_MS:
            raise ValueError(f"Unsupported process refresh interval: {interval}")
        self._settings.setValue("monitoring/process_refresh_interval_ms", interval)
        self._sync()

    def process_cpu_alert_threshold_percent(self) -> int:
        return self._read_threshold(
            "notifications/process_cpu_threshold_percent",
            self.DEFAULT_PROCESS_CPU_ALERT_THRESHOLD_PERCENT,
            self.PROCESS_CPU_ALERT_THRESHOLD_RANGE,
            "process CPU threshold",
        )

    def process_memory_alert_threshold_percent(self) -> int:
        return self._read_threshold(
            "notifications/process_memory_threshold_percent",
            self.DEFAULT_PROCESS_MEMORY_ALERT_THRESHOLD_PERCENT,
            self.PROCESS_MEMORY_ALERT_THRESHOLD_RANGE,
            "process memory threshold",
        )

    def temperature_unit(self) -> TemperatureUnit:
        unit = self._settings.value(
            "monitoring/temperature_unit",
            self.DEFAULT_TEMPERATURE_UNIT,
            type=str,
        )
        if unit in ("celsius", "fahrenheit"):
            return unit
        raise ValueError(f"Unsupported temperature unit stored: {unit}")

    def overheating_alert_threshold_celsius(self) -> float:
        return self._read_threshold(
            "notifications/overheat_threshold_celsius",
            self.DEFAULT_OVERHEAT_ALERT_THRESHOLD_C,
            self.OVERHEAT_ALERT_THRESHOLD_RANGE_C,
            "overheating threshold",
        )

    def theme(self) -> ThemeName:
        theme = self._settings.value(
            "appearance/theme",
            self.DEFAULT_THEME,
            type=str,
        )
        if theme in self.SUPPORTED_THEMES:
            return theme
        raise ValueError(f"Unsupported theme stored: {theme}")

    def set_theme(self, theme: ThemeName) -> None:
        if theme not in self.SUPPORTED_THEMES:
            raise ValueError(f"Unsupported theme: {theme}")
        self._settings.setValue("appearance/theme", theme)
        self._sync()

    def start_minimized(self) -> bool:
        return self._settings.value("startup/start_minimized", False, type=bool)

    def custom_theme_colors(self) -> dict[str, str]:
        colors: dict[str, str] = {}
        for key, default in CUSTOM_THEME_COLOR_DEFAULTS.items():
            value = self._settings.value(
                f"appearance/custom_colors/{key}",
                default,
                type=str,
            )
            self.validate_custom_theme_color(value, key, stored=True)
            colors[key] = value
        return colors

    def set_preferences(
        self,
        interval: int,
        theme: ThemeName,
        process_interval: int,
        process_cpu_threshold: int,
        process_memory_threshold: int,
        overheating_threshold: float,
        temperature_unit: TemperatureUnit = DEFAULT_TEMPERATURE_UNIT,
        custom_theme_colors: Mapping[str, str] | None = None,
        start_minimized: bool | None = None,
    ) -> None:
        if interval not in self.REFRESH_INTERVALS_MS:
            raise ValueError(f"Unsupported refresh interval: {interval}")
        if process_interval not in self.PROCESS_REFRESH_INTERVALS_MS:
            raise ValueError(f"Unsupported process refresh interval: {process_interval}")
        self._validate_threshold(
            process_cpu_threshold,
            self.PROCESS_CPU_ALERT_THRESHOLD_RANGE,
            "process CPU threshold",
        )
        self._validate_threshold(
            process_memory_threshold,
            self.PROCESS_MEMORY_ALERT_THRESHOLD_RANGE,
            "process memory threshold",
        )
        self._validate_threshold(
            overheating_threshold,
            self.OVERHEAT_ALERT_THRESHOLD_RANGE_C,
            "overheating threshold",
        )
        if temperature_unit not in ("celsius", "fahrenheit"):
            raise ValueError(f"Unsupported temperature unit: {temperature_unit}")
        if start_minimized is not None and not isinstance(start_minimized, bool):
            raise ValueError("Start minimized must be a boolean")
        if theme not in self.SUPPORTED_THEMES:
            raise ValueError(f"Unsupported theme: {theme}")
        validated_colors: dict[str, str] = {}
        if custom_theme_colors is not None:
            for key, value in custom_theme_colors.items():
                if key not in CUSTOM_THEME_COLOR_DEFAULTS:
                    raise ValueError(f"Unsupported custom theme color: {key}")
                self.validate_custom_theme_color(value, key)
                validated_colors[key] = value
        self._settings.setValue("monitoring/refresh_interval_ms", interval)
        self._settings.setValue("monitoring/process_refresh_interval_ms", process_interval)
        self._settings.setValue(
            "notifications/process_cpu_threshold_percent",
            process_cpu_threshold,
        )
        self._settings.setValue(
            "notifications/process_memory_threshold_percent",
            process_memory_threshold,
        )
        self._settings.setValue(
            "notifications/overheat_threshold_celsius",
            overheating_threshold,
        )
        self._settings.setValue("monitoring/temperature_unit", temperature_unit)
        self._settings.setValue("appearance/theme", theme)
        if start_minimized is not None:
            self._settings.setValue("startup/start_minimized", start_minimized)
        for key, value in validated_colors.items():
            self._settings.setValue(f"appearance/custom_colors/{key}", value)
        self._sync()

    def window_geometry(self) -> QByteArray | None:
        geometry = self._settings.value("window/geometry")
        if isinstance(geometry, QByteArray) and not geometry.isEmpty():
            return geometry
        return None

    def set_window_geometry(self, geometry: QByteArray) -> None:
        self._settings.setValue("window/geometry", geometry)
        self._sync()

    def _read_threshold(
        self,
        key: str,
        default: int,
        allowed_range: tuple[int, int],
        label: str,
    ) -> float:
        threshold = self._settings.value(key, float(default), type=float)
        self._validate_threshold(threshold, allowed_range, label, stored=True)
        return threshold

    @staticmethod
    def _validate_threshold(
        threshold: int | float,
        allowed_range: tuple[int, int],
        label: str,
        *,
        stored: bool = False,
    ) -> None:
        if not allowed_range[0] <= threshold <= allowed_range[1]:
            prefix = "Unsupported stored" if stored else "Unsupported"
            raise ValueError(f"{prefix} {label}: {threshold}")

    @staticmethod
    def validate_custom_theme_color(
        value: str,
        name: str,
        *,
        stored: bool = False,
    ) -> None:
        if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
            prefix = "Invalid stored" if stored else "Invalid"
            raise ValueError(f"{prefix} custom theme color {name}: {value}")

    def _sync(self) -> None:
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            raise OSError("Unable to write PulseMonitor settings")
