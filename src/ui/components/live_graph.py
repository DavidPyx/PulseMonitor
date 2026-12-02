"""Reusable live line graph widgets."""

from collections import deque
from dataclasses import dataclass
from typing import Sequence

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


@dataclass(frozen=True)
class GraphSeries:
    """Display information for one plotted data series."""

    label: str
    color: str


class _GraphCanvas(QWidget):
    def __init__(
        self,
        series: tuple[GraphSeries, ...],
        max_samples: int,
        maximum: float | None,
        unit: str,
    ) -> None:
        super().__init__()
        self._series = series
        self._max_samples = max_samples
        self._maximum = maximum
        self._unit = unit
        self._history = tuple(
            deque[float](maxlen=max_samples) for _ in series
        )
        self.setObjectName("graphCanvas")
        self.setMinimumHeight(124)

    def add_sample(self, values: Sequence[float]) -> None:
        if len(values) != len(self._history):
            raise ValueError("A graph sample must have one value per series")
        for history, value in zip(self._history, values):
            history.append(float(value))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        plot = QRectF(self.rect()).adjusted(42, 10, -10, -18)
        if plot.width() <= 0 or plot.height() <= 0:
            return

        maximum = self._maximum or max(
            (max(history, default=0.0) for history in self._history),
            default=0.0,
        )
        maximum = max(maximum, 1.0)

        grid_pen = QPen(QColor(132, 145, 165, 90), 1)
        painter.setPen(grid_pen)
        for index in range(5):
            fraction = index / 4
            y = plot.bottom() - fraction * plot.height()
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            label = f"{maximum * (1 - fraction):.0f} {self._unit}"
            painter.drawText(
                QRectF(0, y - 8, 36, 16),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

        for series, history in zip(self._series, self._history):
            if len(history) < 2:
                continue

            path = QPainterPath()
            first_index = self._max_samples - len(history)
            for index, value in enumerate(history):
                x_fraction = (first_index + index) / (self._max_samples - 1)
                y_fraction = min(max(value / maximum, 0.0), 1.0)
                point = QPointF(
                    plot.left() + x_fraction * plot.width(),
                    plot.bottom() - y_fraction * plot.height(),
                )
                if index == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)

            painter.setPen(QPen(QColor(series.color), 2))
            painter.drawPath(path)


class LiveGraph(QFrame):
    """Card containing a rolling graph and its legend."""

    def __init__(
        self,
        title: str,
        series: tuple[GraphSeries, ...],
        *,
        maximum: float | None = None,
        unit: str = "",
        max_samples: int = 60,
    ) -> None:
        super().__init__()
        if not series:
            raise ValueError("A live graph requires at least one series")
        if max_samples < 2:
            raise ValueError("A live graph requires at least two samples")

        self.setObjectName("liveGraphCard")
        self._canvas = _GraphCanvas(series, max_samples, maximum, unit)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(8)

        heading = QLabel(title)
        heading.setObjectName("graphTitle")
        layout.addWidget(heading)
        layout.addWidget(self._canvas, 1)

        legend = QHBoxLayout()
        legend.setSpacing(14)
        for item in series:
            label = QLabel(item.label)
            label.setObjectName("graphLegend")
            label.setStyleSheet(f"color: {item.color};")
            legend.addWidget(label)
        legend.addStretch(1)
        layout.addLayout(legend)

    def add_sample(self, values: Sequence[float]) -> None:
        self._canvas.add_sample(values)
