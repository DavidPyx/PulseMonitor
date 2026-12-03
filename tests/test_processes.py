"""Tests for process monitoring and graceful stop requests."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.monitoring.processes import (
    ProcessActionError,
    ProcessMonitor,
    ProcessSnapshot,
)


class ProcessMonitorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.monitor = ProcessMonitor()

    @patch("src.monitoring.processes.psutil.virtual_memory")
    @patch("src.monitoring.processes.psutil.process_iter")
    def test_sample_returns_processes_ordered_by_cpu(
        self,
        process_iter: Mock,
        virtual_memory: Mock,
    ) -> None:
        virtual_memory.return_value = SimpleNamespace(total=4096)
        process_iter.return_value = [
            _process_info(101, "quiet", 2.0, 4.0, 1024),
            _process_info(202, "busy", 25.0, 5.0, 2048),
            _process_info(303, "restricted", None, None, None),
        ]

        snapshots = self.monitor.sample()

        self.assertEqual([item.pid for item in snapshots], [202, 101, 303])
        self.assertEqual(snapshots[0].memory_bytes, 2048)
        self.assertEqual(snapshots[0].memory_percent, 50.0)
        process_iter.assert_called_once_with(
            attrs=("pid", "name", "cpu_percent", "memory_info", "create_time"),
            ad_value=None,
        )

    @patch("src.monitoring.processes.psutil.Process")
    def test_terminate_sends_graceful_stop_for_matching_process(
        self,
        process_factory: Mock,
    ) -> None:
        process = process_factory.return_value
        process.create_time.return_value = 42.0
        snapshot = ProcessSnapshot(1234, "test-process", 0.0, 1024, 42.0)

        self.monitor.terminate(snapshot)

        process.terminate.assert_called_once_with()

    @patch("src.monitoring.processes.psutil.Process")
    def test_terminate_rejects_a_reused_pid(self, process_factory: Mock) -> None:
        process = process_factory.return_value
        process.create_time.return_value = 43.0
        snapshot = ProcessSnapshot(1234, "old-process", 0.0, 1024, 42.0)

        with self.assertRaises(ProcessActionError):
            self.monitor.terminate(snapshot)

        process.terminate.assert_not_called()

    def test_terminate_protects_pulsemonitor_process(self) -> None:
        snapshot = ProcessSnapshot(os.getpid(), "PulseMonitor", 0.0, 1024, 42.0)

        with self.assertRaises(ProcessActionError):
            self.monitor.terminate(snapshot)


def _process_info(
    pid: int,
    name: str,
    cpu_percent: float | None,
    create_time: float | None,
    memory_bytes: int | None,
) -> SimpleNamespace:
    memory = SimpleNamespace(rss=memory_bytes) if memory_bytes is not None else None
    return SimpleNamespace(
        info={
            "pid": pid,
            "name": name,
            "cpu_percent": cpu_percent,
            "memory_info": memory,
            "create_time": create_time,
        }
    )


if __name__ == "__main__":
    unittest.main()
