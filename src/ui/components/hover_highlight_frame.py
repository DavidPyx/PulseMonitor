"""Clickable frames with an animated color-matched hover glow."""

from PySide6.QtCore import (
    QEvent,
    QEasingCurve,
    QParallelAnimationGroup,
    QPropertyAnimation,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QEnterEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect


class HoverHighlightFrame(QFrame):
    clicked = Signal()

    def __init__(self, highlight_color: str) -> None:
        super().__init__()
        self._highlight_color = QColor(highlight_color)
        self._highlighted = False

        self._highlight_effect = QGraphicsDropShadowEffect(self)
        self._highlight_effect.setOffset(0, 0)
        self._highlight_effect.setBlurRadius(0)
        self._highlight_effect.setColor(self._color_with_alpha(0))
        self.setGraphicsEffect(self._highlight_effect)

        self._highlight_animation = QParallelAnimationGroup(self)
        self._blur_animation = QPropertyAnimation(
            self._highlight_effect,
            b"blurRadius",
            self._highlight_animation,
        )
        self._color_animation = QPropertyAnimation(
            self._highlight_effect,
            b"color",
            self._highlight_animation,
        )
        for animation in (self._blur_animation, self._color_animation):
            animation.setDuration(220)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._highlight_animation.addAnimation(animation)

    def set_highlight_color(self, color: str) -> None:
        self._highlight_color = QColor(color)
        if self._highlighted:
            self._animate_highlight()
        else:
            self._highlight_effect.setColor(self._color_with_alpha(0))

    def enterEvent(self, event: QEnterEvent) -> None:
        super().enterEvent(event)
        self._highlighted = True
        self._animate_highlight()

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._highlighted = False
        self._animate_highlight()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def _animate_highlight(self) -> None:
        self._highlight_animation.stop()
        self._blur_animation.setStartValue(self._highlight_effect.blurRadius())
        self._blur_animation.setEndValue(18.0 if self._highlighted else 0.0)
        self._color_animation.setStartValue(self._highlight_effect.color())
        self._color_animation.setEndValue(
            self._color_with_alpha(110 if self._highlighted else 0)
        )
        self._highlight_animation.start()

    def _color_with_alpha(self, alpha: int) -> QColor:
        color = QColor(self._highlight_color)
        color.setAlpha(alpha)
        return color
