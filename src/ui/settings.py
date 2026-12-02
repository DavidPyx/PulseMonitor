"""User interface for local application preferences."""

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from src.services.settings import SettingsService
from src.ui.theme import stylesheet_for


class SettingsDialog(QDialog):
    """Dialog for changing preferences stored on this device."""

    def __init__(
        self,
        settings: SettingsService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self.setObjectName("settingsDialog")
        self.setWindowTitle("PulseMonitor Preferences")
        self.setMinimumWidth(380)
        self.setStyleSheet(stylesheet_for(settings.theme()))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Preferences")
        title.setObjectName("dialogTitle")
        description = QLabel("These preferences are saved on this device.")
        description.setObjectName("dialogDescription")
        layout.addWidget(title)
        layout.addWidget(description)

        form = QFormLayout()
        form.setSpacing(12)
        label = QLabel("Metric refresh rate")
        label.setObjectName("fieldLabel")
        self._refresh_interval = QComboBox()
        self._refresh_interval.setObjectName("refreshInterval")
        for interval in SettingsService.REFRESH_INTERVALS_MS:
            seconds = interval // 1000
            self._refresh_interval.addItem(
                f"Every {seconds} second" + ("" if seconds == 1 else "s"),
                interval,
            )
        current_index = self._refresh_interval.findData(
            self._settings.refresh_interval_ms()
        )
        self._refresh_interval.setCurrentIndex(current_index)
        form.addRow(label, self._refresh_interval)

        theme_label = QLabel("Appearance")
        theme_label.setObjectName("fieldLabel")
        self._theme = QComboBox()
        self._theme.setObjectName("theme")
        self._theme.addItem("Dark", "dark")
        self._theme.addItem("Light", "light")
        self._theme.setCurrentIndex(self._theme.findData(self._settings.theme()))
        form.addRow(theme_label, self._theme)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self) -> None:
        try:
            self._settings.set_preferences(
                self._refresh_interval.currentData(),
                self._theme.currentData(),
            )
        except OSError as error:
            QMessageBox.critical(
                self,
                "Could not save preferences",
                str(error),
            )
            return
        self.accept()
