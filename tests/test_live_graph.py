"""Tests for rolling graph sample history."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.ui.components.live_graph import GraphSeries, LiveGraph


class LiveGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_graph_keeps_only_the_most_recent_samples(self) -> None:
        graph = LiveGraph(
            "CPU",
            (GraphSeries("Usage", "#7367f0"),),
            maximum=100,
            unit="%",
            max_samples=3,
        )

        for value in range(5):
            graph.add_sample((value,))

        self.assertEqual(list(graph._canvas._history[0]), [2.0, 3.0, 4.0])

    def test_graph_rejects_samples_with_the_wrong_series_count(self) -> None:
        graph = LiveGraph(
            "Network",
            (
                GraphSeries("Download", "#20a36a"),
                GraphSeries("Upload", "#d65b7b"),
            ),
        )

        with self.assertRaises(ValueError):
            graph.add_sample((10.0,))

    def test_graph_color_updates_refresh_series_and_legend(self) -> None:
        graph = LiveGraph(
            "CPU",
            (GraphSeries("Usage", "#7367f0"),),
        )

        graph.set_series_colors(("#123ABC",))

        self.assertEqual(graph._series[0].color, "#123ABC")
        self.assertEqual(graph._canvas._series[0].color, "#123ABC")
        self.assertEqual(graph._legend_labels[0].styleSheet(), "color: #123ABC;")

    def test_graph_rejects_color_updates_with_wrong_series_count(self) -> None:
        graph = LiveGraph(
            "CPU",
            (GraphSeries("Usage", "#7367f0"),),
        )

        with self.assertRaises(ValueError):
            graph.set_series_colors(("#123ABC", "#abcdef"))


if __name__ == "__main__":
    unittest.main()
