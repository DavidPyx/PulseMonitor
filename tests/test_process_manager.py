"""Tests for the process manager page."""

import os
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QThread, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.monitoring.processes import ProcessMonitoringError, ProcessSnapshot
from src.ui.process_manager import ProcessManagerPage


class ProcessManagerPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_refresh_shows_processes_and_enables_safe_stop(self) -> None:
        monitor = Mock()
        notify = Mock()
        monitor.sample.return_value = (
            ProcessSnapshot(1234, "example", 13.5, 2048, 42.0),
        )
        page = self._create_page(monitor, notify)

        self._refresh(page)
        page._table.selectRow(0)

        self.assertEqual(page._table.model().rowCount(), 1)
        self.assertEqual(self._cell_text(page, 0, 1), "example")
        self.assertEqual(self._cell_text(page, 0, 2), "13.5%")
        self.assertEqual(self._cell_text(page, 0, 3), "0.0 MiB")
        self.assertTrue(page._stop_button.isEnabled())

    def test_refresh_updates_process_values(self) -> None:
        monitor = Mock()
        monitor.sample.return_value = (
            ProcessSnapshot(1234, "example", 13.5, 2 * 1024**2, 42.0),
        )
        page = self._create_page(monitor, Mock())
        self._refresh(page)
        page._table.selectRow(0)

        monitor.sample.return_value = (
            ProcessSnapshot(1234, "example", 18.0, 3 * 1024**2, 42.0),
        )
        self._refresh(page)

        self.assertEqual(self._cell_text(page, 0, 2), "18.0%")
        self.assertEqual(self._cell_text(page, 0, 3), "3.0 MiB")
        self.assertEqual(page._selected_snapshot().pid, 1234)

    def test_processes_sort_by_cpu_memory_and_gpu_usage(self) -> None:
        monitor = Mock()
        snapshots = (
            ProcessSnapshot(1, "cpu-heavy", 80.0, 100, 1.0),
            ProcessSnapshot(2, "memory-heavy", 10.0, 300, 2.0),
            ProcessSnapshot(3, "middle", 50.0, 200, 3.0),
        )
        monitor.sample.return_value = snapshots
        page = self._create_page(monitor, Mock())
        self._refresh(page)
        page.show()
        self.app.processEvents()

        self.assertEqual(self._visible_pids(page), [1, 3, 2])
        page._table.selectRow(0)
        page._sort_by.setCurrentIndex(page._sort_by.findData("memory"))
        self.assertEqual(self._visible_pids(page), [2, 3, 1])
        self.assertEqual(page._selected_snapshot().pid, 1)

        page.update_gpu_usage({1: 45.0, 2: 90.0, 3: 20.0})
        page._sort_by.setCurrentIndex(page._sort_by.findData("gpu"))

        self.assertEqual(self._visible_pids(page), [2, 1, 3])
        self.assertEqual(self._cell_text(page, 0, 4), "90.0%")
        self.assertEqual(page._selected_snapshot().pid, 1)

        page.update_gpu_usage({1: 99.0, 2: 10.0, 3: 20.0})

        self.assertEqual(self._visible_pids(page), [1, 3, 2])
        self.assertEqual(page._selected_snapshot().pid, 1)

    def test_gpu_sort_reports_when_telemetry_is_unavailable(self) -> None:
        monitor = Mock()
        monitor.sample.return_value = (
            ProcessSnapshot(1234, "example", 13.5, 2048, 42.0),
        )
        page = self._create_page(monitor, Mock())
        self._refresh(page)

        page._sort_by.setCurrentIndex(page._sort_by.findData("gpu"))

        self.assertEqual(self._cell_text(page, 0, 4), "N/A")
        self.assertIn("GPU telemetry unavailable", page._status.text())

        page.update_gpu_usage({1234: 14.0})

        self.assertNotIn("GPU telemetry unavailable", page._status.text())

    def test_process_threshold_notifications_rearm_after_process_exits(self) -> None:
        monitor = Mock()
        notify = Mock()
        snapshot = ProcessSnapshot(
            1234,
            "busy",
            85.0,
            1024,
            42.0,
            memory_percent=12.0,
        )
        monitor.sample.return_value = (snapshot,)
        page = ProcessManagerPage(monitor, notify, 80, 10)

        page._populate_processes((snapshot,))
        page._populate_processes((snapshot,))

        self.assertEqual(notify.call_count, 2)
        notify.assert_any_call(
            "High process CPU usage",
            "busy (PID 1234) is using 85.0% CPU.",
        )
        notify.assert_any_call(
            "High process memory usage",
            "busy (PID 1234) is using 12.0% of RAM.",
        )

        page._populate_processes(())
        page._populate_processes((snapshot,))

        self.assertEqual(notify.call_count, 4)
        page.shutdown()

    def test_paused_monitoring_discards_an_in_flight_process_sample(self) -> None:
        snapshot = ProcessSnapshot(
            1234,
            "busy",
            85.0,
            1024,
            42.0,
            memory_percent=12.0,
        )
        notify = Mock()
        page = ProcessManagerPage(Mock(), notify, 80, 10)
        page._loading = True
        page._pending_selection = (snapshot.pid, snapshot.create_time)
        page.set_monitoring_enabled(False)

        page._populate_processes((snapshot,))

        self.assertFalse(page._loading)
        self.assertIsNone(page._pending_selection)
        self.assertEqual(page._processes, ())
        notify.assert_not_called()
        page.shutdown()

    def test_process_sampling_runs_off_the_gui_thread(self) -> None:
        sample_threads: list[QThread] = []
        monitor = Mock()

        def sample() -> tuple[ProcessSnapshot, ...]:
            sample_threads.append(QThread.currentThread())
            return (ProcessSnapshot(1234, "example", 13.5, 2048, 42.0),)

        monitor.sample.side_effect = sample
        page = self._create_page(monitor, Mock())

        page.refresh()
        page.refresh()
        self.assertTrue(page._loading)
        self._wait_for_refresh(page)

        self.assertEqual(len(sample_threads), 1)
        self.assertNotEqual(sample_threads[0], QThread.currentThread())
        monitor.sample.assert_called_once_with()
        self.assertFalse(page._loading)

    def test_failed_background_refresh_reports_error_and_recovers(self) -> None:
        monitor = Mock()
        monitor.sample.side_effect = ProcessMonitoringError(
            "Unable to collect the process list"
        )
        page = self._create_page(monitor, Mock())

        self._refresh(page)

        self.assertEqual(page._status.text(), "Unable to collect the process list")
        self.assertFalse(page._loading)

    @patch("src.ui.process_manager.QMessageBox.question")
    def test_cancelling_confirmation_does_not_stop_process(
        self,
        question: Mock,
    ) -> None:
        question.return_value = QMessageBox.StandardButton.No
        monitor = Mock()
        notify = Mock()
        monitor.sample.return_value = (
            ProcessSnapshot(1234, "example", 13.5, 2048, 42.0),
        )
        page = self._create_page(monitor, notify)
        self._refresh(page)
        page._table.selectRow(0)

        page._request_stop()

        monitor.terminate.assert_not_called()

    @patch("src.ui.process_manager.QMessageBox.question")
    def test_confirmation_sends_one_graceful_stop_request(
        self,
        question: Mock,
    ) -> None:
        question.return_value = QMessageBox.StandardButton.Yes
        monitor = Mock()
        notify = Mock()
        snapshot = ProcessSnapshot(1234, "example", 13.5, 2048, 42.0)
        monitor.sample.return_value = (snapshot,)
        page = self._create_page(monitor, notify)
        self._refresh(page)
        page._table.selectRow(0)

        page._request_stop()

        monitor.terminate.assert_called_once_with(snapshot)
        notify.assert_called_once_with(
            "Process stop requested",
            "Graceful stop requested for example (PID 1234).",
        )

    def _refresh(self, page: ProcessManagerPage) -> None:
        page.refresh()
        self._wait_for_refresh(page)

    def _wait_for_refresh(self, page: ProcessManagerPage) -> None:
        deadline = time.monotonic() + 3
        while page._loading and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertFalse(page._loading)

    def _create_page(
        self,
        monitor: Mock,
        notify: Mock,
    ) -> ProcessManagerPage:
        page = ProcessManagerPage(monitor, notify)
        self.addCleanup(page.close)
        self.addCleanup(page.shutdown)
        page.show()
        self.app.processEvents()
        return page

    def _visible_pids(self, page: ProcessManagerPage) -> list[int]:
        pids = []
        model = page._table.model()
        for row in range(model.rowCount()):
            pid = model.index(row, 0).data(Qt.ItemDataRole.UserRole)
            self.assertIsInstance(pid, int)
            if isinstance(pid, int):
                pids.append(pid)
        return pids

    @staticmethod
    def _cell_text(page: ProcessManagerPage, row: int, column: int) -> str:
        return page._table.model().index(row, column).data(Qt.ItemDataRole.DisplayRole)


if __name__ == "__main__":
    unittest.main()
