"""User interface for local application preferences."""

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src import __version__
from src.core.temperature_units import (
    TemperatureUnit,
    from_celsius,
    to_celsius,
    unit_symbol,
)
from src.services.autostart import AutostartService
from src.services.settings import (
    CUSTOM_THEME_COLOR_DEFAULTS,
    SettingsService,
)
from src.ui.theme import stylesheet_for

_CUSTOM_COLOR_LABELS = {
    "background": "Background",
    "surface": "Cards and surfaces",
    "text": "Text",
    "accent": "Accent",
    "graph_cpu": "CPU graph",
    "graph_memory": "Memory graph",
    "graph_storage": "Storage graph",
    "graph_download": "Network download",
    "graph_upload": "Network upload",
    "graph_gpu": "GPU graph",
    "graph_temperature": "Temperature graph",
}
_CUSTOM_THEME_FORMAT = "PulseMonitor custom theme"
_CUSTOM_THEME_VERSION = 1


class SettingsDialog(QDialog):
    """Dialog for changing preferences stored on this device."""

    def __init__(
        self,
        settings: SettingsService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._autostart_service = AutostartService()
        self._custom_colors = settings.custom_theme_colors()
        self._custom_color_buttons: dict[str, QPushButton] = {}
        self.setObjectName("settingsDialog")
        self.setWindowTitle("PulseMonitor Preferences")
        self.setMinimumSize(440, 520)
        self.resize(500, 640)
        self.setStyleSheet(
            stylesheet_for(
                settings.theme(),
                self._custom_colors if settings.theme() == "custom" else None,
            )
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Preferences")
        title.setObjectName("dialogTitle")
        description = QLabel("These preferences are saved on this device.")
        description.setObjectName("dialogDescription")
        layout.addWidget(title)
        layout.addWidget(description)

        self._tabs = QTabWidget()
        self._tabs.setObjectName("settingsTabs")
        self._tabs.tabBar().hide()
        self._section_bar = QTabBar()
        self._section_bar.setObjectName("settingsTabBar")
        self._section_bar.setExpanding(True)
        self._section_bar.setUsesScrollButtons(False)
        self._section_bar.currentChanged.connect(self._tabs.setCurrentIndex)
        self._tabs.currentChanged.connect(self._section_bar.setCurrentIndex)

        self._settings_panel = QFrame()
        self._settings_panel.setObjectName("settingsPanel")
        panel_layout = QVBoxLayout(self._settings_panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        panel_layout.addWidget(self._section_bar)
        panel_layout.addWidget(self._tabs, 1)
        layout.addWidget(self._settings_panel, 1)

        self._create_general_tab()
        self._create_notifications_tab()
        self._create_appearance_tab()
        self._create_startup_tab()
        self._create_about_tab()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _create_general_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 14, 10, 10)
        form = QFormLayout()
        form.setSpacing(14)

        refresh_label = QLabel("Metric refresh rate")
        refresh_label.setObjectName("fieldLabel")
        self._refresh_interval = QComboBox()
        self._refresh_interval.setObjectName("refreshInterval")
        for interval in SettingsService.REFRESH_INTERVALS_MS:
            seconds = interval // 1000
            self._refresh_interval.addItem(
                f"Every {seconds} second" + ("" if seconds == 1 else "s"),
                interval,
            )
        self._refresh_interval.setCurrentIndex(
            self._refresh_interval.findData(self._settings.refresh_interval_ms())
        )
        form.addRow(refresh_label, self._refresh_interval)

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
        self._process_refresh_interval.setCurrentIndex(
            self._process_refresh_interval.findData(
                self._settings.process_refresh_interval_ms()
            )
        )
        form.addRow(process_refresh_label, self._process_refresh_interval)

        layout.addLayout(form)
        layout.addStretch(1)
        self._add_tab(page, "General")

    def _create_notifications_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 14, 10, 10)
        form = QFormLayout()
        form.setSpacing(14)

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

        self._temperature_display_unit: TemperatureUnit = (
            self._settings.temperature_unit()
        )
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
        form.addRow(overheating_label, self._overheating_threshold)

        layout.addLayout(form)
        layout.addStretch(1)
        self._add_tab(page, "Notifications")

    def _create_appearance_tab(self) -> None:
        scroll_area = QScrollArea()
        scroll_area.setObjectName("appearanceScrollArea")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setAutoFillBackground(False)
        scroll_area.viewport().setObjectName("appearanceViewport")
        scroll_area.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setObjectName("appearanceContent")
        content.setAutoFillBackground(False)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 14, 10, 10)

        form = QFormLayout()
        form.setSpacing(12)
        theme_label = QLabel("Appearance")
        theme_label.setObjectName("fieldLabel")
        self._theme = QComboBox()
        self._theme.setObjectName("theme")
        for theme_name in SettingsService.SUPPORTED_THEMES:
            self._theme.addItem(theme_name.replace("_", " ").title(), theme_name)
        self._theme.setCurrentIndex(self._theme.findData(self._settings.theme()))
        form.addRow(theme_label, self._theme)

        temperature_unit_label = QLabel("Temperature unit")
        temperature_unit_label.setObjectName("fieldLabel")
        self._temperature_unit = QComboBox()
        self._temperature_unit.setObjectName("temperatureUnit")
        self._temperature_unit.addItem("Celsius (°C)", "celsius")
        self._temperature_unit.addItem("Fahrenheit (°F)", "fahrenheit")
        self._temperature_unit.setCurrentIndex(
            self._temperature_unit.findData(self._temperature_display_unit)
        )
        self._temperature_unit.currentIndexChanged.connect(
            self._temperature_unit_changed
        )
        form.addRow(temperature_unit_label, self._temperature_unit)
        layout.addLayout(form)

        color_group = QWidget()
        color_layout = QVBoxLayout(color_group)
        color_layout.setContentsMargins(0, 0, 0, 0)
        theme_actions = QHBoxLayout()
        import_theme = QPushButton("Import theme")
        import_theme.setObjectName("importCustomTheme")
        import_theme.clicked.connect(self._import_custom_theme)
        export_theme = QPushButton("Export theme")
        export_theme.setObjectName("exportCustomTheme")
        export_theme.clicked.connect(self._export_custom_theme)
        theme_actions.addWidget(import_theme)
        theme_actions.addWidget(export_theme)
        color_layout.addLayout(theme_actions)
        interface_heading = QLabel("Interface colors")
        interface_heading.setObjectName("settingsSectionHeading")
        color_layout.addSpacing(8)
        color_layout.addWidget(interface_heading)
        interface_form = QFormLayout()
        interface_form.setSpacing(8)
        for key in ("background", "surface", "text", "accent"):
            interface_form.addRow(
                _CUSTOM_COLOR_LABELS[key],
                self._create_custom_color_button(key),
            )
        color_layout.addLayout(interface_form)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setObjectName("settingsDivider")
        color_layout.addWidget(separator)

        graphs_heading = QLabel("Graph colors")
        graphs_heading.setObjectName("settingsSectionHeading")
        color_layout.addWidget(graphs_heading)
        graph_form = QFormLayout()
        graph_form.setSpacing(8)
        for key in tuple(CUSTOM_THEME_COLOR_DEFAULTS)[4:]:
            graph_form.addRow(
                _CUSTOM_COLOR_LABELS[key],
                self._create_custom_color_button(key),
            )
        color_layout.addLayout(graph_form)
        layout.addWidget(color_group)
        layout.addStretch(1)

        scroll_area.setWidget(content)
        self._custom_colors_group = color_group
        self._add_tab(scroll_area, "Appearance")
        self._theme.currentIndexChanged.connect(self._theme_selection_changed)
        self._theme_selection_changed(self._theme.currentIndex())

    def _create_startup_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 14, 10, 10)

        self._autostart = QCheckBox("Start PulseMonitor when I sign in")
        self._autostart.setObjectName("autostart")
        self._autostart.setChecked(self._autostart_service.is_enabled())
        self._autostart.setEnabled(self._autostart_service.supported)
        layout.addWidget(self._autostart)

        self._start_minimized = QCheckBox("Start PulseMonitor minimized")
        self._start_minimized.setObjectName("startMinimized")
        self._start_minimized.setChecked(self._settings.start_minimized())
        layout.addWidget(self._start_minimized)

        start_minimized_description = QLabel(
            "The dashboard opens minimized and can be restored from the taskbar "
            "or system tray."
        )
        start_minimized_description.setObjectName("dialogDescription")
        start_minimized_description.setWordWrap(True)
        layout.addWidget(start_minimized_description)

        description = QLabel(
            "Autostart is configured for this user account on Linux. "
            "It is off by default."
            if self._autostart_service.supported
            else "Automatic startup is currently supported on Linux only."
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        layout.addWidget(description)
        layout.addStretch(1)
        self._add_tab(page, "Startup")

    def _create_about_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 24, 18, 18)
        layout.setSpacing(10)

        logo = QLabel()
        logo.setObjectName("aboutLogo")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_pixmap = QPixmap(
            str(Path(__file__).resolve().parents[2] / "PulseMonitor.png")
        )
        if not logo_pixmap.isNull():
            logo.setPixmap(
                logo_pixmap.scaled(
                    88,
                    88,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(logo)

        name = QLabel("PulseMonitor")
        name.setObjectName("aboutName")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(name)

        version = QLabel(f"Version {__version__}")
        version.setObjectName("aboutVersion")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version)

        description = QLabel(
            "An offline-first desktop system monitor. Basic monitoring works "
            "without an account or internet connection."
        )
        description.setObjectName("aboutDescription")
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description.setWordWrap(True)
        layout.addWidget(description)

        project_link = QLabel(
            '<a href="https://github.com/DavidPyx/PulseMonitor">'
            "View project on GitHub</a>"
        )
        project_link.setObjectName("aboutProjectLink")
        project_link.setAlignment(Qt.AlignmentFlag.AlignCenter)
        project_link.setOpenExternalLinks(True)
        layout.addWidget(project_link)
        layout.addStretch(1)
        self._add_tab(page, "About")

    def _add_tab(self, page: QWidget, title: str) -> None:
        self._tabs.addTab(page, title)
        self._section_bar.addTab(title)

    def _create_custom_color_button(self, key: str) -> QPushButton:
        button = QPushButton()
        button.setObjectName(f"customColor_{key}")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumWidth(128)
        self._custom_color_buttons[key] = button
        self._update_custom_color_button(key)
        button.clicked.connect(lambda: self._choose_custom_color(key))
        return button

    def _choose_custom_color(self, key: str) -> None:
        selected = QColorDialog.getColor(
            QColor(self._custom_colors[key]),
            self,
            f"Choose {_CUSTOM_COLOR_LABELS[key]}",
        )
        if not selected.isValid():
            return
        self._custom_colors[key] = selected.name().upper()
        self._update_custom_color_button(key)
        self._theme_selection_changed(self._theme.currentIndex())

    def _update_custom_color_button(self, key: str) -> None:
        value = self._custom_colors[key]
        color = QColor(value)
        text_color = "#101522" if color.lightness() > 150 else "#F5F8FF"
        self._custom_color_buttons[key].setText(value.upper())
        self._custom_color_buttons[key].setStyleSheet(
            "QPushButton {"
            f"background-color: {value}; color: {text_color}; "
            "border: 1px solid rgba(220, 237, 255, 0.4); "
            "border-radius: 9px; padding: 6px 12px;"
            "}"
            "QPushButton:hover { border-color: #9bc5ff; }"
        )

    def _export_custom_theme(self) -> None:
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export custom theme",
            "PulseMonitor-custom-theme.json",
            "PulseMonitor themes (*.json)",
        )
        if not file_path:
            return
        if Path(file_path).suffix.lower() != ".json":
            file_path = f"{file_path}.json"

        theme_file = {
            "format": _CUSTOM_THEME_FORMAT,
            "version": _CUSTOM_THEME_VERSION,
            "colors": self._custom_colors,
        }
        try:
            Path(file_path).write_text(
                json.dumps(theme_file, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as error:
            QMessageBox.critical(
                self,
                "Could not export custom theme",
                str(error),
            )
            return
        QMessageBox.information(
            self,
            "Custom theme exported",
            f"Theme saved to {file_path}.",
        )

    def _import_custom_theme(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import custom theme",
            "",
            "PulseMonitor themes (*.json)",
        )
        if not file_path:
            return

        try:
            theme_path = Path(file_path)
            if theme_path.stat().st_size > 64 * 1024:
                raise ValueError("Custom theme files must be smaller than 64 KB.")
            theme_file = json.loads(theme_path.read_text(encoding="utf-8"))
            colors = self._validate_custom_theme_file(theme_file)
        except (OSError, UnicodeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "Could not import custom theme",
                str(error),
            )
            return

        self._custom_colors = colors
        for key in self._custom_colors:
            self._update_custom_color_button(key)
        self._theme.setCurrentIndex(self._theme.findData("custom"))
        self._theme_selection_changed(self._theme.currentIndex())
        QMessageBox.information(
            self,
            "Custom theme imported",
            "Theme colors are loaded. Save preferences to apply them.",
        )

    @staticmethod
    def _validate_custom_theme_file(theme_file: object) -> dict[str, str]:
        if not isinstance(theme_file, dict):
            raise ValueError("The selected file is not a custom theme.")
        if (
            theme_file.get("format") != _CUSTOM_THEME_FORMAT
            or type(theme_file.get("version")) is not int
            or theme_file["version"] != _CUSTOM_THEME_VERSION
        ):
            raise ValueError("The selected file has an unsupported theme format.")
        colors = theme_file.get("colors")
        if not isinstance(colors, dict):
            raise ValueError("The custom theme file is missing its colors.")
        if set(colors) != set(CUSTOM_THEME_COLOR_DEFAULTS):
            raise ValueError("The custom theme file must include every theme color.")

        validated_colors: dict[str, str] = {}
        for key in CUSTOM_THEME_COLOR_DEFAULTS:
            color = colors[key]
            if not isinstance(color, str):
                raise ValueError(f"Invalid custom theme color {key}: {color}")
            SettingsService.validate_custom_theme_color(color, key)
            validated_colors[key] = color
        return validated_colors

    def _theme_selection_changed(self, index: int) -> None:
        if index < 0:
            return
        theme = self._theme.currentData()
        if theme not in SettingsService.SUPPORTED_THEMES:
            raise ValueError(f"Unsupported theme: {theme}")
        self._custom_colors_group.setVisible(theme == "custom")
        self.setStyleSheet(
            stylesheet_for(
                theme,
                self._custom_colors if theme == "custom" else None,
            )
        )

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
                custom_theme_colors=self._custom_colors,
                start_minimized=self._start_minimized.isChecked(),
            )
            if (
                self._autostart_service.supported
                and self._autostart_service.is_enabled()
                != self._autostart.isChecked()
            ):
                self._autostart_service.set_enabled(self._autostart.isChecked())
        except (OSError, ValueError) as error:
            QMessageBox.critical(
                self,
                "Could not save preferences",
                str(error),
            )
            return
        self.accept()
