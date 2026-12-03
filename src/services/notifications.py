"""Desktop notifications and threshold-crossing alert tracking."""

import logging
from collections.abc import Callable

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

logger = logging.getLogger(__name__)


class DesktopNotificationService:
    """Provide system-tray controls and deliver desktop notifications."""

    def __init__(
        self,
        parent: QWidget,
        icon: QIcon,
        show_window: Callable[[], None],
        toggle_monitoring: Callable[[], None],
        quit_application: Callable[[], None],
    ) -> None:
        self._tray_icon = QSystemTrayIcon(icon, parent)
        self._available = QSystemTrayIcon.isSystemTrayAvailable()
        self._menu = QMenu(parent)
        self._open_action = QAction("Open PulseMonitor", self._menu)
        self._open_action.triggered.connect(show_window)
        self._monitoring_action = QAction("Pause monitoring", self._menu)
        self._monitoring_action.triggered.connect(toggle_monitoring)
        self._quit_action = QAction("Quit PulseMonitor", self._menu)
        self._quit_action.triggered.connect(quit_application)
        self._menu.addAction(self._open_action)
        self._menu.addSeparator()
        self._menu.addAction(self._monitoring_action)
        self._menu.addSeparator()
        self._menu.addAction(self._quit_action)
        self._tray_icon.setContextMenu(self._menu)
        self._tray_icon.activated.connect(self._on_activated)
        if self._available:
            self._tray_icon.setToolTip("PulseMonitor")
            self._tray_icon.show()
        else:
            logger.warning(
                "System notifications are unavailable because no system tray was detected"
            )

    @property
    def tray_available(self) -> bool:
        return self._available

    def set_monitoring_paused(self, paused: bool) -> None:
        self._monitoring_action.setText(
            "Resume monitoring" if paused else "Pause monitoring"
        )

    def hide(self) -> None:
        self._tray_icon.hide()

    def notify(self, title: str, message: str) -> None:
        if not self._available:
            logger.warning("Notification not displayed: %s — %s", title, message)
            return
        self._tray_icon.showMessage(
            title,
            message,
            QSystemTrayIcon.MessageIcon.Information,
            5000,
        )

    def _on_activated(
        self,
        reason: QSystemTrayIcon.ActivationReason,
    ) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._open_action.trigger()


class ThresholdNotificationMonitor:
    """Send one notification when a metric enters its alert range."""

    def __init__(self, notify: Callable[[str, str], None]) -> None:
        self._notify = notify
        self._active_alerts: set[str] = set()

    def observe(
        self,
        key: str,
        value: float | None,
        threshold: float,
        title: str,
        message: str,
    ) -> None:
        if value is None:
            return
        if value < threshold:
            self._active_alerts.discard(key)
            return
        if key in self._active_alerts:
            return
        self._active_alerts.add(key)
        self._notify(title, message)

    def retain(self, active_keys: set[str]) -> None:
        """Forget alert state for monitored items that are no longer active."""
        self._active_alerts.intersection_update(active_keys)
