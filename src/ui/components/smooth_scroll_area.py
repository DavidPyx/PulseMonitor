"""Scrollable page container with eased wheel scrolling."""

from PySide6.QtWidgets import QFrame, QScrollArea, QWidget

from src.ui.components.smooth_scroll_controller import SmoothScrollController


class SmoothScrollArea(QScrollArea):
    """Resizable, frameless page container with smooth wheel scrolling."""

    def __init__(self, content: QWidget) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setAutoFillBackground(False)
        self.setWidget(content)
        self.viewport().setAutoFillBackground(False)
        content.setAutoFillBackground(False)
        self._scroll_controller = SmoothScrollController(self)
