"""Tests for the desktop dashboard and live metric display."""

import csv
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import (
    QByteArray,
    QAbstractAnimation,
    QEvent,
    QPointF,
    QThread,
    QTimer,
    QSize,
    Qt,
)
from PySide6.QtGui import QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QLabel,
    QPushButton,
)

from src.ui.dashboard import Dashboard
from src.monitoring.gpu import GpuSample
from src.monitoring.network import NetworkRates
from src.monitoring.temperature import (
    TemperatureMonitoringUnavailable,
    TemperatureReading,
)
from src.monitoring.usage import ResourceUsage
from src.ui.theme import CUSTOM_THEME_COLOR_DEFAULTS


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_dashboard_has_application_title_and_content(self) -> None:
        dashboard = self._create_dashboard()

        self.assertEqual(dashboard.windowTitle(), "PulseMonitor")
        self.assertFalse(dashboard.windowIcon().isNull())
        self.assertIsNotNone(dashboard.centralWidget())
        self.assertIsNone(dashboard.findChild(QLabel, "previewBadge"))
        self.assertEqual(len(dashboard._navigation_buttons), 4)
        metric_grid = dashboard.findChild(
            QGridLayout,
            "overviewMetricGrid",
        )
        self.assertIsNotNone(metric_grid)
        self.assertEqual(
            [metric_grid.columnStretch(column) for column in range(3)],
            [1, 1, 1],
        )
        self.assertTrue(
            all(not button.icon().isNull() for button in dashboard._navigation_buttons)
        )
        self.assertTrue(
            all(not button.text() for button in dashboard._navigation_buttons)
        )

        self.assertTrue(dashboard._navigation_buttons[0].isChecked())
        self.assertTrue(
            all(button.width() == 44 for button in dashboard._navigation_buttons)
        )
        dashboard._navigation_buttons[3].click()
        self.assertTrue(dashboard._navigation_buttons[3].isChecked())
        self.assertEqual(dashboard._page_stack.currentIndex(), 3)
        self.assertEqual(
            dashboard._page_transition.state(),
            QAbstractAnimation.State.Running,
        )
        dashboard._page_transition.setCurrentTime(
            dashboard._page_transition.duration()
        )
        self.assertIsNone(dashboard._transition_widget)

        dashboard._menu_button.click()
        dashboard._sidebar_animation.setCurrentTime(
            dashboard._sidebar_animation.duration()
        )
        self.assertEqual(
            dashboard._sidebar.width(),
            Dashboard._EXPANDED_SIDEBAR_WIDTH,
        )
        self.assertEqual(
            [button.text() for button in dashboard._navigation_buttons],
            ["Usage", "Graphs", "Processes", "Temps"],
        )
        self.assertTrue(
            all(
                button.width() == Dashboard._EXPANDED_SIDEBAR_WIDTH - 16
                for button in dashboard._navigation_buttons
            )
        )
        self.assertEqual(
            dashboard._navigation_buttons[3].toolButtonStyle(),
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon,
        )
        dashboard._menu_button.click()
        dashboard._sidebar_animation.setCurrentTime(
            dashboard._sidebar_animation.duration()
        )
        self.assertEqual(
            dashboard._sidebar.width(),
            Dashboard._COLLAPSED_SIDEBAR_WIDTH,
        )
        self.assertTrue(
            all(not button.text() for button in dashboard._navigation_buttons)
        )
        self.assertTrue(
            all(button.width() == 44 for button in dashboard._navigation_buttons)
        )

    def test_custom_theme_selected_navigation_icon_has_contrast(self) -> None:
        custom_colors = {
            **CUSTOM_THEME_COLOR_DEFAULTS,
            "background": "#080808",
            "surface": "#161616",
            "text": "#FFFFFF",
            "accent": "#000000",
        }
        with (
            patch("src.ui.dashboard.SettingsService.theme", return_value="custom"),
            patch(
                "src.ui.dashboard.SettingsService.custom_theme_colors",
                return_value=custom_colors,
            ),
        ):
            dashboard = self._create_dashboard()

        selected_icon = dashboard._navigation_buttons[0].icon().pixmap(
            QSize(24, 24)
        ).toImage()
        visible_colors = {
            selected_icon.pixelColor(x, y).name()
            for x in range(selected_icon.width())
            for y in range(selected_icon.height())
            if selected_icon.pixelColor(x, y).alpha() > 0
        }
        self.assertIn("#f5f8ff", visible_colors)

        dashboard._navigation_buttons[1].click()
        deselected_icon = dashboard._navigation_buttons[0].icon().pixmap(
            QSize(24, 24)
        ).toImage()
        self.assertIn(
            "#000000",
            {
                deselected_icon.pixelColor(x, y).name()
                for x in range(deselected_icon.width())
                for y in range(deselected_icon.height())
                if deselected_icon.pixelColor(x, y).alpha() > 0
            },
        )

    def test_invalid_saved_geometry_is_replaced(self) -> None:
        with (
            patch(
                "src.ui.dashboard.SettingsService.window_geometry",
                return_value=QByteArray(b"invalid geometry"),
            ),
            patch(
                "src.ui.dashboard.SettingsService.set_window_geometry"
            ) as save_geometry,
            patch.object(Dashboard, "restoreGeometry", return_value=False),
        ):
            dashboard = self._create_dashboard()
            save_geometry.assert_called_once()
            self.assertTrue(save_geometry.call_args.args[0].isEmpty())
            dashboard._shutdown()

    def test_dashboard_displays_system_uptime(self) -> None:
        with patch(
            "src.ui.dashboard.get_system_uptime_seconds",
            return_value=90_061,
        ):
            dashboard = self._create_dashboard()
            self._wait_for_metrics_refresh(dashboard)

        self.assertEqual(dashboard._system_uptime_value.text(), "1d 1h 1m")

    def test_clicking_usage_metric_opens_and_restores_its_fullscreen_graph(self) -> None:
        dashboard = self._create_dashboard()
        dashboard.show()
        graph = dashboard._graphs["cpu"]

        QTest.mouseClick(
            dashboard._metric_values["cpu"],
            Qt.MouseButton.LeftButton,
        )

        page = dashboard._fullscreen_graph_page
        self.assertIsNotNone(page)
        self.assertIs(dashboard._root_stack.currentWidget(), page)
        self.assertFalse(dashboard.isFullScreen())
        self.assertIs(graph.parentWidget(), page)
        self.assertTrue(dashboard._graph_zoom_preview.isVisible())
        self.assertIsNotNone(dashboard._graph_zoom_animation)
        self.assertEqual(
            dashboard._graph_zoom_animation.state(),
            QAbstractAnimation.State.Running,
        )
        self.assertGreater(
            dashboard._graph_zoom_animation.endValue().width(),
            dashboard._graph_zoom_animation.startValue().width(),
        )
        self.assertGreater(
            dashboard._graph_zoom_animation.endValue().height(),
            dashboard._graph_zoom_animation.startValue().height(),
        )
        QTest.qWait(500)
        self.assertIsNone(dashboard._graph_zoom_animation)
        self.assertTrue(graph.isVisible())
        back_button = page.findChild(QPushButton, "fullscreenBackButton")
        self.assertIsNotNone(back_button)
        QTest.mouseClick(back_button, Qt.MouseButton.LeftButton)

        self.assertIsNone(dashboard._fullscreen_graph_page)
        self.assertIs(dashboard._root_stack.currentWidget(), dashboard._root_widget)
        self.assertIs(graph.parentWidget(), dashboard._graphs_layout.parentWidget())
        self.assertIs(
            dashboard._graphs_layout.itemAtPosition(*dashboard._graph_positions["cpu"]).widget(),
            graph,
        )
        self.assertIsNotNone(dashboard._graph_zoom_animation)
        self.assertTrue(dashboard._graph_zoom_preview.isVisible())
        self.assertGreater(
            dashboard._graph_zoom_animation.startValue().width(),
            dashboard._graph_zoom_animation.endValue().width(),
        )
        QTest.qWait(500)
        self.assertIsNone(dashboard._graph_zoom_animation)

    def test_usage_and_graph_cards_have_hover_highlights(self) -> None:
        dashboard = self._create_dashboard()
        dashboard.show()
        metric_card = dashboard._metric_cards["cpu"]
        graph_card = dashboard._graphs["cpu"]

        self.assertEqual(
            metric_card.cursor().shape(),
            Qt.CursorShape.PointingHandCursor,
        )
        self.assertEqual(
            graph_card.cursor().shape(),
            Qt.CursorShape.PointingHandCursor,
        )
        QApplication.sendEvent(
            metric_card,
            QEnterEvent(QPointF(1, 1), QPointF(1, 1), QPointF(1, 1)),
        )
        QTest.qWait(250)
        self.assertGreater(metric_card.graphicsEffect().blurRadius(), 0)

        QApplication.sendEvent(metric_card, QEvent(QEvent.Type.Leave))
        QTest.qWait(250)
        self.assertEqual(metric_card.graphicsEffect().blurRadius(), 0)

        dashboard._select_page(1)
        QApplication.sendEvent(
            graph_card,
            QEnterEvent(QPointF(1, 1), QPointF(1, 1), QPointF(1, 1)),
        )
        QTest.qWait(250)
        self.assertGreater(graph_card.graphicsEffect().blurRadius(), 0)

    def test_clicking_graph_canvas_opens_fullscreen_and_escape_closes_it(self) -> None:
        dashboard = self._create_dashboard()
        dashboard.show()
        dashboard._select_page(1)
        graph = dashboard._graphs["memory"]

        QTest.mouseClick(graph._canvas, Qt.MouseButton.LeftButton)

        page = dashboard._fullscreen_graph_page
        self.assertIsNotNone(page)
        self.assertIs(dashboard._root_stack.currentWidget(), page)
        self.assertIs(graph.parentWidget(), page)
        dashboard.activateWindow()
        QTest.qWait(20)
        QTest.keyClick(dashboard, Qt.Key.Key_Escape)

        self.assertIsNone(dashboard._fullscreen_graph_page)
        self.assertIs(dashboard._root_stack.currentWidget(), dashboard._root_widget)
        self.assertIs(graph.parentWidget(), dashboard._graphs_layout.parentWidget())
        self.assertIsNotNone(dashboard._graph_zoom_animation)
        self.assertGreater(
            dashboard._graph_zoom_animation.startValue().width(),
            dashboard._graph_zoom_animation.endValue().width(),
        )
        QTest.qWait(500)
        self.assertIsNone(dashboard._graph_zoom_animation)

    def test_temperature_card_reports_when_no_sensors_are_available(self) -> None:
        with patch("src.ui.dashboard.get_temperature_readings", return_value=()):
            dashboard = self._create_dashboard()
            self._wait_for_temperature_refresh(dashboard)

        self.assertEqual(dashboard._metric_values["temperature"].text(), "N/A")
        self.assertEqual(
            dashboard._metric_states["temperature"].text(),
            "No sensors detected",
        )
        self.assertEqual(dashboard._temperature_table.rowCount(), 0)

    def test_temperature_card_reports_unsupported_platform(self) -> None:
        with patch(
            "src.ui.dashboard.get_temperature_readings",
            side_effect=TemperatureMonitoringUnavailable(
                "Temperature monitoring is currently supported on Linux only"
            ),
        ):
            dashboard = self._create_dashboard()
            self._wait_for_temperature_refresh(dashboard)

        self.assertEqual(dashboard._metric_values["temperature"].text(), "N/A")
        self.assertEqual(
            dashboard._metric_states["temperature"].text(),
            "Unsupported",
        )

    @patch("src.ui.dashboard.get_storage_usage")
    @patch("src.ui.dashboard.get_memory_usage")
    @patch("src.ui.dashboard.get_cpu_usage")
    @patch("src.ui.dashboard.get_cpu_model")
    @patch("src.ui.dashboard.get_temperature_readings")
    def test_refresh_updates_live_metric_cards(
        self,
        temperature_readings: Mock,
        cpu_model: Mock,
        cpu_usage: Mock,
        memory_usage: Mock,
        storage_usage: Mock,
    ) -> None:
        cpu_model.return_value = "Test processor model"
        cpu_usage.return_value = 31.7
        memory_usage.return_value = ResourceUsage(62.1, 8 * 1024**3, 16 * 1024**3)
        storage_usage.return_value = ResourceUsage(48.5, 240 * 1024**3, 500 * 1024**3)
        temperature_readings.return_value = (
            TemperatureReading("CPU", "Package", 47.2),
            TemperatureReading("NVMe drive", "Composite", 35.8),
        )
        with patch(
            "src.ui.dashboard.NetworkRateMonitor.sample",
            return_value=NetworkRates(1024, 512),
        ):
            dashboard = self._create_dashboard()
            dashboard._refresh_metrics()
            self._wait_for_metrics_refresh(dashboard)
        self._wait_for_temperature_refresh(dashboard)

        self.assertEqual(dashboard._metric_values["cpu"].text(), "32%")
        self.assertEqual(
            dashboard._metric_states["cpu"].text(),
            "Test processor model",
        )
        self.assertEqual(dashboard._metric_values["memory"].text(), "62%")
        self.assertEqual(dashboard._metric_states["memory"].text(), "8.0 / 16.0 GiB")
        self.assertEqual(dashboard._metric_values["storage"].text(), "48%")
        self.assertEqual(dashboard._metric_values["network"].text(), "↓ 1.0 KiB/s")
        self.assertEqual(dashboard._metric_states["network"].text(), "↑ 512.0 B/s")
        self.assertEqual(dashboard._metric_values["temperature"].text(), "47.2°C")
        self.assertEqual(
            dashboard._metric_states["temperature"].text(),
            "Hottest of 2 sensors",
        )
        self.assertEqual(dashboard._temperature_table.rowCount(), 2)
        self.assertEqual(
            dashboard._temperature_table.item(0, 0).text(),
            "CPU",
        )
        self.assertEqual(
            list(dashboard._graphs["temperature"]._canvas._history[0])[-1],
            47.2,
        )
        self.assertEqual(
            len(dashboard._graphs["network"]._canvas._history[0]),
            1,
        )

    def test_process_refresh_timer_is_independent_of_metric_refresh(self) -> None:
        dashboard = self._create_dashboard()
        dashboard._process_page.refresh = Mock()

        self.assertEqual(dashboard._process_timer.interval(), 5000)
        dashboard._refresh_metrics()
        dashboard._process_page.refresh.assert_not_called()

        dashboard._process_timer.timeout.emit()

        dashboard._process_page.refresh.assert_called_once_with()

    def test_slow_storage_collection_does_not_block_the_gui_thread(self) -> None:
        collection_started = threading.Event()
        allow_collection_to_finish = threading.Event()
        gui_timer_fired = threading.Event()

        def slow_storage_sample() -> ResourceUsage:
            collection_started.set()
            allow_collection_to_finish.wait(timeout=2)
            return ResourceUsage(25.0, 100, 400)

        with patch(
            "src.ui.dashboard.get_storage_usage",
            side_effect=slow_storage_sample,
        ):
            dashboard = self._create_dashboard()
            self.assertTrue(collection_started.wait(timeout=2))
            QTimer.singleShot(0, gui_timer_fired.set)
            self.app.processEvents()
            self.assertTrue(gui_timer_fired.is_set())
            allow_collection_to_finish.set()
            self._wait_for_metrics_refresh(dashboard)

        self.assertEqual(dashboard._metric_values["storage"].text(), "25%")

    def test_tray_menu_pauses_and_resumes_monitoring(self) -> None:
        dashboard = self._create_dashboard()
        dashboard._gpu_monitor.stop = Mock()
        dashboard._gpu_monitor.start = Mock()
        dashboard._refresh_metrics = Mock()
        dashboard._refresh_processes = Mock()
        monitoring_action = dashboard._notification_service._monitoring_action

        monitoring_action.trigger()

        self.assertTrue(dashboard._monitoring_paused)
        self.assertFalse(dashboard._timer.isActive())
        self.assertFalse(dashboard._process_timer.isActive())
        self.assertEqual(monitoring_action.text(), "Resume monitoring")
        dashboard._gpu_monitor.stop.assert_called_once_with()

        monitoring_action.trigger()

        self.assertFalse(dashboard._monitoring_paused)
        self.assertTrue(dashboard._timer.isActive())
        self.assertTrue(dashboard._process_timer.isActive())
        self.assertEqual(monitoring_action.text(), "Pause monitoring")
        dashboard._refresh_metrics.assert_called_once_with()
        dashboard._refresh_processes.assert_called_once_with()
        dashboard._gpu_monitor.start.assert_called_once_with()

    def test_window_close_hides_to_tray_and_tray_quit_stops_monitoring(self) -> None:
        dashboard = self._create_dashboard()
        dashboard._notification_service._available = True
        dashboard._gpu_monitor.start = Mock()
        dashboard._gpu_monitor.stop = Mock()
        dashboard.show()
        QTest.qWait(10)

        dashboard.close()

        self.assertTrue(dashboard.isHidden())
        self.assertTrue(dashboard._timer.isActive())
        self.assertFalse(dashboard._shutdown_complete)

        dashboard._notification_service._quit_action.trigger()

        self.assertTrue(dashboard._shutdown_complete)
        self.assertFalse(dashboard._timer.isActive())
        dashboard._gpu_monitor.stop.assert_called_once_with()

    def test_gpu_samples_update_per_process_usage(self) -> None:
        dashboard = self._create_dashboard()
        dashboard._process_page.update_gpu_usage = Mock()

        dashboard._update_gpu_sample(
            GpuSample(47.0, 2048, ((1234, 25.0),))
        )

        dashboard._process_page.update_gpu_usage.assert_called_once_with(
            {1234: 25.0}
        )

    def test_export_button_saves_recent_graph_samples(self) -> None:
        dashboard = self._create_dashboard()
        export_button = dashboard.findChild(
            QPushButton,
            "exportStatisticsButton",
        )
        self.assertIsNotNone(export_button)
        dashboard._graphs["cpu"].add_sample(
            (42.5,),
            datetime(2026, 12, 2, 20, 0, tzinfo=timezone.utc),
        )

        with tempfile.TemporaryDirectory() as directory:
            file_path = Path(directory) / "statistics.csv"
            with (
                patch(
                    "src.ui.dashboard.QFileDialog.getSaveFileName",
                    return_value=(str(file_path), "CSV files (*.csv)"),
                ),
                patch("src.ui.dashboard.QMessageBox.information") as information,
            ):
                export_button.click()

            with file_path.open(newline="", encoding="utf-8") as exported_file:
                rows = list(csv.DictReader(exported_file))

        self.assertIn(
            {
                "timestamp": "2026-12-02T20:00:00.000+00:00",
                "metric": "CPU usage",
                "value": "42.5",
                "unit": "%",
            },
            rows,
        )
        information.assert_called_once()

    def test_temperature_notification_uses_configured_overheat_threshold(self) -> None:
        dashboard = self._create_dashboard()
        notify = Mock()
        dashboard._threshold_notifications._notify = notify
        dashboard._overheat_alert_threshold_c = 75

        dashboard._update_temperature_metric(
            (TemperatureReading("CPU", "Package", 80.0),)
        )

        notify.assert_called_once_with(
            "High temperature",
            "CPU is 80.0°C (75°C threshold).",
        )

    def test_temperature_unit_switch_updates_display_graph_and_export(self) -> None:
        dashboard = self._create_dashboard()
        dashboard._update_temperature_metric(
            (TemperatureReading("CPU", "Package", 47.2),)
        )
        samples_before_switch = len(
            dashboard._graphs["temperature"]._canvas._history[0]
        )

        dashboard._set_temperature_unit("fahrenheit")

        self.assertEqual(dashboard._metric_values["temperature"].text(), "117.0°F")
        self.assertEqual(dashboard._temperature_table.item(0, 2).text(), "117.0°F")
        self.assertEqual(
            len(dashboard._graphs["temperature"]._canvas._history[0]),
            samples_before_switch,
        )
        self.assertAlmostEqual(
            dashboard._graphs["temperature"]._canvas._history[0][-1],
            47.2 * 9 / 5 + 32,
        )
        exported_sample = dashboard._graphs["temperature"].export_samples()[-1]
        self.assertAlmostEqual(exported_sample[2], 47.2 * 9 / 5 + 32)
        self.assertEqual(exported_sample[3], "°F")

        dashboard._set_temperature_unit("celsius")

        self.assertEqual(dashboard._metric_values["temperature"].text(), "47.2°C")
        self.assertEqual(
            len(dashboard._graphs["temperature"]._canvas._history[0]),
            samples_before_switch,
        )
        self.assertAlmostEqual(
            dashboard._graphs["temperature"]._canvas._history[0][-1],
            47.2,
        )
        self.assertEqual(
            dashboard._graphs["temperature"].export_samples()[-1][3],
            "°C",
        )

    def test_fahrenheit_temperature_notification_uses_display_units(self) -> None:
        dashboard = self._create_dashboard()
        notify = Mock()
        dashboard._threshold_notifications._notify = notify
        dashboard._overheat_alert_threshold_c = 75
        dashboard._set_temperature_unit("fahrenheit")

        dashboard._update_temperature_metric(
            (TemperatureReading("CPU", "Package", 80.0),)
        )

        notify.assert_called_once_with(
            "High temperature",
            "CPU is 176.0°F (167°F threshold).",
        )

    def test_temperature_sensor_reads_run_off_the_gui_thread(self) -> None:
        sample_threads: list[QThread] = []

        def sample() -> tuple[TemperatureReading, ...]:
            sample_threads.append(QThread.currentThread())
            return ()

        with patch(
            "src.ui.dashboard.get_temperature_readings",
            side_effect=sample,
        ):
            dashboard = self._create_dashboard()
            self._wait_for_temperature_refresh(dashboard)

        self.assertEqual(len(sample_threads), 1)
        self.assertNotEqual(sample_threads[0], QThread.currentThread())

    def _create_dashboard(self) -> Dashboard:
        dashboard = Dashboard()

        def cleanup() -> None:
            dashboard._quit_from_tray()
            if dashboard._temperature_thread.isRunning():
                dashboard._temperature_thread.quit()
                dashboard._temperature_thread.wait()
            dashboard._process_page.shutdown()

        self.addCleanup(cleanup)
        return dashboard

    def _wait_for_temperature_refresh(self, dashboard: Dashboard) -> None:
        deadline = time.monotonic() + 3
        while dashboard._temperature_loading and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertFalse(dashboard._temperature_loading)

    def _wait_for_metrics_refresh(self, dashboard: Dashboard) -> None:
        deadline = time.monotonic() + 3
        while dashboard._metrics_loading and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertFalse(dashboard._metrics_loading)

if __name__ == "__main__":
    unittest.main()
