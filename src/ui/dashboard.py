"""Main application dashboard window."""

import logging
from collections.abc import Callable

import psutil
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QCloseEvent, QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.ui.components.live_graph import GraphSeries, LiveGraph
from src.monitoring.cpu import get_cpu_model, get_cpu_usage
from src.monitoring.gpu import GpuMonitor, GpuSample
from src.monitoring.memory import get_memory_usage
from src.monitoring.network import NetworkRateMonitor, NetworkRates
from src.monitoring.storage import get_storage_usage
from src.monitoring.usage import ResourceUsage
from src.services.settings import SettingsService
from src.ui.settings import SettingsDialog
from src.ui.theme import stylesheet_for

logger = logging.getLogger(__name__)


class Dashboard(QMainWindow):
    """Top-level window for the PulseMonitor desktop application."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PulseMonitor")
        self.setMinimumSize(800, 600)
        self.resize(1040, 720)
        self._settings = SettingsService()

        self._metric_values: dict[str, QLabel] = {}
        self._metric_states: dict[str, QLabel] = {}
        self._metric_details: dict[str, QLabel] = {}
        self._graphs: dict[str, LiveGraph] = {}
        try:
            self._cpu_model = get_cpu_model() or "Processor model unavailable"
        except OSError:
            logger.exception("Unable to read processor model")
            self._cpu_model = "Processor model unavailable"
        self._network_monitor = NetworkRateMonitor()
        self._gpu_monitor = GpuMonitor(self)
        self._gpu_monitor_started = False

        root = QWidget()
        root.setObjectName("dashboardRoot")
        self._root_widget = root
        root.setStyleSheet(stylesheet_for(self._settings.theme()))

        layout = QVBoxLayout(root)
        layout.setContentsMargins(40, 24, 40, 28)
        layout.setSpacing(0)
        layout.addLayout(self._create_header())
        layout.addSpacing(18)

        tabs = QTabWidget()
        tabs.setObjectName("dashboardTabs")
        tabs.addTab(self._create_overview_page(), "Overview")
        tabs.addTab(self._create_graphs_page(), "Live graphs")
        layout.addWidget(tabs, 1)

        self.setCentralWidget(root)
        geometry = self._settings.window_geometry()
        if geometry is not None and not self.restoreGeometry(geometry):
            logger.warning("Unable to restore saved window geometry")

        self._refresh_metrics()
        self._timer = QTimer(self)
        self._timer.setInterval(self._settings.refresh_interval_ms())
        self._timer.timeout.connect(self._refresh_metrics)
        self._timer.start()
        self._gpu_monitor.sample_updated.connect(self._update_gpu_sample)
        self._gpu_monitor.status_changed.connect(self._update_gpu_status)

    def _create_overview_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(0)

        title = QLabel("System overview")
        title.setObjectName("pageTitle")
        subtitle = QLabel("A clear picture of your device.")
        subtitle.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addSpacing(6)
        layout.addWidget(subtitle)
        layout.addSpacing(20)

        metrics = QGridLayout()
        metrics.setSpacing(16)
        metric_names = (
            ("cpu", "CPU"),
            ("memory", "Memory"),
            ("storage", "Storage"),
            ("network", "Network"),
            ("gpu", "GPU"),
        )
        for index, (key, name) in enumerate(metric_names):
            metrics.addWidget(
                self._create_metric_card(key, name),
                index // 3,
                index % 3,
            )
        layout.addLayout(metrics)
        layout.addSpacing(20)
        layout.addWidget(self._create_status_card())
        layout.addStretch(1)
        return page

    def _create_graphs_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(0)

        title = QLabel("Live graphs")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Recent samples update with your monitoring interval.")
        subtitle.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addSpacing(6)
        layout.addWidget(subtitle)
        layout.addSpacing(20)

        graph_definitions = (
            (
                "cpu",
                "CPU usage",
                (GraphSeries("Usage", "#7367f0"),),
                100.0,
                "%",
            ),
            (
                "memory",
                "Memory usage",
                (GraphSeries("Used", "#20a39e"),),
                100.0,
                "%",
            ),
            (
                "storage",
                "Storage usage",
                (GraphSeries("Used", "#d18b27"),),
                100.0,
                "%",
            ),
            (
                "network",
                "Network throughput",
                (
                    GraphSeries("Download", "#20a36a"),
                    GraphSeries("Upload", "#d65b7b"),
                ),
                None,
                "KiB/s",
            ),
            (
                "gpu",
                "Peak GPU engine utilization",
                (GraphSeries("Peak engine", "#e36a4e"),),
                100.0,
                "%",
            ),
        )
        graphs = QGridLayout()
        graphs.setSpacing(16)
        for index, (key, title_text, series, maximum, unit) in enumerate(
            graph_definitions
        ):
            graph = LiveGraph(
                title_text,
                series,
                maximum=maximum,
                unit=unit,
            )
            self._graphs[key] = graph
            graphs.addWidget(graph, index // 3, index % 3)
        graphs.setRowStretch(0, 1)
        graphs.setRowStretch(1, 1)
        graphs.setColumnStretch(0, 1)
        graphs.setColumnStretch(1, 1)
        graphs.setColumnStretch(2, 1)
        layout.addLayout(graphs, 1)
        return page

    def _create_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(12)

        mark = QLabel("P")
        mark.setObjectName("brandMark")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(40, 40)
        header.addWidget(mark)

        brand = QVBoxLayout()
        brand.setSpacing(2)
        name = QLabel("PulseMonitor")
        name.setObjectName("brandName")
        caption = QLabel("DESKTOP APP")
        caption.setObjectName("brandCaption")
        brand.addWidget(name)
        brand.addWidget(caption)
        header.addLayout(brand)
        header.addStretch(1)

        badge = QLabel("LOCAL MONITORING")
        badge.setObjectName("previewBadge")
        header.addWidget(badge)

        settings_button = QPushButton("Preferences")
        settings_button.setObjectName("settingsButton")
        settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_button.clicked.connect(self._open_settings)
        header.addWidget(settings_button)
        return header

    def _create_metric_card(self, key: str, name: str) -> QFrame:
        card = QFrame()
        card.setObjectName("metricCard")
        card.setMinimumHeight(136)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        content = QVBoxLayout(card)
        content.setContentsMargins(20, 18, 20, 18)
        content.setSpacing(0)

        heading = QLabel(name)
        heading.setObjectName("metricName")
        if key == "network":
            initial_value = "Download: --"
        elif key == "gpu":
            initial_value = "N/A"
        else:
            initial_value = "..."
        value = QLabel(initial_value)
        value.setObjectName(
            "networkMetricValue" if key == "network" else "metricValue"
        )
        if key == "gpu":
            state_text = self._gpu_monitor.model or "GPU model unavailable"
        else:
            state_text = "Sampling..."
        state = QLabel(state_text)
        state.setObjectName("metricState")
        self._metric_values[key] = value
        self._metric_states[key] = state

        content.addWidget(heading)
        content.addStretch(1)
        content.addWidget(value)
        content.addSpacing(4)
        content.addWidget(state)
        if key == "gpu":
            detail = QLabel("Checking GPU telemetry")
            detail.setObjectName("metricDetail")
            detail.setWordWrap(True)
            self._metric_details[key] = detail
            content.addWidget(detail)
        return card

    @staticmethod
    def _create_status_card() -> QFrame:
        card = QFrame()
        card.setObjectName("statusCard")
        content = QHBoxLayout(card)
        content.setContentsMargins(20, 20, 20, 20)
        content.setSpacing(16)

        icon = QLabel("i")
        icon.setObjectName("statusIcon")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setFixedSize(42, 42)
        content.addWidget(icon)

        message = QVBoxLayout()
        message.setSpacing(5)
        title = QLabel("Live local monitoring")
        title.setObjectName("statusTitle")
        description = QLabel(
            "Metrics refresh automatically and are collected locally. No account or internet connection is required."
        )
        description.setObjectName("statusDescription")
        description.setWordWrap(True)
        message.addWidget(title)
        message.addWidget(description)
        content.addLayout(message, 1)
        return card

    def _refresh_metrics(self) -> None:
        try:
            cpu_usage = get_cpu_usage()
            self._metric_values["cpu"].setText(f"{cpu_usage:.0f}%")
            self._metric_states["cpu"].setText(self._cpu_model)
            self._graphs["cpu"].add_sample((cpu_usage,))
        except (OSError, psutil.Error):
            logger.exception("Unable to collect CPU usage")
            self._set_unavailable("cpu")

        memory_usage = self._update_resource_metric("memory", get_memory_usage)
        if memory_usage is not None:
            self._graphs["memory"].add_sample((memory_usage.percent,))

        storage_usage = self._update_resource_metric("storage", get_storage_usage)
        if storage_usage is not None:
            self._graphs["storage"].add_sample((storage_usage.percent,))

        try:
            rates = self._network_monitor.sample()
        except (OSError, psutil.Error):
            logger.exception("Unable to collect network usage")
            self._set_unavailable("network")
        else:
            if rates is None:
                self._metric_values["network"].setText("Sampling...")
                self._metric_states["network"].setText("Waiting for rate sample")
            elif not isinstance(rates, NetworkRates):
                raise TypeError("network collector returned an invalid result")
            else:
                self._metric_values["network"].setText(
                    f"Download: {self._format_rate(rates.download_bytes_per_second)}"
                )
                self._metric_states["network"].setText(
                    f"Upload: {self._format_rate(rates.upload_bytes_per_second)}"
                )
                self._graphs["network"].add_sample(
                    (
                        rates.download_bytes_per_second / 1024,
                        rates.upload_bytes_per_second / 1024,
                    )
                )

    def _update_gpu_sample(self, sample: GpuSample) -> None:
        self._metric_values["gpu"].setText(
            f"{sample.peak_engine_usage_percent:.0f}%"
        )
        if sample.shared_memory_used_bytes is None:
            memory_status = "Shared RAM; dedicated VRAM unavailable"
        else:
            memory_status = (
                "Shared GPU RAM reported: "
                f"{self._format_gib(sample.shared_memory_used_bytes)} GiB"
                "; dedicated VRAM not applicable"
            )
        self._metric_details["gpu"].setText(memory_status)
        self._graphs["gpu"].add_sample((sample.peak_engine_usage_percent,))

    def _update_gpu_status(self, status: str) -> None:
        self._metric_details["gpu"].setText(status)

    def _update_resource_metric(
        self,
        key: str,
        collect: Callable[[], ResourceUsage],
    ) -> ResourceUsage | None:
        try:
            usage = collect()
        except (OSError, psutil.Error):
            logger.exception("Unable to collect %s usage", key)
            self._set_unavailable(key)
            return None

        if not isinstance(usage, ResourceUsage):
            raise TypeError(f"{key} collector returned an invalid result")

        self._metric_values[key].setText(f"{usage.percent:.0f}%")
        self._metric_states[key].setText(
            f"{self._format_gib(usage.used_bytes)} / "
            f"{self._format_gib(usage.total_bytes)} GiB"
        )
        return usage

    def _set_unavailable(self, key: str) -> None:
        self._metric_values[key].setText("N/A")
        self._metric_states[key].setText("Unavailable")

    @staticmethod
    def _format_gib(size_bytes: int) -> str:
        gibibytes = size_bytes / (1024**3)
        return f"{gibibytes:.1f}"

    @staticmethod
    def _format_rate(rate: float) -> str:
        units = ("B/s", "KiB/s", "MiB/s", "GiB/s")
        unit_index = 0
        while rate >= 1024 and unit_index < len(units) - 1:
            rate /= 1024
            unit_index += 1
        return f"{rate:.1f} {units[unit_index]}"

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._timer.setInterval(self._settings.refresh_interval_ms())
            self._root_widget.setStyleSheet(
                stylesheet_for(self._settings.theme())
            )

    def showEvent(self, event: QShowEvent) -> None:
        if not self._gpu_monitor_started:
            self._gpu_monitor_started = True
            self._gpu_monitor.start()
        super().showEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._gpu_monitor.stop()
        try:
            self._settings.set_window_geometry(self.saveGeometry())
        except OSError:
            logger.exception("Unable to save the dashboard window geometry")
        super().closeEvent(event)
