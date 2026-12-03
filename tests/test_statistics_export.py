"""Tests for timestamped statistics exports."""

import csv
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.services.statistics_export import export_statistics_csv
from src.ui.components.live_graph import GraphSeries, LiveGraph


class StatisticsExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_graph_exports_timestamped_values_for_each_series(self) -> None:
        graph = LiveGraph(
            "Network throughput",
            (
                GraphSeries("Download", "#20a36a"),
                GraphSeries("Upload", "#d65b7b"),
            ),
            unit="KiB/s",
            max_samples=2,
        )
        earlier = datetime(2026, 12, 2, 20, 0, tzinfo=timezone.utc)
        later = datetime(2026, 12, 2, 20, 1, tzinfo=timezone.utc)
        graph.add_sample((2.5, 1.0), earlier)
        graph.add_sample((3.0, 1.5), later)
        graph.add_sample((4.0, 2.0), later)

        rows = graph.export_samples()

        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0], (later, "Network throughput - Download", 3.0, "KiB/s"))
        self.assertEqual(rows[1], (later, "Network throughput - Upload", 1.5, "KiB/s"))
        self.assertEqual(rows[2][0], later)

    def test_csv_export_sorts_rows_and_writes_header(self) -> None:
        earlier = datetime(2026, 12, 2, 20, 0, tzinfo=timezone.utc)
        later = datetime(2026, 12, 2, 20, 1, tzinfo=timezone.utc)
        samples = (
            (later, "CPU usage", 55.25, "%"),
            (earlier, "CPU usage", 42.5, "%"),
        )
        with tempfile.TemporaryDirectory() as directory:
            file_path = Path(directory) / "statistics.csv"

            exported_count = export_statistics_csv(file_path, samples)

            with file_path.open(newline="", encoding="utf-8") as exported_file:
                rows = list(csv.reader(exported_file))

        self.assertEqual(exported_count, 2)
        self.assertEqual(rows[0], ["timestamp", "metric", "value", "unit"])
        self.assertEqual(
            rows[1],
            ["2026-12-02T20:00:00.000+00:00", "CPU usage", "42.5", "%"],
        )
        self.assertEqual(rows[2][2], "55.25")


if __name__ == "__main__":
    unittest.main()
