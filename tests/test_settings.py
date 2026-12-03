"""Tests for persisted local preferences."""

import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QByteArray, QSettings
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
)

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

            custom_colors = service.custom_theme_colors()
            custom_colors["background"] = "#123456"
            service.set_preferences(
                2000,
                "light",
                2000,
                80,
                12,
                fahrenheit_to_celsius(203),
                "fahrenheit",
                custom_theme_colors=custom_colors,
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
            self.assertEqual(
                reloaded.custom_theme_colors()["background"],
                "#123456",
            )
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
            tabs = dialog.findChild(QTabWidget, "settingsTabs")
            appearance_scroll = dialog.findChild(
                QScrollArea,
                "appearanceScrollArea",
            )

            self.assertIsNotNone(refresh_interval)
            self.assertIsNotNone(process_refresh_interval)
            self.assertIsNotNone(process_cpu_threshold)
            self.assertIsNotNone(process_memory_threshold)
            self.assertIsNotNone(overheating_threshold)
            self.assertIsNotNone(temperature_unit)
            self.assertIsNotNone(theme)
            self.assertIsNotNone(tabs)
            self.assertIsNotNone(appearance_scroll)
            self.assertFalse(appearance_scroll.autoFillBackground())
            self.assertFalse(appearance_scroll.viewport().autoFillBackground())
            self.assertFalse(appearance_scroll.widget().autoFillBackground())
            self.assertEqual(
                [tabs.tabText(index) for index in range(tabs.count())],
                ["General", "Notifications", "Appearance", "Startup"],
            )
            custom_background = dialog.findChild(
                QPushButton,
                "customColor_background",
            )
            self.assertIsNotNone(custom_background)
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
            theme.setCurrentIndex(theme.findData("custom"))
            self.assertFalse(dialog._custom_colors_group.isHidden())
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

    def test_preferences_tabs_form_a_segmented_control(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )
            dialog = SettingsDialog(settings)
            dialog.show()
            self.app.processEvents()

            tabs = dialog.findChild(QTabWidget, "settingsTabs")
            tab_bar = dialog._section_bar
            self.assertEqual(tab_bar.objectName(), "settingsTabBar")
            self.assertEqual(dialog._settings_panel.objectName(), "settingsPanel")
            self.assertTrue(tab_bar.expanding())
            stylesheet = dialog.styleSheet()
            self.assertIn("QFrame#settingsPanel", stylesheet)
            self.assertIn("QTabBar#settingsTabBar::tab", stylesheet)
            self.assertIn("border-right: 1px solid", stylesheet)
            tab_bar.setCurrentIndex(2)
            self.assertEqual(tabs.currentIndex(), 2)
            tabs.setCurrentIndex(1)
            self.assertEqual(tab_bar.currentIndex(), 1)

    def test_custom_theme_color_picker_persists_selected_color(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )
            dialog = SettingsDialog(settings)
            dialog._theme.setCurrentIndex(dialog._theme.findData("custom"))
            color_button = dialog.findChild(QPushButton, "customColor_background")

            with patch(
                "src.ui.settings.QColorDialog.getColor",
                return_value=QColor("#123ABC"),
            ) as get_color:
                color_button.click()
                get_color.assert_called_once()
            dialog._save()

            self.assertEqual(
                settings.custom_theme_colors()["background"],
                "#123ABC",
            )
            self.assertEqual(settings.theme(), "custom")

    def test_startup_tab_creates_user_controlled_autostart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )
            with patch("src.ui.settings.AutostartService") as service_factory:
                service = service_factory.return_value
                service.supported = True
                service.is_enabled.return_value = False
                dialog = SettingsDialog(settings)
                autostart = dialog.findChild(QCheckBox, "autostart")

                self.assertIsNotNone(autostart)
                self.assertTrue(autostart.isEnabled())
                autostart.setChecked(True)
                dialog._save()

                service.set_enabled.assert_called_once_with(True)

    def test_rejects_invalid_custom_theme_color(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )

            with self.assertRaises(ValueError):
                settings.set_preferences(
                    1000,
                    "custom",
                    5000,
                    90,
                    10,
                    85,
                    custom_theme_colors={"background": "not-a-color"},
                )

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
        self.assertIn("QWidget#appearanceViewport", glass_stylesheet)
        self.assertIn("QWidget#appearanceContent", glass_stylesheet)
        self.assertIn("QFrame#navigationSidebar", glass_stylesheet)
        self.assertIn("rgba(235, 247, 255, 0.72)", glass_stylesheet)
        self.assertIn("rgba(245, 250, 255, 0.2)", glass_stylesheet)
        self.assertIn("QTableWidget#temperatureTable", glass_stylesheet)
        self.assertIn("QComboBox, QSpinBox", glass_stylesheet)
        self.assertIn("QComboBox::drop-down", glass_stylesheet)
        self.assertIn(
            "QTabBar#settingsTabBar::tab:selected",
            glass_stylesheet,
        )
        self.assertIn("QFrame#settingsPanel", glass_stylesheet)
        self.assertIn("border-right: 1px solid", glass_stylesheet)
        self.assertIn('QLabel#metricValue[metricKey="cpu"]', glass_stylesheet)
        self.assertIn("background-color: rgba(205, 224, 255, 0.2)", glass_stylesheet)


if __name__ == "__main__":
    unittest.main()
