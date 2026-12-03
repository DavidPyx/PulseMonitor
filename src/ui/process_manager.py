"""Process list page with confirmed graceful stop requests."""

import logging
import os
from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidgetItem,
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
from src.ui.components.smooth_scroll_table import SmoothScrollTable

logger = logging.getLogger(__name__)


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
        self._snapshots: dict[int, ProcessSnapshot] = {}
        self._processes: tuple[ProcessSnapshot, ...] = ()
        self._gpu_usage_by_pid: dict[int, float] = {}
        self._gpu_usage_available = False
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

        self._table = SmoothScrollTable(0, 5)
        self._table.setObjectName("processTable")
        self._table.setHorizontalHeaderLabels(
            ("PID", "Process", "CPU", "Memory", "GPU")
        )
        self._table.horizontalHeaderItem(4).setToolTip(
            "Per-process GPU usage requires supported Intel GPU telemetry."
        )
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self._table.itemSelectionChanged.connect(self._update_stop_button)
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
        self._gpu_usage_by_pid = usage_by_pid
        self._gpu_usage_available = True
        if not self.isVisible():
            return
        if self._sort_by.currentData() == "gpu":
            self._render_processes(selected_key)
            return

        for row in range(self._table.rowCount()):
            pid_item = self._table.item(row, 0)
            if pid_item is None:
                continue
            pid = pid_item.data(Qt.ItemDataRole.UserRole)
            if isinstance(pid, int):
                snapshot = self._snapshots.get(pid)
                if snapshot is not None:
                    self._table_item(row, 4, self._gpu_usage_text(snapshot))

    def _render_processes(
        self,
        selected_key: tuple[int, float | None] | None = None,
    ) -> None:
        snapshots = tuple(sorted(self._processes, key=self._sort_key))
        self._snapshots = {snapshot.pid: snapshot for snapshot in snapshots}
        updates_were_enabled = self._table.updatesEnabled()
        self._table.setUpdatesEnabled(False)
        signals_were_blocked = self._table.blockSignals(True)
        try:
            self._table.setRowCount(len(snapshots))
            selected_row: int | None = None
            for row, snapshot in enumerate(snapshots):
                pid_item = self._table_item(row, 0, str(snapshot.pid))
                pid_item.setData(Qt.ItemDataRole.UserRole, snapshot.pid)
                self._table_item(row, 1, snapshot.name)
                self._table_item(
                    row,
                    2,
                    (
                        f"{snapshot.cpu_percent:.1f}%"
                        if snapshot.cpu_percent is not None
                        else "N/A"
                    ),
                )
                self._table_item(
                    row,
                    3,
                    self._format_memory(snapshot.memory_bytes),
                )
                self._table_item(row, 4, self._gpu_usage_text(snapshot))
                if selected_key == (snapshot.pid, snapshot.create_time):
                    selected_row = row

            self._table.clearSelection()
            if selected_row is not None:
                self._table.selectRow(selected_row)
        finally:
            self._table.blockSignals(signals_were_blocked)
            self._table.setUpdatesEnabled(updates_were_enabled)
        status = f"{len(snapshots)} processes"
        if self._sort_by.currentData() == "gpu" and not self._gpu_usage_available:
            status += " · per-process GPU telemetry unavailable"
        self._status.setText(status)
        self._update_stop_button()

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
        selected_items = self._table.selectedItems()
        if not selected_items:
            return None
        pid_item = self._table.item(selected_items[0].row(), 0)
        if pid_item is None:
            return None
        pid = pid_item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(pid, int):
            return None
        return self._snapshots.get(pid)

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
        self._render_processes(selected_key)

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

    def _sort_key(
        self,
        snapshot: ProcessSnapshot,
    ) -> tuple[bool, float, int]:
        sort_by = self._sort_by.currentData()
        if sort_by == "cpu":
            value = snapshot.cpu_percent
        elif sort_by == "memory":
            value = snapshot.memory_bytes
        else:
            value = (
                self._gpu_usage_by_pid.get(snapshot.pid)
                if self._gpu_usage_available
                else None
            )
        return (
            value is None,
            -float(value) if value is not None else 0.0,
            snapshot.pid,
        )

    def _gpu_usage_text(self, snapshot: ProcessSnapshot) -> str:
        if not self._gpu_usage_available:
            return "N/A"
        return f"{self._gpu_usage_by_pid.get(snapshot.pid, 0.0):.1f}%"

    def _table_item(self, row: int, column: int, text: str) -> QTableWidgetItem:
        item = self._table.item(row, column)
        if item is None:
            item = QTableWidgetItem()
            self._table.setItem(row, column, item)
        if item.text() != text:
            item.setText(text)
        return item

    @staticmethod
    def _format_memory(memory_bytes: int | None) -> str:
        if memory_bytes is None:
            return "N/A"
        return f"{memory_bytes / (1024 * 1024):.1f} MiB"
