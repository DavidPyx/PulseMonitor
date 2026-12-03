"""Main application dashboard window."""

import logging
from dataclasses import dataclass
from pathlib import Path

import psutil
from PySide6.QtCore import (
    QByteArray,
    QEasingCurve,
    QObject,
    QPoint,
    QPropertyAnimation,
    QRect,
    QThread,
    QSize,
    Signal,
    Slot,
    QTimer,
    Qt,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFrame,
    QFileDialog,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.core.temperature_units import (
    TemperatureUnit,
    celsius_to_fahrenheit,
    fahrenheit_to_celsius,
    from_celsius,
    unit_symbol,
)
from src.ui.components.live_graph import GraphSeries, LiveGraph
from src.ui.components.hover_highlight_frame import HoverHighlightFrame
from src.ui.components.smooth_scroll_area import SmoothScrollArea
from src.ui.components.smooth_scroll_table import SmoothScrollTable
from src.monitoring.cpu import get_cpu_model, get_cpu_usage
from src.monitoring.gpu import GpuMonitor, GpuSample
from src.monitoring.memory import get_memory_usage
from src.monitoring.network import NetworkRateMonitor, NetworkRates
from src.monitoring.processes import ProcessMonitor
from src.monitoring.storage import get_storage_usage
from src.monitoring.temperature import (
    TemperatureMonitoringUnavailable,
    TemperatureReading,
    get_temperature_readings,
)
from src.monitoring.uptime import format_system_uptime, get_system_uptime_seconds
from src.monitoring.usage import ResourceUsage
from src.services.notifications import (
    DesktopNotificationService,
    ThresholdNotificationMonitor,
)
from src.services.statistics_export import export_statistics_csv
from src.services.settings import SettingsService
from src.ui.process_manager import ProcessManagerPage
from src.ui.settings import SettingsDialog
from src.ui.theme import contrast_text_color, stylesheet_for, theme_colors

logger = logging.getLogger(__name__)

_GRAPH_COLOR_SETTINGS = {
    "cpu": ("graph_cpu",),
    "memory": ("graph_memory",),
    "storage": ("graph_storage",),
    "network": ("graph_download", "graph_upload"),
    "gpu": ("graph_gpu",),
    "temperature": ("graph_temperature",),
}


@dataclass(frozen=True)
class _MetricsSample:
    cpu_usage: float | None
    memory_usage: ResourceUsage | None
    storage_usage: ResourceUsage | None
    network_rates: NetworkRates | None
    network_error: str | None
    uptime_seconds: float | None = None


class _MetricCard(HoverHighlightFrame):
    def __init__(self, highlight_color: str) -> None:
        super().__init__(highlight_color)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to view this metric graph full screen")


class _MetricsLoadWorker(QObject):
    finished = Signal(object)

    def __init__(self, settings: SettingsService | None = None) -> None:
        super().__init__()
        self._network_monitor = NetworkRateMonitor()

    @Slot()
    def prime_cpu(self) -> None:
        try:
            get_cpu_usage()
        except (OSError, psutil.Error):
            logger.exception("Unable to initialize CPU usage sampling")

    @Slot()
    def sample(self) -> None:
        cpu_usage: float | None = None
        try:
            cpu_usage = get_cpu_usage()
        except (OSError, psutil.Error):
            logger.exception("Unable to collect CPU usage")

        memory_usage: ResourceUsage | None = None
        try:
            memory_usage = get_memory_usage()
        except (OSError, psutil.Error):
            logger.exception("Unable to collect memory usage")
        if memory_usage is not None and not isinstance(memory_usage, ResourceUsage):
            logger.error("memory collector returned an invalid result")
            memory_usage = None

        storage_usage: ResourceUsage | None = None
        try:
            storage_usage = get_storage_usage()
        except (OSError, psutil.Error):
            logger.exception("Unable to collect storage usage")
        if storage_usage is not None and not isinstance(
            storage_usage,
            ResourceUsage,
        ):
            logger.error("storage collector returned an invalid result")
            storage_usage = None

        network_rates: NetworkRates | None = None
        network_error: str | None = None
        try:
            network_rates = self._network_monitor.sample()
        except (OSError, psutil.Error) as error:
            network_error = str(error)
            logger.exception("Unable to collect network usage")
        if network_rates is not None and not isinstance(network_rates, NetworkRates):
            network_error = "network collector returned an invalid result"
            logger.error(network_error)
            network_rates = None

        uptime_seconds: float | None = None
        try:
            uptime_seconds = get_system_uptime_seconds()
        except (OSError, psutil.Error, ValueError):
            logger.exception("Unable to collect system uptime")

        self.finished.emit(
            _MetricsSample(
                cpu_usage,
                memory_usage,
                storage_usage,
                network_rates,
                network_error,
                uptime_seconds,
            )
        )


class _TemperatureLoadWorker(QObject):
    finished = Signal(tuple)
    unavailable = Signal(str)
    failed = Signal(str)

    @Slot()
    def sample(self) -> None:
        try:
            readings = get_temperature_readings()
        except TemperatureMonitoringUnavailable as error:
            self.unavailable.emit(str(error))
        except (OSError, psutil.Error) as error:
            self.failed.emit(str(error))
        else:
            self.finished.emit(readings)


class Dashboard(QMainWindow):
    """Top-level window for the PulseMonitor desktop application."""

    _COLLAPSED_SIDEBAR_WIDTH = 60
    _EXPANDED_SIDEBAR_WIDTH = 184
    _PROCESS_PAGE_INDEX = 2
    _metrics_refresh_requested = Signal()
    _temperature_refresh_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PulseMonitor")
        self.setMinimumSize(800, 600)
        self.resize(1040, 720)
        self._monitoring_paused = False
        self._quit_requested = False
        self._shutdown_complete = False
        logo_path = Path(__file__).resolve().parents[2] / "PulseMonitor.png"
        self._logo_pixmap = QPixmap(str(logo_path))
        if self._logo_pixmap.isNull():
            logger.warning("Unable to load application logo from %s", logo_path)
        else:
            self.setWindowIcon(QIcon(self._logo_pixmap))
        self._notification_service = DesktopNotificationService(
            self,
            QIcon(self._logo_pixmap),
            self._show_from_tray,
            self._toggle_monitoring,
            self._quit_from_tray,
        )
        self._threshold_notifications = ThresholdNotificationMonitor(
            self._notification_service.notify
        )
        self._settings = settings if settings is not None else SettingsService()
        self._temperature_unit: TemperatureUnit = self._settings.temperature_unit()
        self._last_temperature_readings: tuple[TemperatureReading, ...] = ()
        self._overheat_alert_threshold_c = (
            self._settings.overheating_alert_threshold_celsius()
        )
        self._metrics_loading = False
        self._metrics_thread = QThread(self)
        self._metrics_worker = _MetricsLoadWorker()
        self._metrics_worker.moveToThread(self._metrics_thread)
        self._metrics_thread.started.connect(self._metrics_worker.prime_cpu)
        self._metrics_refresh_requested.connect(
            self._metrics_worker.sample,
            Qt.ConnectionType.QueuedConnection,
        )
        self._metrics_worker.finished.connect(
            self._update_metrics,
            Qt.ConnectionType.QueuedConnection,
        )
        self._metrics_thread.finished.connect(self._metrics_worker.deleteLater)
        self._temperature_loading = False
        self._temperature_thread = QThread(self)
        self._temperature_worker = _TemperatureLoadWorker()
        self._temperature_worker.moveToThread(self._temperature_thread)
        self._temperature_refresh_requested.connect(
            self._temperature_worker.sample,
            Qt.ConnectionType.QueuedConnection,
        )
        self._temperature_worker.finished.connect(
            self._update_temperature_metric,
            Qt.ConnectionType.QueuedConnection,
        )
        self._temperature_worker.unavailable.connect(
            self._temperature_unavailable,
            Qt.ConnectionType.QueuedConnection,
        )
        self._temperature_worker.failed.connect(
            self._temperature_failed,
            Qt.ConnectionType.QueuedConnection,
        )
        self._temperature_thread.finished.connect(
            self._temperature_worker.deleteLater
        )

        self._metric_values: dict[str, QLabel] = {}
        self._metric_states: dict[str, QLabel] = {}
        self._metric_details: dict[str, QLabel] = {}
        self._metric_cards: dict[str, _MetricCard] = {}
        self._graphs: dict[str, LiveGraph] = {}
        self._graph_default_series: dict[str, tuple[GraphSeries, ...]] = {}
        self._graph_positions: dict[str, tuple[int, int]] = {}
        self._graphs_layout: QGridLayout | None = None
        self._fullscreen_graph_page: QWidget | None = None
        self._fullscreen_graph_key: str | None = None
        self._fullscreen_graph_source: QWidget | None = None
        self._fullscreen_escape_shortcut: QShortcut | None = None
        self._graph_zoom_preview: QLabel | None = None
        self._graph_zoom_animation: QPropertyAnimation | None = None
        self._graph_zoom_graph: LiveGraph | None = None
        try:
            self._cpu_model = get_cpu_model() or "Processor model unavailable"
        except OSError:
            logger.exception("Unable to read processor model")
            self._cpu_model = "Processor model unavailable"
        self._gpu_monitor = GpuMonitor(self)
        self._gpu_monitor_started = False

        root = QWidget()
        root.setObjectName("dashboardRoot")
        self._root_widget = root
        selected_theme = self._settings.theme()
        selected_custom_colors = (
            self._settings.custom_theme_colors()
            if selected_theme == "custom"
            else None
        )
        root.setStyleSheet(stylesheet_for(selected_theme, selected_custom_colors))
        navigation_colors = theme_colors(
            selected_theme,
            selected_custom_colors,
        )
        self._theme_accent = navigation_colors.accent
        self._navigation_selected_icon_color = (
            contrast_text_color(navigation_colors.nav_active_background)
            if selected_theme == "custom"
            else navigation_colors.accent
        )

        layout = QVBoxLayout(root)
        layout.setContentsMargins(40, 24, 40, 28)
        layout.setSpacing(0)
        layout.addLayout(self._create_header())
        layout.addSpacing(18)

        navigation_layout = QHBoxLayout()
        navigation_layout.setSpacing(14)
        self._sidebar = QFrame()
        self._sidebar.setObjectName("navigationSidebar")
        self._sidebar.setFixedWidth(self._COLLAPSED_SIDEBAR_WIDTH)
        sidebar_layout = QVBoxLayout(self._sidebar)
        sidebar_layout.setContentsMargins(8, 10, 8, 10)
        sidebar_layout.setSpacing(6)

        self._menu_button = QToolButton(self._sidebar)
        self._menu_button.setObjectName("menuButton")
        self._menu_button.setIcon(_navigation_icon("menu", self._theme_accent))
        self._menu_button.setIconSize(QSize(22, 22))
        self._menu_button.setMinimumSize(44, 44)
        self._menu_button.setToolTip("Expand navigation")
        self._menu_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._menu_button.clicked.connect(self._toggle_sidebar)
        sidebar_layout.addWidget(self._menu_button, 0, Qt.AlignmentFlag.AlignLeft)
        sidebar_layout.addSpacing(8)

        self._navigation_buttons: list[QToolButton] = []
        self._navigation_icon_names: list[str] = []
        self._sidebar_expanded = False
        self._sidebar_animation = QVariantAnimation(self)
        self._sidebar_animation.setDuration(260)
        self._sidebar_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._sidebar_animation.valueChanged.connect(self._set_sidebar_width)

        navigation_items = (
            ("Usage", "usage"),
            ("Graphs", "graphs"),
            ("Processes", "processes"),
            ("Temps", "temperature"),
        )
        for index, (label, icon_name) in enumerate(navigation_items):
            button = QToolButton(self._sidebar)
            button.setObjectName("navigationButton")
            button.setIcon(_navigation_icon(icon_name, self._theme_accent))
            button.setIconSize(QSize(22, 22))
            button.setToolButtonStyle(
                Qt.ToolButtonStyle.ToolButtonIconOnly
            )
            button.setToolTip(label)
            button.setCheckable(True)
            button.setAutoRaise(True)
            button.setMinimumHeight(44)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.released.connect(lambda page=index: self._select_page(page))
            self._navigation_buttons.append(button)
            self._navigation_icon_names.append(icon_name)
            sidebar_layout.addWidget(button)

        sidebar_layout.addStretch(1)
        self._set_sidebar_width(self._sidebar.width())

        self._page_stack = QStackedWidget()
        self._page_stack.setObjectName("dashboardPages")
        self._page_stack.addWidget(
            SmoothScrollArea(self._create_overview_page())
        )
        self._page_stack.addWidget(
            SmoothScrollArea(self._create_graphs_page())
        )
        self._process_page = ProcessManagerPage(
            ProcessMonitor(),
            self._notification_service.notify,
            self._settings.process_cpu_alert_threshold_percent(),
            self._settings.process_memory_alert_threshold_percent(),
        )
        self._page_stack.addWidget(self._process_page)
        temperature_page, self._temperature_status, self._temperature_table = (
            self._create_temperature_page()
        )
        self._page_stack.addWidget(temperature_page)
        self._transition_widget: QWidget | None = None
        self._page_transition = QPropertyAnimation(self)
        self._page_transition.setPropertyName(b"opacity")
        self._page_transition.setDuration(180)
        self._page_transition.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._page_transition.finished.connect(self._finish_page_transition)
        self._select_page(0)

        divider = QFrame()
        divider.setObjectName("navigationDivider")
        divider.setFrameShape(QFrame.Shape.VLine)
        divider.setLineWidth(1)
        navigation_layout.addWidget(self._sidebar)
        navigation_layout.addWidget(divider)
        navigation_layout.addWidget(self._page_stack, 1)
        layout.addLayout(navigation_layout, 1)

        self._root_stack = QStackedWidget()
        self._root_stack.addWidget(root)
        self.setCentralWidget(self._root_stack)
        geometry = self._settings.window_geometry()
        if geometry is not None and not self.restoreGeometry(geometry):
            logger.warning("Unable to restore saved window geometry")
            try:
                self._settings.set_window_geometry(QByteArray())
            except OSError:
                logger.exception("Unable to clear invalid saved window geometry")

        self._timer = QTimer(self)
        self._timer.setInterval(self._settings.refresh_interval_ms())
        self._timer.timeout.connect(self._refresh_metrics)
        self._timer.start()
        self._process_timer = QTimer(self)
        self._process_timer.setInterval(
            self._settings.process_refresh_interval_ms()
        )
        self._process_timer.timeout.connect(self._refresh_processes)
        self._process_timer.start()
        self._gpu_monitor.sample_updated.connect(self._update_gpu_sample)
        self._gpu_monitor.status_changed.connect(self._update_gpu_status)
        self._refresh_metrics()

    def _toggle_sidebar(self) -> None:
        self._sidebar_expanded = not self._sidebar_expanded
        self._menu_button.setToolTip(
            "Collapse navigation" if self._sidebar_expanded else "Expand navigation"
        )
        self._sidebar_animation.stop()
        self._sidebar_animation.setStartValue(self._sidebar.width())
        self._sidebar_animation.setEndValue(
            self._EXPANDED_SIDEBAR_WIDTH
            if self._sidebar_expanded
            else self._COLLAPSED_SIDEBAR_WIDTH
        )
        self._sidebar_animation.start()

    def _set_sidebar_width(self, width: object) -> None:
        current_width = int(width)
        self._sidebar.setFixedWidth(current_width)
        show_labels = current_width >= (
            self._COLLAPSED_SIDEBAR_WIDTH + self._EXPANDED_SIDEBAR_WIDTH
        ) // 2
        for button, label in zip(
            self._navigation_buttons,
            ("Usage", "Graphs", "Processes", "Temps"),
        ):
            button_width = (
                max(44, current_width - 16) if show_labels else 44
            )
            button.setFixedSize(button_width, 44)
            button.setText(label if show_labels else "")
            button.setToolButtonStyle(
                Qt.ToolButtonStyle.ToolButtonTextBesideIcon
                if show_labels
                else Qt.ToolButtonStyle.ToolButtonIconOnly
            )
            button.setToolTip("" if show_labels else label)
        self._menu_button.setFixedSize(
            max(44, current_width - 16) if show_labels else 44,
            44,
        )

    def _select_page(self, index: int) -> None:
        for page_index, button in enumerate(self._navigation_buttons):
            selected = page_index == index
            button.setChecked(selected)
            icon_color = (
                self._navigation_selected_icon_color
                if selected
                else self._theme_accent
            )
            button.setIcon(
                _navigation_icon(self._navigation_icon_names[page_index], icon_color)
            )
        if index == self._page_stack.currentIndex():
            return

        if self._transition_widget is not None:
            self._page_transition.stop()
            self._finish_page_transition()

        self._page_stack.setCurrentIndex(index)
        if index == self._PROCESS_PAGE_INDEX:
            self._process_page.refresh()
        page = self._page_stack.widget(index)
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        self._transition_widget = page
        self._page_transition.setTargetObject(effect)
        self._page_transition.setStartValue(0.0)
        self._page_transition.setEndValue(1.0)
        self._page_transition.start()

    def _finish_page_transition(self) -> None:
        if self._transition_widget is None:
            return
        self._transition_widget.setGraphicsEffect(None)
        self._transition_widget = None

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
        metrics.setObjectName("overviewMetricGrid")
        metrics.setSpacing(16)
        metric_names = (
            ("cpu", "CPU"),
            ("memory", "Memory"),
            ("storage", "Storage"),
            ("network", "Network"),
            ("gpu", "GPU"),
            ("temperature", "Temperature"),
        )
        for index, (key, name) in enumerate(metric_names):
            card = self._create_metric_card(key, name)
            card.clicked.connect(
                lambda metric_key=key, clicked_card=card: (
                    self._show_graph_fullscreen(metric_key, clicked_card)
                )
            )
            metrics.addWidget(
                card,
                index // 3,
                index % 3,
            )
        for column in range(3):
            metrics.setColumnStretch(column, 1)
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
            (
                "temperature",
                "Hottest detected temperature",
                (GraphSeries("Temperature", "#d18b27"),),
                120.0 if self._temperature_unit == "celsius" else 248.0,
                unit_symbol(self._temperature_unit),
            ),
        )
        custom_colors = (
            self._settings.custom_theme_colors()
            if self._settings.theme() == "custom"
            else None
        )
        graphs = QGridLayout()
        graphs.setSpacing(16)
        self._graphs_layout = graphs
        for index, (key, title_text, series, maximum, unit) in enumerate(
            graph_definitions
        ):
            self._graph_positions[key] = (index // 3, index % 3)
            self._graph_default_series[key] = series
            graph = LiveGraph(
                title_text,
                self._series_for_theme(key, series, custom_colors),
                maximum=maximum,
                unit=unit,
            )
            self._graphs[key] = graph
            graph.clicked.connect(
                lambda graph_key=key, clicked_graph=graph: (
                    self._show_graph_fullscreen(graph_key, clicked_graph)
                )
            )
            graphs.addWidget(graph, index // 3, index % 3)
        graphs.setRowStretch(0, 1)
        graphs.setRowStretch(1, 1)
        graphs.setColumnStretch(0, 1)
        graphs.setColumnStretch(1, 1)
        graphs.setColumnStretch(2, 1)
        layout.addLayout(graphs, 1)
        return page

    def _show_graph_fullscreen(self, key: str, source: QWidget) -> None:
        if (
            self._fullscreen_graph_page is not None
            and self._fullscreen_graph_key == key
        ):
            return
        if self._fullscreen_graph_page is not None:
            self._restore_fullscreen_graph(
                self._fullscreen_graph_key,
                animate=False,
            )
        else:
            self._stop_graph_zoom()

        graph = self._graphs[key]
        graphs_layout = self._graphs_layout
        if graphs_layout is None:
            raise RuntimeError("The live graph layout has not been initialized")
        source_geometry = QRect(
            source.mapToGlobal(QPoint(0, 0)),
            source.size(),
        )
        source_snapshot = source.grab()
        graphs_layout.removeWidget(graph)

        page = QWidget()
        page.setObjectName("fullscreenGraphPage")
        page.setStyleSheet(self._root_widget.styleSheet())

        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(28, 24, 28, 24)
        page_layout.setSpacing(16)
        header = QHBoxLayout()
        header.addStretch(1)
        back_button = QPushButton("Back to dashboard", page)
        back_button.setObjectName("fullscreenBackButton")
        back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        back_button.clicked.connect(
            lambda: self._restore_fullscreen_graph(key)
        )
        header.addWidget(back_button)
        page_layout.addLayout(header)

        graph.setParent(page)
        page_layout.addWidget(graph, 1)

        self._fullscreen_graph_page = page
        self._fullscreen_graph_key = key
        self._fullscreen_graph_source = source
        self._root_stack.addWidget(page)
        self._root_stack.setCurrentWidget(page)
        graph.show()
        page_layout.activate()
        target_geometry = graph.geometry()
        graph.hide()

        start_geometry = QRect(
            page.mapFromGlobal(source_geometry.topLeft()),
            source_geometry.size(),
        )
        self._start_graph_zoom(
            graph,
            page,
            source_snapshot,
            start_geometry,
            target_geometry,
        )
        self._fullscreen_escape_shortcut = QShortcut(
            QKeySequence(Qt.Key.Key_Escape),
            page,
        )
        self._fullscreen_escape_shortcut.setContext(
            Qt.ShortcutContext.WindowShortcut
        )
        self._fullscreen_escape_shortcut.activated.connect(
            lambda: self._restore_fullscreen_graph(key)
        )

    def _start_graph_zoom(
        self,
        graph: LiveGraph,
        parent: QWidget,
        snapshot: QPixmap,
        start_geometry: QRect,
        end_geometry: QRect,
    ) -> None:
        preview = QLabel(parent)
        preview.setObjectName("graphZoomPreview")
        preview.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        preview.setPixmap(snapshot)
        preview.setScaledContents(True)
        preview.setGeometry(start_geometry)
        preview.show()
        preview.raise_()
        self._graph_zoom_preview = preview

        animation = QPropertyAnimation(preview, b"geometry", self)
        animation.setDuration(320)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.setStartValue(start_geometry)
        animation.setEndValue(end_geometry)
        animation.finished.connect(
            lambda: self._finish_graph_zoom(graph, preview, animation)
        )
        self._graph_zoom_animation = animation
        self._graph_zoom_graph = graph
        animation.start()

    def _restore_fullscreen_graph(
        self,
        key: str | None,
        *,
        animate: bool = True,
    ) -> None:
        if key is None:
            return
        graph = self._graphs[key]
        self._stop_graph_zoom()
        page = self._fullscreen_graph_page
        if page is None:
            return
        source = self._fullscreen_graph_source
        animate_zoom_out = (
            animate and not self._shutdown_complete and source is not None
        )
        fullscreen_geometry: QRect | None = None
        graph_snapshot: QPixmap | None = None
        if animate_zoom_out:
            fullscreen_geometry = QRect(
                graph.mapToGlobal(QPoint(0, 0)),
                graph.size(),
            )
            graph_snapshot = graph.grab()

        if page is not None and page.layout() is not None:
            page.layout().removeWidget(graph)

        graphs_layout = self._graphs_layout
        if graphs_layout is None:
            raise RuntimeError("The live graph layout has not been initialized")
        graphs_layout.addWidget(graph, *self._graph_positions[key])

        self._root_stack.setCurrentWidget(self._root_widget)
        graph.show()
        graphs_layout.activate()
        self._root_stack.removeWidget(page)
        page.deleteLater()
        self._fullscreen_graph_page = None
        self._fullscreen_graph_key = None
        self._fullscreen_graph_source = None
        self._fullscreen_escape_shortcut = None
        if (
            animate_zoom_out
            and source is not None
            and fullscreen_geometry is not None
            and graph_snapshot is not None
        ):
            source_geometry = QRect(
                source.mapToGlobal(QPoint(0, 0)),
                source.size(),
            )
            start_geometry = QRect(
                self._root_stack.mapFromGlobal(fullscreen_geometry.topLeft()),
                fullscreen_geometry.size(),
            )
            end_geometry = QRect(
                self._root_stack.mapFromGlobal(source_geometry.topLeft()),
                source_geometry.size(),
            )
            self._start_graph_zoom(
                graph,
                self._root_stack,
                graph_snapshot,
                start_geometry,
                end_geometry,
            )

    def _stop_graph_zoom(self) -> None:
        animation = self._graph_zoom_animation
        preview = self._graph_zoom_preview
        graph = self._graph_zoom_graph
        if animation is None or preview is None or graph is None:
            return
        animation.stop()
        self._finish_graph_zoom(graph, preview, animation)

    def _finish_graph_zoom(
        self,
        graph: LiveGraph,
        preview: QLabel,
        animation: QPropertyAnimation,
    ) -> None:
        if self._graph_zoom_preview is not preview:
            return
        self._graph_zoom_preview = None
        self._graph_zoom_animation = None
        self._graph_zoom_graph = None
        graph.show()
        preview.hide()
        preview.deleteLater()
        animation.deleteLater()

    @staticmethod
    def _series_for_theme(
        key: str,
        series: tuple[GraphSeries, ...],
        custom_colors: dict[str, str] | None,
    ) -> tuple[GraphSeries, ...]:
        if custom_colors is None:
            return series
        color_keys = _GRAPH_COLOR_SETTINGS[key]
        if len(color_keys) != len(series):
            raise ValueError(f"Invalid graph color configuration for {key}")
        return tuple(
            GraphSeries(item.label, custom_colors[color_key])
            for item, color_key in zip(series, color_keys, strict=True)
        )

    def _create_temperature_page(
        self,
    ) -> tuple[QWidget, QLabel, SmoothScrollTable]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(0)

        title = QLabel("Temperature sensors")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "All temperature readings exposed by your system hardware."
        )
        subtitle.setObjectName("pageSubtitle")
        status = QLabel("Checking available sensors...")
        status.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addSpacing(6)
        layout.addWidget(subtitle)
        layout.addSpacing(12)
        layout.addWidget(status)
        layout.addSpacing(12)

        table = SmoothScrollTable(0, 3)
        table.setObjectName("temperatureTable")
        table.setHorizontalHeaderLabels(("Sensor", "Reading", "Temperature"))
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(table, 1)
        return page, status, table

    def _create_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(12)

        mark = QLabel()
        mark.setObjectName("brandMark")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(40, 40)
        if self._logo_pixmap.isNull():
            mark.setText("P")
        else:
            mark.setPixmap(
                self._logo_pixmap.scaled(
                    mark.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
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

        settings_button = QPushButton("Preferences")
        settings_button.setObjectName("settingsButton")
        settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_button.clicked.connect(self._open_settings)
        export_button = QPushButton("Export statistics")
        export_button.setObjectName("exportStatisticsButton")
        export_button.setCursor(Qt.CursorShape.PointingHandCursor)
        export_button.clicked.connect(self._export_statistics)
        header.addWidget(export_button)
        header.addWidget(settings_button)
        return header

    def _create_metric_card(self, key: str, name: str) -> _MetricCard:
        card = _MetricCard(self._theme_accent)
        card.setObjectName("metricCard")
        card.setProperty("metricKey", key)
        card.setMinimumHeight(176)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._metric_cards[key] = card

        content = QVBoxLayout(card)
        content.setContentsMargins(20, 18, 20, 18)
        content.setSpacing(0)

        heading = QLabel(name)
        heading.setObjectName("metricName")
        heading.setProperty("metricKey", key)
        if key == "network":
            initial_value = "↓ --"
        elif key == "gpu":
            initial_value = "N/A"
        elif key == "temperature":
            initial_value = "N/A"
        else:
            initial_value = "..."
        value = QLabel(initial_value)
        value.setObjectName(
            "networkMetricValue" if key == "network" else "metricValue"
        )
        value.setProperty("metricKey", key)
        value.setMinimumWidth(0)
        value.setWordWrap(key == "network")
        if key == "gpu":
            state_text = self._gpu_monitor.model or "GPU model unavailable"
        elif key == "temperature":
            state_text = "Checking sensors..."
        elif key == "network":
            state_text = "↑ Waiting for sample"
        else:
            state_text = "Sampling..."
        state = QLabel(state_text)
        state.setObjectName("metricState")
        state.setProperty("metricKey", key)
        state.setMinimumWidth(0)
        state.setWordWrap(True)
        if key == "cpu":
            state.setMinimumHeight(34)
            state.setToolTip(self._cpu_model)
        if key == "network":
            value.setToolTip("Download speed")
            state.setToolTip("Upload speed")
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
        elif key == "temperature":
            detail = QLabel("Reading available hardware sensors")
            detail.setObjectName("metricDetail")
            detail.setWordWrap(True)
            self._metric_details[key] = detail
            content.addWidget(detail)
        return card

    def _create_status_card(self) -> QFrame:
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

        divider = QFrame()
        divider.setObjectName("statusDivider")
        divider.setFrameShape(QFrame.Shape.VLine)
        content.addWidget(divider)

        uptime = QVBoxLayout()
        uptime.setSpacing(4)
        uptime_label = QLabel("SYSTEM UPTIME")
        uptime_label.setObjectName("uptimeLabel")
        self._system_uptime_value = QLabel("Measuring…")
        self._system_uptime_value.setObjectName("uptimeValue")
        uptime.addWidget(uptime_label)
        uptime.addWidget(self._system_uptime_value)
        content.addLayout(uptime)
        return card

    def _refresh_metrics(self) -> None:
        if self._monitoring_paused:
            return
        if not self._metrics_loading:
            self._metrics_loading = True
            if not self._metrics_thread.isRunning():
                self._metrics_thread.start()
            self._metrics_refresh_requested.emit()
        self._refresh_temperature_metric()

    @Slot(object)
    def _update_metrics(self, sample: _MetricsSample) -> None:
        self._metrics_loading = False
        if self._monitoring_paused:
            return

        self._system_uptime_value.setText(
            "Unavailable"
            if sample.uptime_seconds is None
            else format_system_uptime(sample.uptime_seconds)
        )

        if sample.cpu_usage is None:
            self._set_unavailable("cpu")
        else:
            cpu_usage = sample.cpu_usage
            self._metric_values["cpu"].setText(f"{cpu_usage:.0f}%")
            self._metric_states["cpu"].setText(self._cpu_model)
            self._graphs["cpu"].add_sample((cpu_usage,))
            self._threshold_notifications.observe(
                "cpu",
                cpu_usage,
                90.0,
                "High CPU usage",
                f"CPU usage is {cpu_usage:.1f}% (90% threshold).",
            )

        if sample.memory_usage is None:
            self._set_unavailable("memory")
        else:
            memory_usage = sample.memory_usage
            self._display_resource_metric("memory", memory_usage)
            self._graphs["memory"].add_sample((memory_usage.percent,))
            self._threshold_notifications.observe(
                "memory",
                memory_usage.percent,
                90.0,
                "High memory usage",
                f"Memory usage is {memory_usage.percent:.1f}% (90% threshold).",
            )

        if sample.storage_usage is None:
            self._set_unavailable("storage")
        else:
            storage_usage = sample.storage_usage
            self._display_resource_metric("storage", storage_usage)
            self._graphs["storage"].add_sample((storage_usage.percent,))
            self._threshold_notifications.observe(
                "storage",
                storage_usage.percent,
                90.0,
                "High disk usage",
                f"Disk usage is {storage_usage.percent:.1f}% (90% threshold).",
            )

        if sample.network_error is not None:
            self._set_unavailable("network")
        elif sample.network_rates is None:
            self._metric_values["network"].setText("↓ --")
            self._metric_states["network"].setText("↑ Waiting for sample")
        else:
            rates = sample.network_rates
            self._metric_values["network"].setText(
                f"↓ {self._format_rate(rates.download_bytes_per_second)}"
            )
            self._metric_states["network"].setText(
                f"↑ {self._format_rate(rates.upload_bytes_per_second)}"
            )
            self._graphs["network"].add_sample(
                (
                    rates.download_bytes_per_second / 1024,
                    rates.upload_bytes_per_second / 1024,
                )
            )

    def _refresh_processes(self) -> None:
        if not self._monitoring_paused:
            self._process_page.refresh()

    def _update_gpu_sample(self, sample: GpuSample) -> None:
        if self._monitoring_paused:
            return
        self._metric_values["gpu"].setText(
            f"{sample.peak_engine_usage_percent:.0f}%"
        )
        self._process_page.update_gpu_usage(
            dict(sample.process_usage_percent_by_pid)
        )
        if sample.shared_memory_used_bytes is None:
            memory_status = "Shared RAM · VRAM unavailable"
        else:
            memory_status = (
                f"Shared RAM: {self._format_gib(sample.shared_memory_used_bytes)} GiB"
            )
        self._metric_details["gpu"].setText(memory_status)
        self._graphs["gpu"].add_sample((sample.peak_engine_usage_percent,))

    def _update_gpu_status(self, status: str) -> None:
        self._metric_details["gpu"].setText(status)

    def _refresh_temperature_metric(self) -> None:
        if self._monitoring_paused or self._temperature_loading:
            return
        self._temperature_loading = True
        if not self._temperature_thread.isRunning():
            self._temperature_thread.start()
        self._temperature_refresh_requested.emit()

    @Slot(tuple)
    def _update_temperature_metric(
        self,
        readings: tuple[TemperatureReading, ...],
    ) -> None:
        self._temperature_loading = False
        if self._monitoring_paused:
            return
        self._last_temperature_readings = readings
        self._render_temperature_readings(readings, record_sample=True)

    def _render_temperature_readings(
        self,
        readings: tuple[TemperatureReading, ...],
        *,
        record_sample: bool,
    ) -> None:
        self._update_temperature_table(readings)
        if not readings:
            self._metric_values["temperature"].setText("N/A")
            self._metric_states["temperature"].setText("No sensors detected")
            self._metric_details["temperature"].setText(
                "No readable temperature sensors were found"
            )
            self._temperature_status.setText(
                "No readable temperature sensors were found"
            )
            return

        hottest = max(readings, key=lambda reading: reading.temperature_celsius)
        displayed_temperature = from_celsius(
            hottest.temperature_celsius,
            self._temperature_unit,
        )
        symbol = unit_symbol(self._temperature_unit)
        self._metric_values["temperature"].setText(
            f"{displayed_temperature:.1f}{symbol}"
        )
        self._metric_states["temperature"].setText(
            f"Hottest of {len(readings)} sensors"
        )
        self._metric_details["temperature"].setText(
            f"{hottest.sensor_name} · {hottest.label}"
        )
        self._temperature_status.setText(
            f"{len(readings)} temperature readings detected"
        )
        if record_sample:
            self._graphs["temperature"].add_sample((displayed_temperature,))
            displayed_threshold = from_celsius(
                self._overheat_alert_threshold_c,
                self._temperature_unit,
            )
            self._threshold_notifications.observe(
                "temperature",
                hottest.temperature_celsius,
                self._overheat_alert_threshold_c,
                "High temperature",
                (
                    f"{hottest.sensor_name} is {displayed_temperature:.1f}{symbol} "
                    f"({displayed_threshold:.0f}{symbol} threshold)."
                ),
            )

    def _set_temperature_unit(self, unit: TemperatureUnit) -> None:
        if unit == self._temperature_unit:
            return
        if unit == "fahrenheit":
            transform = celsius_to_fahrenheit
            maximum = 248.0
        else:
            transform = fahrenheit_to_celsius
            maximum = 120.0
        self._graphs["temperature"].transform_samples(
            transform,
            maximum=maximum,
            unit=unit_symbol(unit),
        )
        self._temperature_unit = unit
        self._render_temperature_readings(
            self._last_temperature_readings,
            record_sample=False,
        )

    @Slot(str)
    def _temperature_unavailable(self, message: str) -> None:
        self._temperature_loading = False
        self._last_temperature_readings = ()
        self._metric_values["temperature"].setText("N/A")
        self._metric_states["temperature"].setText("Unsupported")
        self._metric_details["temperature"].setText(message)
        self._temperature_status.setText(message)
        self._temperature_table.setRowCount(0)

    @Slot(str)
    def _temperature_failed(self, message: str) -> None:
        self._temperature_loading = False
        self._last_temperature_readings = ()
        logger.error("Unable to collect temperature readings: %s", message)
        self._set_unavailable("temperature")
        self._metric_details["temperature"].setText(
            "Unable to read temperature sensors"
        )
        self._temperature_status.setText("Unable to read temperature sensors")
        self._temperature_table.setRowCount(0)

    def _update_temperature_table(
        self,
        readings: tuple[TemperatureReading, ...],
    ) -> None:
        self._temperature_table.setRowCount(len(readings))
        for row, reading in enumerate(readings):
            values = (
                reading.sensor_name,
                reading.label,
                (
                    f"{from_celsius(reading.temperature_celsius, self._temperature_unit):.1f}"
                    f"{unit_symbol(self._temperature_unit)}"
                ),
            )
            for column, value in enumerate(values):
                item = self._temperature_table.item(row, column)
                if item is None:
                    item = QTableWidgetItem()
                    self._temperature_table.setItem(row, column, item)
                if item.text() != value:
                    item.setText(value)

    def _display_resource_metric(
        self,
        key: str,
        usage: ResourceUsage,
    ) -> None:
        self._metric_values[key].setText(f"{usage.percent:.0f}%")
        self._metric_states[key].setText(
            f"{self._format_gib(usage.used_bytes)} / "
            f"{self._format_gib(usage.total_bytes)} GiB"
        )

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

    def _export_statistics(self) -> None:
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export statistics",
            "PulseMonitor-statistics.csv",
            "CSV files (*.csv)",
        )
        if not file_path:
            return

        samples = tuple(
            sample
            for graph in self._graphs.values()
            for sample in graph.export_samples()
        )
        if not samples:
            QMessageBox.information(
                self,
                "No statistics available",
                "Statistics will be available after the dashboard collects samples.",
            )
            return

        try:
            exported_count = export_statistics_csv(file_path, samples)
        except OSError as error:
            logger.exception("Unable to export statistics")
            QMessageBox.critical(
                self,
                "Could not export statistics",
                str(error),
            )
            return

        QMessageBox.information(
            self,
            "Export complete",
            f"Exported {exported_count} data points to {file_path}.",
        )

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._timer.setInterval(self._settings.refresh_interval_ms())
            self._process_timer.setInterval(
                self._settings.process_refresh_interval_ms()
            )
            self._process_page.set_alert_thresholds(
                self._settings.process_cpu_alert_threshold_percent(),
                self._settings.process_memory_alert_threshold_percent(),
            )
            self._overheat_alert_threshold_c = (
                self._settings.overheating_alert_threshold_celsius()
            )
            self._set_temperature_unit(self._settings.temperature_unit())
            theme = self._settings.theme()
            custom_colors = (
                self._settings.custom_theme_colors()
                if theme == "custom"
                else None
            )
            self._root_widget.setStyleSheet(stylesheet_for(theme, custom_colors))
            colors = theme_colors(theme, custom_colors)
            accent = colors.accent
            self._theme_accent = accent
            self._navigation_selected_icon_color = (
                contrast_text_color(colors.nav_active_background)
                if theme == "custom"
                else accent
            )
            self._menu_button.setIcon(_navigation_icon("menu", accent))
            for card in self._metric_cards.values():
                card.set_highlight_color(accent)
            for button, icon_name in zip(
                self._navigation_buttons,
                self._navigation_icon_names,
            ):
                icon_color = (
                    self._navigation_selected_icon_color
                    if button.isChecked()
                    else accent
                )
                button.setIcon(_navigation_icon(icon_name, icon_color))
            for key, graph in self._graphs.items():
                default_series = self._graph_default_series[key]
                themed_series = self._series_for_theme(
                    key,
                    default_series,
                    custom_colors,
                )
                graph.set_series_colors(
                    tuple(series.color for series in themed_series)
                )

    def _show_from_tray(self) -> None:
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def _toggle_monitoring(self) -> None:
        self._monitoring_paused = not self._monitoring_paused
        self._process_page.set_monitoring_enabled(not self._monitoring_paused)
        if self._monitoring_paused:
            self._timer.stop()
            self._process_timer.stop()
            self._gpu_monitor.stop()
        else:
            self._timer.start()
            self._process_timer.start()
            self._refresh_metrics()
            self._refresh_processes()
            self._gpu_monitor_started = True
            self._gpu_monitor.start()
        self._notification_service.set_monitoring_paused(
            self._monitoring_paused
        )

    def _quit_from_tray(self) -> None:
        self._quit_requested = True
        self.close()
        QApplication.quit()

    def showEvent(self, event: QShowEvent) -> None:
        if not self._gpu_monitor_started and not self._monitoring_paused:
            self._gpu_monitor_started = True
            self._gpu_monitor.start()
        super().showEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._notification_service.tray_available and not self._quit_requested:
            self.hide()
            event.ignore()
            return

        self._shutdown()
        super().closeEvent(event)

    def _shutdown(self) -> None:
        if self._shutdown_complete:
            return
        self._shutdown_complete = True
        if self._fullscreen_graph_page is not None:
            self._restore_fullscreen_graph(
                self._fullscreen_graph_key,
                animate=False,
            )
        else:
            self._stop_graph_zoom()
        self._timer.stop()
        self._process_timer.stop()
        if self._metrics_thread.isRunning():
            self._metrics_thread.quit()
            self._metrics_thread.wait()
        if self._temperature_thread.isRunning():
            self._temperature_thread.quit()
            self._temperature_thread.wait()
        self._process_page.shutdown()
        self._gpu_monitor.stop()
        self._notification_service.hide()
        try:
            self._settings.set_window_geometry(self.saveGeometry())
        except OSError:
            logger.exception("Unable to save the dashboard window geometry")


def _navigation_icon(name: str, color: str) -> QIcon:
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    pen = QPen(
        QColor(color),
        2,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)

    if name == "menu":
        for y in (6, 12, 18):
            painter.drawLine(4, y, 20, y)
    elif name == "usage":
        for x, height in ((4, 7), (10, 12), (16, 17)):
            painter.drawRoundedRect(x, 20 - height, 4, height, 1, 1)
    elif name == "graphs":
        painter.drawLine(4, 4, 4, 20)
        painter.drawLine(4, 20, 21, 20)
        graph = QPainterPath()
        graph.moveTo(6, 16)
        graph.lineTo(10, 11)
        graph.lineTo(14, 14)
        graph.lineTo(19, 7)
        painter.drawPath(graph)
    elif name == "processes":
        painter.drawRoundedRect(3, 4, 7, 6, 1, 1)
        painter.drawRoundedRect(14, 4, 7, 6, 1, 1)
        painter.drawRoundedRect(8, 15, 8, 6, 1, 1)
        painter.drawLine(7, 10, 11, 15)
        painter.drawLine(17, 10, 13, 15)
    elif name == "temperature":
        painter.drawRoundedRect(9, 3, 6, 14, 3, 3)
        painter.drawEllipse(6, 13, 12, 12)
        painter.drawLine(12, 6, 12, 18)

    painter.end()
    return QIcon(pixmap)
