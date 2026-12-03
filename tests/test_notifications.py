"""Tests for desktop notification threshold transitions."""

import os
import unittest
from unittest.mock import Mock
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from src.services.notifications import (
    DesktopNotificationService,
    ThresholdNotificationMonitor,
)


class ThresholdNotificationMonitorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_notifies_once_per_threshold_crossing(self) -> None:
        notify = Mock()
        monitor = ThresholdNotificationMonitor(notify)

        monitor.observe("cpu", 91.0, 90.0, "High CPU", "CPU is high")
        monitor.observe("cpu", 96.0, 90.0, "High CPU", "CPU is high")

        notify.assert_called_once_with("High CPU", "CPU is high")

        monitor.observe("cpu", 85.0, 90.0, "High CPU", "CPU is high")
        monitor.observe("cpu", 92.0, 90.0, "High CPU", "CPU is high")

        self.assertEqual(notify.call_count, 2)

    def test_missing_value_does_not_reset_an_active_alert(self) -> None:
        notify = Mock()
        monitor = ThresholdNotificationMonitor(notify)

        monitor.observe("temperature", 90.0, 85.0, "Hot", "Temperature is high")
        monitor.observe("temperature", None, 85.0, "Hot", "Temperature is high")
        monitor.observe("temperature", 88.0, 85.0, "Hot", "Temperature is high")

        notify.assert_called_once()

    def test_tray_menu_actions_and_activation(self) -> None:
        show_window = Mock()
        toggle_monitoring = Mock()
        quit_application = Mock()
        parent = QWidget()
        with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=False):
            service = DesktopNotificationService(
                parent,
                QIcon(),
                show_window,
                toggle_monitoring,
                quit_application,
            )

        self.assertFalse(service.tray_available)
        service._open_action.trigger()
        service._monitoring_action.trigger()
        self.assertEqual(service._monitoring_action.text(), "Pause monitoring")
        service.set_monitoring_paused(True)
        self.assertEqual(service._monitoring_action.text(), "Resume monitoring")
        service._quit_action.trigger()
        service._on_activated(QSystemTrayIcon.ActivationReason.DoubleClick)

        self.assertEqual(show_window.call_count, 2)
        toggle_monitoring.assert_called_once()
        quit_application.assert_called_once()
        parent.close()


if __name__ == "__main__":
    unittest.main()
