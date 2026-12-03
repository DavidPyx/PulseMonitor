"""Process list page with confirmed graceful stop requests."""

import logging
import os
from collections.abc import Callable

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QThread,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.monitoring.processes import (
    ProcessActionError,
    ProcessMonitor,
    ProcessMonitoringError,
    ProcessSnapshot,
)
from src.services.notifications import ThresholdNotificationMonitor
from src.ui.components.smooth_scroll_table import SmoothScrollTableView

logger = logging.getLogger(__name__)

_PROCESS_COLUMNS = ("PID", "Process", "CPU", "Memory", "GPU")
_PROCESS_SORT_COLUMNS = {"cpu": 2, "memory": 3, "gpu": 4}


class _ProcessTableModel(QAbstractTableModel):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._processes: tuple[ProcessSnapshot, ...] = ()
        self._gpu_usage_by_pid: dict[int, float] = {}
        self._gpu_usage_available = False
        self._sort_column = 2
        self._sort_order = Qt.SortOrder.DescendingOrder

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._processes)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(_PROCESS_COLUMNS)

    def data(
        self,
        index: QModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> str | int | float | None:
        if not index.isValid():
            return None
        process = self._processes[index.row()]
        column = index.column()
        if role == Qt.ItemDataRole.UserRole:
            return process.pid
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if column == 0:
            return str(process.pid)
        if column == 1:
            return process.name
        if column == 2:
            return (
                f"{process.cpu_percent:.1f}%"
                if process.cpu_percent is not None
                else "N/A"
            )
        if column == 3:
            return self._format_memory(process.memory_bytes)
        if not self._gpu_usage_available:
            return "N/A"
        return f"{self._gpu_usage_by_pid.get(process.pid, 0.0):.1f}%"

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> str | None:
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
            and 0 <= section < len(_PROCESS_COLUMNS)
        ):
            return _PROCESS_COLUMNS[section]
        if (
            orientation == Qt.Orientation.Horizontal
            and section == 4
            and role == Qt.ItemDataRole.ToolTipRole
        ):
            return "Per-process GPU usage requires supported Intel GPU telemetry."
        return None

    def set_processes(self, processes: tuple[ProcessSnapshot, ...]) -> None:
        self.beginResetModel()
        self._processes = tuple(
            sorted(
                processes,
                key=lambda process: self._sort_key(
                    process,
                    self._sort_column,
                    self._sort_order,
                ),
            )
        )
        self.endResetModel()

    def set_gpu_usage(self, usage_by_pid: dict[int, float]) -> None:
        self._gpu_usage_by_pid = usage_by_pid
        self._gpu_usage_available = True
        if self._sort_column == 4:
            self.sort(self._sort_column, self._sort_order)
        elif self._processes:
            self.dataChanged.emit(
                self.index(0, 4),
                self.index(len(self._processes) - 1, 4),
                [Qt.ItemDataRole.DisplayRole],
            )

    @property
    def gpu_usage_available(self) -> bool:
        return self._gpu_usage_available

    @property
    def sort_column(self) -> int:
        return self._sort_column

    def snapshot_at(self, row: int) -> ProcessSnapshot | None:
        if 0 <= row < len(self._processes):
            return self._processes[row]
        return None

    def sort(
        self,
        column: int,
        order: Qt.SortOrder = Qt.SortOrder.AscendingOrder,
    ) -> None:
        if column not in _PROCESS_SORT_COLUMNS.values():
            return
        self.beginResetModel()
        self._sort_column = column
        self._sort_order = order
        self._processes = tuple(
            sorted(
                self._processes,
                key=lambda process: self._sort_key(process, column, order),
            )
        )
        self.endResetModel()

    def _sort_key(
        self,
        process: ProcessSnapshot,
        column: int,
        order: Qt.SortOrder,
    ) -> tuple[bool, float, int]:
        if column == 2:
            value = process.cpu_percent
        elif column == 3:
            value = process.memory_bytes
        elif self._gpu_usage_available:
            value = self._gpu_usage_by_pid.get(process.pid)
        else:
            value = None

        if value is None:
            return True, 0.0, process.pid
        direction = -1.0 if order == Qt.SortOrder.DescendingOrder else 1.0
        return False, direction * float(value), process.pid

    @staticmethod
    def _format_memory(memory_bytes: int | None) -> str:
        if memory_bytes is None:
            return "N/A"
        return f"{memory_bytes / (1024 * 1024):.1f} MiB"


class _ProcessLoadWorker(QObject):
    finished = Signal(tuple)
    failed = Signal(str)

    def __init__(self, monitor: ProcessMonitor) -> None:
        super().__init__()
        self._monitor = monitor

    @Slot()
    def sample(self) -> None:
        try:
            snapshots = self._monitor.sample()
        except ProcessMonitoringError as error:
            self.failed.emit(str(error))
            return
        self.finished.emit(snapshots)


class ProcessManagerPage(QWidget):
    """Display local processes and request confirmed graceful stops."""

    _refresh_requested = Signal()

    def __init__(
        self,
        monitor: ProcessMonitor,
        notify: Callable[[str, str], None],
        process_cpu_alert_threshold: int = 90,
        process_memory_alert_threshold: int = 10,
    ) -> None:
        super().__init__()
        self._monitor = monitor
        self._notify = notify
        self._processes: tuple[ProcessSnapshot, ...] = ()
        self._process_cpu_alert_threshold = process_cpu_alert_threshold
        self._process_memory_alert_threshold = process_memory_alert_threshold
        self._monitoring_enabled = True
        self._process_threshold_notifications = ThresholdNotificationMonitor(notify)
        self._loading = False
        self._pending_selection: tuple[int, float | None] | None = None
        self._worker_thread = QThread(self)
        self._worker = _ProcessLoadWorker(monitor)
        self._worker.moveToThread(self._worker_thread)
        self._refresh_requested.connect(
            self._worker.sample,
            Qt.ConnectionType.QueuedConnection,
        )
        self._worker.finished.connect(
            self._populate_processes,
            Qt.ConnectionType.QueuedConnection,
        )
        self._worker.failed.connect(
            self._refresh_failed,
            Qt.ConnectionType.QueuedConnection,
        )
        self._worker_thread.finished.connect(self._worker.deleteLater)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(0)

        title = QLabel("Process manager")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Processes running on this device. Ending a process may discard unsaved work."
        )
        subtitle.setObjectName("pageSubtitle")
        self._status = QLabel("Select a process to request a graceful stop.")
        self._status.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addSpacing(6)
        layout.addWidget(subtitle)
        layout.addSpacing(12)
        layout.addWidget(self._status)
        layout.addSpacing(12)

        sort_controls = QHBoxLayout()
        sort_label = QLabel("Sort by")
        sort_label.setObjectName("fieldLabel")
        self._sort_by = QComboBox()
        self._sort_by.setObjectName("processSortOrder")
        self._sort_by.addItem("CPU usage", "cpu")
        self._sort_by.addItem("Memory usage", "memory")
        self._sort_by.addItem("GPU usage", "gpu")
        self._sort_by.currentIndexChanged.connect(self._sort_changed)
        sort_controls.addWidget(sort_label)
        sort_controls.addWidget(self._sort_by)
        sort_controls.addStretch(1)
        layout.addLayout(sort_controls)
        layout.addSpacing(8)

        self._process_model = _ProcessTableModel(self)
        self._table = SmoothScrollTableView(self)
        self._table.setObjectName("processTable")
        self._table.setModel(self._process_model)
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(0, 72)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column, width in ((2, 74), (3, 104), (4, 68)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            header.resizeSection(column, width)
        self._table.selectionModel().selectionChanged.connect(
            self._update_stop_button
        )
        layout.addWidget(self._table, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 12, 0, 0)
        footer.addStretch(1)
        self._stop_button = QPushButton("End selected process")
        self._stop_button.setObjectName("endProcessButton")
        self._stop_button.setEnabled(False)
        self._stop_button.clicked.connect(self._request_stop)
        footer.addWidget(self._stop_button)
        layout.addLayout(footer)

    def refresh(self) -> None:
        if self._loading:
            return
        selected = self._selected_snapshot()
        selected_key = (
            (selected.pid, selected.create_time) if selected is not None else None
        )
        self._pending_selection = selected_key
        self._loading = True
        self._stop_button.setEnabled(False)
        self._status.setText("Refreshing process list...")
        if not self._worker_thread.isRunning():
            self._worker_thread.start()
        self._refresh_requested.emit()

    @Slot(tuple)
    def _populate_processes(self, snapshots: tuple[ProcessSnapshot, ...]) -> None:
        self._loading = False
        if not self._monitoring_enabled:
            self._pending_selection = None
            return
        selected_key = self._pending_selection
        self._pending_selection = None
        self._processes = snapshots
        self._observe_process_thresholds(snapshots)
        if not self.isVisible():
            return
        self._render_processes(selected_key)

    def set_monitoring_enabled(self, enabled: bool) -> None:
        self._monitoring_enabled = enabled

    def set_alert_thresholds(
        self,
        process_cpu_percent: int,
        process_memory_percent: int,
    ) -> None:
        self._process_cpu_alert_threshold = process_cpu_percent
        self._process_memory_alert_threshold = process_memory_percent

    def update_gpu_usage(self, usage_by_pid: dict[int, float]) -> None:
        selected = self._selected_snapshot()
        selected_key = (
            (selected.pid, selected.create_time) if selected is not None else None
        )
        scroll_position = self._table.verticalScrollBar().value()
        self._process_model.set_gpu_usage(usage_by_pid)
        if selected_key is not None and self._process_model.sort_column == 4:
            self._restore_selection(selected_key)
            self._table.verticalScrollBar().setValue(scroll_position)
        self._update_status()

    def _render_processes(
        self,
        selected_key: tuple[int, float | None] | None = None,
    ) -> None:
        scroll_position = self._table.verticalScrollBar().value()
        self._process_model.set_processes(self._processes)
        self._restore_selection(selected_key)
        self._table.verticalScrollBar().setValue(scroll_position)
        self._update_status()
        self._update_stop_button()

    def _restore_selection(
        self,
        selected_key: tuple[int, float | None] | None,
    ) -> None:
        self._table.clearSelection()
        if selected_key is None:
            return
        for row in range(self._process_model.rowCount()):
            snapshot = self._process_model.snapshot_at(row)
            if snapshot is not None and (
                snapshot.pid,
                snapshot.create_time,
            ) == selected_key:
                self._table.selectRow(row)
                return

    def _update_status(self) -> None:
        status = f"{len(self._processes)} processes"
        if (
            self._sort_by.currentData() == "gpu"
            and not self._process_model.gpu_usage_available
        ):
            status += " · per-process GPU telemetry unavailable"
        self._status.setText(status)

    @Slot(str)
    def _refresh_failed(self, message: str) -> None:
        self._loading = False
        self._pending_selection = None
        self._status.setText(message)
        logger.error("Unable to refresh the process list: %s", message)
        self._update_stop_button()

    def shutdown(self) -> None:
        if self._worker_thread.isRunning():
            self._worker_thread.quit()
            self._worker_thread.wait()

    def _selected_snapshot(self) -> ProcessSnapshot | None:
        selected_rows = self._table.selectionModel().selectedRows()
        if not selected_rows:
            return None
        return self._process_model.snapshot_at(selected_rows[0].row())

    def _update_stop_button(self) -> None:
        if self._loading:
            self._stop_button.setEnabled(False)
            return
        snapshot = self._selected_snapshot()
        can_stop = (
            snapshot is not None
            and snapshot.create_time is not None
            and snapshot.pid not in (1, os.getpid())
        )
        self._stop_button.setEnabled(can_stop)

    def _request_stop(self) -> None:
        snapshot = self._selected_snapshot()
        if (
            self._loading
            or snapshot is None
            or not self._stop_button.isEnabled()
        ):
            return

        answer = QMessageBox.question(
            self,
            "End process",
            (
                f"Request a graceful stop for {snapshot.name} "
                f"(PID {snapshot.pid})? Unsaved work may be lost."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            self._monitor.terminate(snapshot)
        except ProcessActionError as error:
            logger.warning("Unable to stop process %s: %s", snapshot.pid, error)
            self._status.setText(str(error))
            QMessageBox.warning(self, "Unable to end process", str(error))
            return

        self._status.setText(f"Graceful stop requested for {snapshot.name}.")
        self._notify(
            "Process stop requested",
            f"Graceful stop requested for {snapshot.name} (PID {snapshot.pid}).",
        )

    @Slot(int)
    def _sort_changed(self, index: int) -> None:
        if index < 0:
            return
        selected = self._selected_snapshot()
        selected_key = (
            (selected.pid, selected.create_time) if selected is not None else None
        )
        scroll_position = self._table.verticalScrollBar().value()
        self._process_model.sort(
            _PROCESS_SORT_COLUMNS[self._sort_by.currentData()],
            Qt.SortOrder.DescendingOrder,
        )
        self._restore_selection(selected_key)
        self._table.verticalScrollBar().setValue(scroll_position)
        self._update_status()
        self._update_stop_button()

    def _observe_process_thresholds(
        self,
        snapshots: tuple[ProcessSnapshot, ...],
    ) -> None:
        active_keys: set[str] = set()
        for snapshot in snapshots:
            if snapshot.create_time is None:
                continue
            process_key = f"process:{snapshot.pid}:{snapshot.create_time}"
            cpu_key = f"{process_key}:cpu"
            memory_key = f"{process_key}:memory"
            active_keys.update((cpu_key, memory_key))
            self._process_threshold_notifications.observe(
                cpu_key,
                snapshot.cpu_percent,
                self._process_cpu_alert_threshold,
                "High process CPU usage",
                (
                    f"{snapshot.name} (PID {snapshot.pid}) is using "
                    f"{snapshot.cpu_percent:.1f}% CPU."
                )
                if snapshot.cpu_percent is not None
                else "",
            )
            self._process_threshold_notifications.observe(
                memory_key,
                snapshot.memory_percent,
                self._process_memory_alert_threshold,
                "High process memory usage",
                (
                    f"{snapshot.name} (PID {snapshot.pid}) is using "
                    f"{snapshot.memory_percent:.1f}% of RAM."
                )
                if snapshot.memory_percent is not None
                else "",
            )
        self._process_threshold_notifications.retain(active_keys)
