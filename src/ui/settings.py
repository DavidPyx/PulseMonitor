"""User interface for local application preferences."""

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core.temperature_units import (
    TemperatureUnit,
    from_celsius,
    to_celsius,
    unit_symbol,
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

        process_refresh_label = QLabel("Process list refresh rate")
        process_refresh_label.setObjectName("fieldLabel")
        self._process_refresh_interval = QComboBox()
        self._process_refresh_interval.setObjectName("processRefreshInterval")
        for interval in SettingsService.PROCESS_REFRESH_INTERVALS_MS:
            seconds = interval // 1000
            self._process_refresh_interval.addItem(
                f"Every {seconds} second" + ("" if seconds == 1 else "s"),
                interval,
            )
        current_process_index = self._process_refresh_interval.findData(
            self._settings.process_refresh_interval_ms()
        )
        self._process_refresh_interval.setCurrentIndex(current_process_index)
        form.addRow(process_refresh_label, self._process_refresh_interval)

        process_cpu_label = QLabel("Process CPU alert")
        process_cpu_label.setObjectName("fieldLabel")
        self._process_cpu_threshold = QSpinBox()
        self._process_cpu_threshold.setObjectName("processCpuAlertThreshold")
        self._process_cpu_threshold.setRange(
            *SettingsService.PROCESS_CPU_ALERT_THRESHOLD_RANGE
        )
        self._process_cpu_threshold.setSuffix("%")
        self._process_cpu_threshold.setToolTip(
            "A process can use more than 100% on a multicore CPU."
        )
        self._process_cpu_threshold.setValue(
            self._settings.process_cpu_alert_threshold_percent()
        )
        form.addRow(process_cpu_label, self._process_cpu_threshold)

        process_memory_label = QLabel("Process memory alert")
        process_memory_label.setObjectName("fieldLabel")
        self._process_memory_threshold = QSpinBox()
        self._process_memory_threshold.setObjectName("processMemoryAlertThreshold")
        self._process_memory_threshold.setRange(
            *SettingsService.PROCESS_MEMORY_ALERT_THRESHOLD_RANGE
        )
        self._process_memory_threshold.setSuffix("% of RAM")
        self._process_memory_threshold.setValue(
            self._settings.process_memory_alert_threshold_percent()
        )
        form.addRow(process_memory_label, self._process_memory_threshold)

        temperature_unit_label = QLabel("Temperature unit")
        temperature_unit_label.setObjectName("fieldLabel")
        self._temperature_unit = QComboBox()
        self._temperature_unit.setObjectName("temperatureUnit")
        self._temperature_unit.addItem("Celsius (°C)", "celsius")
        self._temperature_unit.addItem("Fahrenheit (°F)", "fahrenheit")
        self._temperature_unit.setCurrentIndex(
            self._temperature_unit.findData(self._settings.temperature_unit())
        )
        self._temperature_display_unit: TemperatureUnit = (
            self._settings.temperature_unit()
        )
        form.addRow(temperature_unit_label, self._temperature_unit)

        overheating_label = QLabel("Overheating alert")
        overheating_label.setObjectName("fieldLabel")
        self._overheating_threshold = QSpinBox()
        self._overheating_threshold.setObjectName("overheatAlertThreshold")
        self._configure_overheating_threshold(self._temperature_display_unit)
        self._overheating_threshold.setValue(
            round(
                from_celsius(
                    self._settings.overheating_alert_threshold_celsius(),
                    self._temperature_display_unit,
                )
            )
        )
        self._temperature_unit.currentIndexChanged.connect(
            self._temperature_unit_changed
        )
        form.addRow(overheating_label, self._overheating_threshold)

        theme_label = QLabel("Appearance")
        theme_label.setObjectName("fieldLabel")
        self._theme = QComboBox()
        self._theme.setObjectName("theme")
        for theme_name in SettingsService.SUPPORTED_THEMES:
            self._theme.addItem(theme_name.replace("_", " ").title(), theme_name)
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

    def _temperature_unit_changed(self, index: int) -> None:
        if index < 0:
            return
        selected_data = self._temperature_unit.currentData()
        if selected_data == "celsius":
            selected_unit: TemperatureUnit = "celsius"
        elif selected_data == "fahrenheit":
            selected_unit = "fahrenheit"
        else:
            raise ValueError(f"Unsupported temperature unit: {selected_data}")
        if selected_unit == self._temperature_display_unit:
            return
        if self._temperature_display_unit == "celsius":
            converted_value = round(
                from_celsius(self._overheating_threshold.value(), selected_unit)
            )
        else:
            converted_value = round(
                to_celsius(
                    self._overheating_threshold.value(),
                    self._temperature_display_unit,
                )
            )
        self._temperature_display_unit = selected_unit
        self._configure_overheating_threshold(selected_unit)
        self._overheating_threshold.setValue(converted_value)

    def _configure_overheating_threshold(self, unit: TemperatureUnit) -> None:
        allowed_range = (
            SettingsService.OVERHEAT_ALERT_THRESHOLD_RANGE_C
            if unit == "celsius"
            else SettingsService.OVERHEAT_ALERT_THRESHOLD_RANGE_F
        )
        self._overheating_threshold.setRange(*allowed_range)
        self._overheating_threshold.setSuffix(f" {unit_symbol(unit)}")

    def _save(self) -> None:
        try:
            self._settings.set_preferences(
                self._refresh_interval.currentData(),
                self._theme.currentData(),
                self._process_refresh_interval.currentData(),
                self._process_cpu_threshold.value(),
                self._process_memory_threshold.value(),
                to_celsius(
                    self._overheating_threshold.value(),
                    self._temperature_display_unit,
                ),
                self._temperature_display_unit,
            )
        except OSError as error:
            QMessageBox.critical(
                self,
                "Could not save preferences",
                str(error),
            )
            return
        self.accept()
