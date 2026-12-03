"""Eased wheel scrolling for Qt scroll areas."""

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QObject,
    QPropertyAnimation,
    Qt,
)
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QAbstractScrollArea, QScrollArea, QScrollBar, QWidget


class SmoothScrollController(QObject):
    """Animate scroll-area wheel input while retaining trackpad precision."""

    def __init__(self, scroll_area: QAbstractScrollArea) -> None:
        super().__init__(scroll_area)
        self._scroll_area = scroll_area
        self._animated_scroll_bar: QScrollBar | None = None
        self._target_value = 0
        self._scroll_animation = QPropertyAnimation(
            scroll_area.verticalScrollBar(),
            b"value",
            scroll_area,
        )
        self._scroll_animation.setDuration(220)
        self._scroll_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        scroll_area.installEventFilter(self)
        scroll_area.viewport().installEventFilter(self)
        if isinstance(scroll_area, QScrollArea):
            content = scroll_area.widget()
            if content is not None:
                content.installEventFilter(self)
                for child in content.findChildren(QWidget):
                    child.installEventFilter(self)

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel and isinstance(event, QWheelEvent):
            if self._handle_wheel_event(event):
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def _handle_wheel_event(self, event: QWheelEvent) -> bool:
        pixel_delta = event.pixelDelta()
        angle_delta = event.angleDelta()
        shift_pressed = bool(
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        )

        if shift_pressed or pixel_delta.x() or angle_delta.x():
            scroll_bar = self._scroll_area.horizontalScrollBar()
            delta = pixel_delta.x() or angle_delta.x()
            if shift_pressed and not delta:
                delta = pixel_delta.y() or angle_delta.y()
        else:
            scroll_bar = self._scroll_area.verticalScrollBar()
            delta = pixel_delta.y() or angle_delta.y()

        if not delta:
            return False

        if pixel_delta.x() or pixel_delta.y():
            distance = float(delta)
        else:
            wheel_step = max(scroll_bar.singleStep() * 3, 36)
            distance = delta / 120 * wheel_step

        return self._animate_scroll(scroll_bar, distance)

    def _animate_scroll(self, scroll_bar: QScrollBar, distance: float) -> bool:
        animation_running = (
            self._scroll_animation.state() == QAbstractAnimation.State.Running
            and self._animated_scroll_bar is scroll_bar
        )
        origin = self._target_value if animation_running else scroll_bar.value()
        target = round(origin - distance)
        target = max(scroll_bar.minimum(), min(scroll_bar.maximum(), target))
        if target == scroll_bar.value() and not animation_running:
            return False

        self._scroll_animation.stop()
        self._animated_scroll_bar = scroll_bar
        self._target_value = target
        self._scroll_animation.setTargetObject(scroll_bar)
        self._scroll_animation.setStartValue(scroll_bar.value())
        self._scroll_animation.setEndValue(target)
        self._scroll_animation.start()
        return True
