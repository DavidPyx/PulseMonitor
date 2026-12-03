"""Tests for persisted local preferences."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QByteArray, QSettings
from PySide6.QtWidgets import QApplication, QComboBox, QSpinBox

from src.core.temperature_units import fahrenheit_to_celsius
from src.services.settings import SettingsService
from src.ui.settings import SettingsDialog
from src.ui.theme import stylesheet_for, theme_colors


class SettingsServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_refresh_interval_persists_between_service_instances(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "settings.ini")
            service = SettingsService(QSettings(path, QSettings.Format.IniFormat))

            service.set_preferences(
                2000,
                "light",
                2000,
                80,
                12,
                fahrenheit_to_celsius(203),
                "fahrenheit",
            )
            geometry = QByteArray(b"saved-window-geometry")
            service.set_window_geometry(geometry)

            reloaded = SettingsService(
                QSettings(path, QSettings.Format.IniFormat)
            )
            self.assertEqual(reloaded.refresh_interval_ms(), 2000)
            self.assertEqual(reloaded.process_refresh_interval_ms(), 2000)
            self.assertEqual(reloaded.process_cpu_alert_threshold_percent(), 80)
            self.assertEqual(reloaded.process_memory_alert_threshold_percent(), 12)
            self.assertAlmostEqual(
                reloaded.overheating_alert_threshold_celsius(),
                fahrenheit_to_celsius(203),
            )
            self.assertEqual(reloaded.temperature_unit(), "fahrenheit")
            self.assertEqual(reloaded.theme(), "light")
            self.assertEqual(reloaded.window_geometry(), geometry)

    def test_monitoring_and_alert_threshold_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )

            self.assertEqual(settings.refresh_interval_ms(), 1000)
            self.assertEqual(settings.process_refresh_interval_ms(), 5000)
            self.assertEqual(settings.process_cpu_alert_threshold_percent(), 90)
            self.assertEqual(settings.process_memory_alert_threshold_percent(), 10)
            self.assertEqual(settings.overheating_alert_threshold_celsius(), 85)
            self.assertEqual(settings.temperature_unit(), "celsius")

    def test_rejects_unsupported_refresh_interval(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )

            with self.assertRaises(ValueError):
                settings.set_refresh_interval_ms(3000)

    def test_rejects_unsupported_process_refresh_interval(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )

            with self.assertRaises(ValueError):
                settings.set_process_refresh_interval_ms(3000)

    def test_rejects_unsupported_theme(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )

            with self.assertRaises(ValueError):
                settings.set_theme("blue")

    def test_rejects_out_of_range_notification_thresholds(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )

            with self.assertRaises(ValueError):
                settings.set_preferences(1000, "dark", 5000, 1001, 10, 85)

    def test_preferences_dialog_saves_refresh_rates_and_theme(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )
            dialog = SettingsDialog(settings)
            refresh_interval = dialog.findChild(QComboBox, "refreshInterval")
            process_refresh_interval = dialog.findChild(
                QComboBox,
                "processRefreshInterval",
            )
            process_cpu_threshold = dialog.findChild(
                QSpinBox,
                "processCpuAlertThreshold",
            )
            process_memory_threshold = dialog.findChild(
                QSpinBox,
                "processMemoryAlertThreshold",
            )
            overheating_threshold = dialog.findChild(
                QSpinBox,
                "overheatAlertThreshold",
            )
            temperature_unit = dialog.findChild(QComboBox, "temperatureUnit")
            theme = dialog.findChild(QComboBox, "theme")

            self.assertIsNotNone(refresh_interval)
            self.assertIsNotNone(process_refresh_interval)
            self.assertIsNotNone(process_cpu_threshold)
            self.assertIsNotNone(process_memory_threshold)
            self.assertIsNotNone(overheating_threshold)
            self.assertIsNotNone(temperature_unit)
            self.assertIsNotNone(theme)
            refresh_interval.setCurrentIndex(refresh_interval.findData(5000))
            process_refresh_interval.setCurrentIndex(
                process_refresh_interval.findData(5000)
            )
            process_cpu_threshold.setValue(75)
            process_memory_threshold.setValue(15)
            temperature_unit.setCurrentIndex(
                temperature_unit.findData("fahrenheit")
            )
            self.assertEqual(overheating_threshold.value(), 185)
            temperature_unit.setCurrentIndex(
                temperature_unit.findData("celsius")
            )
            self.assertEqual(overheating_threshold.value(), 85)
            temperature_unit.setCurrentIndex(
                temperature_unit.findData("fahrenheit")
            )
            self.assertEqual(overheating_threshold.value(), 185)
            overheating_threshold.setValue(194)
            theme.setCurrentIndex(theme.findData("liquid_glass"))
            self.assertEqual(
                theme.itemText(theme.currentIndex()),
                "Liquid Glass",
            )
            dialog._save()

            self.assertEqual(settings.refresh_interval_ms(), 5000)
            self.assertEqual(settings.process_refresh_interval_ms(), 5000)
            self.assertEqual(settings.process_cpu_alert_threshold_percent(), 75)
            self.assertEqual(settings.process_memory_alert_threshold_percent(), 15)
            self.assertAlmostEqual(
                settings.overheating_alert_threshold_celsius(),
                fahrenheit_to_celsius(194),
            )
            self.assertEqual(settings.temperature_unit(), "fahrenheit")
            self.assertEqual(settings.theme(), "liquid_glass")
            self.assertEqual(dialog.result(), SettingsDialog.DialogCode.Accepted)

    def test_all_supported_themes_have_distinct_palettes(self) -> None:
        stylesheets = {
            theme: stylesheet_for(theme)
            for theme in SettingsService.SUPPORTED_THEMES
        }

        self.assertIn("#0b1020", stylesheets["dark"])
        self.assertIn("#f4f6fb", stylesheets["light"])
        self.assertIn("#4dd0c8", stylesheets["ocean"])
        self.assertIn("#79d99a", stylesheets["forest"])
        self.assertIn("#ff9f80", stylesheets["sunset"])
        self.assertIn("qlineargradient", stylesheets["liquid_glass"])
        self.assertIn("rgba(255, 255, 255", stylesheets["liquid_glass"])
        self.assertEqual(len(stylesheets), len(set(stylesheets.values())))

    def test_navigation_selection_uses_theme_specific_colors(self) -> None:
        active_backgrounds = {
            theme_colors(theme).nav_active_background
            for theme in SettingsService.SUPPORTED_THEMES
        }
        active_borders = {
            theme_colors(theme).nav_active_border
            for theme in SettingsService.SUPPORTED_THEMES
        }

        self.assertEqual(len(active_backgrounds), len(SettingsService.SUPPORTED_THEMES))
        self.assertEqual(len(active_borders), len(SettingsService.SUPPORTED_THEMES))
        for theme in SettingsService.SUPPORTED_THEMES:
            stylesheet = stylesheet_for(theme)
            self.assertIn("QToolButton#navigationButton:checked", stylesheet)
        glass_stylesheet = stylesheet_for("liquid_glass")
        self.assertIn("QFrame#navigationSidebar", glass_stylesheet)
        self.assertIn("rgba(235, 247, 255, 0.72)", glass_stylesheet)
        self.assertIn("rgba(245, 250, 255, 0.2)", glass_stylesheet)
        self.assertIn("QTableWidget#temperatureTable", glass_stylesheet)
        self.assertIn("QComboBox, QSpinBox", glass_stylesheet)


if __name__ == "__main__":
    unittest.main()
