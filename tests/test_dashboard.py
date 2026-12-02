"""Tests for the desktop dashboard and live metric display."""

import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.ui.dashboard import Dashboard
from src.monitoring.network import NetworkRates
from src.monitoring.usage import ResourceUsage


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_dashboard_has_application_title_and_content(self) -> None:
        dashboard = Dashboard()

        self.assertEqual(dashboard.windowTitle(), "PulseMonitor")
        self.assertIsNotNone(dashboard.centralWidget())

    @patch("src.ui.dashboard.get_storage_usage")
    @patch("src.ui.dashboard.get_memory_usage")
    @patch("src.ui.dashboard.get_cpu_usage")
    @patch("src.ui.dashboard.get_cpu_model")
    def test_refresh_updates_live_metric_cards(
        self,
        cpu_model: Mock,
        cpu_usage: Mock,
        memory_usage: Mock,
        storage_usage: Mock,
    ) -> None:
        cpu_model.return_value = "Test processor model"
        cpu_usage.return_value = 31.7
        memory_usage.return_value = ResourceUsage(62.1, 8 * 1024**3, 16 * 1024**3)
        storage_usage.return_value = ResourceUsage(48.5, 240 * 1024**3, 500 * 1024**3)
        dashboard = Dashboard()
        dashboard._network_monitor.sample = Mock(
            return_value=NetworkRates(1024, 512)
        )

        dashboard._refresh_metrics()

        self.assertEqual(dashboard._metric_values["cpu"].text(), "32%")
        self.assertEqual(
            dashboard._metric_states["cpu"].text(),
            "Test processor model",
        )
        self.assertEqual(dashboard._metric_values["memory"].text(), "62%")
        self.assertEqual(dashboard._metric_states["memory"].text(), "8.0 / 16.0 GiB")
        self.assertEqual(dashboard._metric_values["storage"].text(), "48%")
        self.assertEqual(dashboard._metric_values["network"].text(), "Download: 1.0 KiB/s")
        self.assertEqual(dashboard._metric_states["network"].text(), "Upload: 512.0 B/s")
        self.assertEqual(
            len(dashboard._graphs["network"]._canvas._history[0]),
            1,
        )


if __name__ == "__main__":
    unittest.main()
