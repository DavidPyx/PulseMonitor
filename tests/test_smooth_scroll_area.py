"""Tests for smooth scrolling in page containers."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from src.ui.components.smooth_scroll_area import SmoothScrollArea


class SmoothScrollAreaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_page_content_uses_smooth_wheel_scrolling(self) -> None:
        content = QWidget()
        layout = QVBoxLayout(content)
        for index in range(20):
            layout.addWidget(QLabel(f"Content row {index}"))

        area = SmoothScrollArea(content)
        area.resize(240, 120)
        area.show()
        self.app.processEvents()

        self.assertFalse(area.viewport().autoFillBackground())
        self.assertFalse(content.autoFillBackground())

        scroll_bar = area.verticalScrollBar()
        self.assertGreater(scroll_bar.maximum(), 0)
        scroll_bar.setValue(20)

        event = QWheelEvent(
            QPointF(0, 0),
            QPointF(0, 0),
            QPoint(0, 0),
            QPoint(0, -120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.ScrollUpdate,
            False,
        )
        target = content.findChild(QLabel)
        self.assertIsNotNone(target)
        QApplication.sendEvent(target, event)

        controller = area._scroll_controller
        self.assertGreater(controller._target_value, 20)
        controller._scroll_animation.setCurrentTime(
            controller._scroll_animation.duration()
        )
        self.assertEqual(scroll_bar.value(), controller._target_value)


if __name__ == "__main__":
    unittest.main()
