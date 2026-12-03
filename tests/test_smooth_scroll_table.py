"""Tests for animated table scrolling."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QAbstractAnimation, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from src.ui.components.smooth_scroll_table import SmoothScrollTable


class SmoothScrollTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_vertical_wheel_scroll_animates_and_accumulates(self) -> None:
        table = SmoothScrollTable(20, 1)
        controller = table._scroll_controller
        scroll_bar = table.verticalScrollBar()
        scroll_bar.setRange(0, 200)
        scroll_bar.setValue(50)

        QApplication.sendEvent(table.viewport(), _wheel_event(0, -120))
        self.assertEqual(controller._target_value, 86)
        self.assertEqual(
            controller._scroll_animation.state(),
            QAbstractAnimation.State.Running,
        )

        QApplication.sendEvent(table.viewport(), _wheel_event(0, -120))
        self.assertEqual(controller._target_value, 122)

        controller._scroll_animation.setCurrentTime(
            controller._scroll_animation.duration()
        )
        self.assertEqual(scroll_bar.value(), 122)

    def test_horizontal_wheel_scroll_uses_horizontal_scrollbar(self) -> None:
        table = SmoothScrollTable(1, 20)
        controller = table._scroll_controller
        scroll_bar = table.horizontalScrollBar()
        scroll_bar.setRange(0, 200)
        scroll_bar.setValue(20)

        QApplication.sendEvent(table.viewport(), _wheel_event(-120, 0))
        self.assertEqual(controller._target_value, 56)

        controller._scroll_animation.setCurrentTime(
            controller._scroll_animation.duration()
        )
        self.assertEqual(scroll_bar.value(), 56)


def _wheel_event(horizontal_delta: int, vertical_delta: int) -> QWheelEvent:
    return QWheelEvent(
        QPointF(0, 0),
        QPointF(0, 0),
        QPoint(0, 0),
        QPoint(horizontal_delta, vertical_delta),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )


if __name__ == "__main__":
    unittest.main()
