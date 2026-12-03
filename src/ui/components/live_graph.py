"""Reusable live line graph widgets."""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Sequence

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QWidget,
    QVBoxLayout,
)

from src.ui.components.hover_highlight_frame import HoverHighlightFrame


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
        self._timestamps: deque[datetime] = deque(maxlen=max_samples)
        self.setObjectName("graphCanvas")
        self.setMinimumHeight(124)

    def add_sample(
        self,
        values: Sequence[float],
        sampled_at: datetime | None = None,
    ) -> None:
        if len(values) != len(self._history):
            raise ValueError("A graph sample must have one value per series")
        for history, value in zip(self._history, values):
            history.append(float(value))
        self._timestamps.append(sampled_at or datetime.now().astimezone())
        self.update()

    def transform_samples(
        self,
        transform: Callable[[float], float],
        maximum: float | None,
        unit: str,
    ) -> None:
        for history in self._history:
            transformed = tuple(transform(value) for value in history)
            history.clear()
            history.extend(transformed)
        self._maximum = maximum
        self._unit = unit
        self.update()

    def set_series(self, series: tuple[GraphSeries, ...]) -> None:
        if len(series) != len(self._history):
            raise ValueError("A graph must keep the same number of series")
        self._series = series
        self.update()

    @property
    def samples(self) -> tuple[tuple[datetime, tuple[float, ...]], ...]:
        histories = tuple(tuple(history) for history in self._history)
        return tuple(
            (timestamp, tuple(history[index] for history in histories))
            for index, timestamp in enumerate(self._timestamps)
        )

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


class LiveGraph(HoverHighlightFrame):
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
        if not series:
            raise ValueError("A live graph requires at least one series")
        if max_samples < 2:
            raise ValueError("A live graph requires at least two samples")

        super().__init__(series[0].color)
        self.setObjectName("liveGraphCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to view this graph full screen")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self._title = title
        self._series = series
        self._unit = unit
        self._canvas = _GraphCanvas(series, max_samples, maximum, unit)
        self._legend_labels: list[QLabel] = []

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
            self._legend_labels.append(label)
        legend.addStretch(1)
        layout.addLayout(legend)

    def add_sample(
        self,
        values: Sequence[float],
        sampled_at: datetime | None = None,
    ) -> None:
        self._canvas.add_sample(values, sampled_at)

    def transform_samples(
        self,
        transform: Callable[[float], float],
        *,
        maximum: float | None,
        unit: str,
    ) -> None:
        self._unit = unit
        self._canvas.transform_samples(transform, maximum, unit)

    def set_series_colors(self, colors: Sequence[str]) -> None:
        if len(colors) != len(self._series):
            raise ValueError("A graph must receive one color per series")
        self._series = tuple(
            GraphSeries(series.label, color)
            for series, color in zip(self._series, colors)
        )
        self.set_highlight_color(self._series[0].color)
        self._canvas.set_series(self._series)
        for label, series in zip(self._legend_labels, self._series):
            label.setStyleSheet(f"color: {series.color};")

    def export_samples(self) -> tuple[tuple[datetime, str, float, str], ...]:
        """Return buffered samples as timestamp, metric, value, and unit rows."""
        multiple_series = len(self._series) > 1
        return tuple(
            (
                timestamp,
                (
                    f"{self._title} - {series.label}"
                    if multiple_series
                    else self._title
                ),
                value,
                self._unit,
            )
            for timestamp, values in self._canvas.samples
            for series, value in zip(self._series, values)
        )
