"""Persistent, user-local application preferences."""

from typing import Literal

from PySide6.QtCore import QByteArray, QSettings

ThemeName = Literal["dark", "light"]


class SettingsService:
    """Read and write PulseMonitor preferences using the platform settings store."""

    REFRESH_INTERVALS_MS = (1000, 2000, 5000)
    DEFAULT_REFRESH_INTERVAL_MS = 1000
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

    def theme(self) -> ThemeName:
        theme = self._settings.value(
            "appearance/theme",
            self.DEFAULT_THEME,
            type=str,
        )
        if theme in ("dark", "light"):
            return theme
        raise ValueError(f"Unsupported theme stored: {theme}")

    def set_theme(self, theme: ThemeName) -> None:
        if theme not in ("dark", "light"):
            raise ValueError(f"Unsupported theme: {theme}")
        self._settings.setValue("appearance/theme", theme)
        self._sync()

    def set_preferences(self, interval: int, theme: ThemeName) -> None:
        if interval not in self.REFRESH_INTERVALS_MS:
            raise ValueError(f"Unsupported refresh interval: {interval}")
        if theme not in ("dark", "light"):
            raise ValueError(f"Unsupported theme: {theme}")
        self._settings.setValue("monitoring/refresh_interval_ms", interval)
        self._settings.setValue("appearance/theme", theme)
        self._sync()

    def window_geometry(self) -> QByteArray | None:
        geometry = self._settings.value("window/geometry")
        if isinstance(geometry, QByteArray) and not geometry.isEmpty():
            return geometry
        return None

    def set_window_geometry(self, geometry: QByteArray) -> None:
        self._settings.setValue("window/geometry", geometry)
        self._sync()

    def _sync(self) -> None:
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            raise OSError("Unable to write PulseMonitor settings")
