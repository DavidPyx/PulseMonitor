"""Tests for persisted local preferences."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QByteArray, QSettings
from PySide6.QtWidgets import QApplication, QComboBox

from src.services.settings import SettingsService
from src.ui.settings import SettingsDialog
from src.ui.theme import stylesheet_for


class SettingsServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_refresh_interval_persists_between_service_instances(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "settings.ini")
            service = SettingsService(QSettings(path, QSettings.Format.IniFormat))

            self.assertEqual(service.refresh_interval_ms(), 1000)
            service.set_refresh_interval_ms(2000)
            service.set_theme("light")
            geometry = QByteArray(b"saved-window-geometry")
            service.set_window_geometry(geometry)

            reloaded = SettingsService(
                QSettings(path, QSettings.Format.IniFormat)
            )
            self.assertEqual(reloaded.refresh_interval_ms(), 2000)
            self.assertEqual(reloaded.theme(), "light")
            self.assertEqual(reloaded.window_geometry(), geometry)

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

    def test_preferences_dialog_saves_interval_and_theme(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = SettingsService(
                QSettings(
                    os.path.join(directory, "settings.ini"),
                    QSettings.Format.IniFormat,
                )
            )
            dialog = SettingsDialog(settings)
            refresh_interval = dialog.findChild(QComboBox, "refreshInterval")
            theme = dialog.findChild(QComboBox, "theme")

            self.assertIsNotNone(refresh_interval)
            self.assertIsNotNone(theme)
            refresh_interval.setCurrentIndex(refresh_interval.findData(5000))
            theme.setCurrentIndex(theme.findData("light"))
            dialog._save()

            self.assertEqual(settings.refresh_interval_ms(), 5000)
            self.assertEqual(settings.theme(), "light")
            self.assertEqual(dialog.result(), SettingsDialog.DialogCode.Accepted)

    def test_dark_and_light_themes_have_distinct_palettes(self) -> None:
        dark_stylesheet = stylesheet_for("dark")
        light_stylesheet = stylesheet_for("light")

        self.assertIn("#0b1020", dark_stylesheet)
        self.assertIn("#f4f6fb", light_stylesheet)
        self.assertNotEqual(dark_stylesheet, light_stylesheet)


if __name__ == "__main__":
    unittest.main()
