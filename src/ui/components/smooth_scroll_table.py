"""Table widget with eased wheel scrolling."""

from PySide6.QtWidgets import QTableWidget

from src.ui.components.smooth_scroll_controller import SmoothScrollController


class SmoothScrollTable(QTableWidget):
    """Animate vertical and horizontal wheel scrolling."""

    def __init__(self, rows: int = 0, columns: int = 0) -> None:
        super().__init__(rows, columns)
        self._scroll_controller = SmoothScrollController(self)
