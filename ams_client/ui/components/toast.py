"""Non-blocking toast notification stack positioned inside a parent window."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ...constants import TOAST_STYLES


class _ToastItem(QWidget):
    def __init__(self, message: str, kind: str, duration_ms: int, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        style = TOAST_STYLES.get(kind, TOAST_STYLES["info"])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        label = QLabel(message, self)
        label.setWordWrap(True)
        label.setMaximumWidth(380)
        label.setStyleSheet(
            f"QLabel {{ background-color: {style['bg']}; color: {style['text']}; "
            "font-size: 12px; font-weight: 600; padding: 10px 16px; "
            "border-radius: 6px; border: 1px solid rgba(0, 0, 0, 0.25); }"
        )
        layout.addWidget(label)
        self.adjustSize()

        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(self.close)
        timer.start(duration_ms)


class ToastManager:
    """Spawns auto-dismissing toast messages without overlapping."""

    def __init__(self, host: QWidget) -> None:
        self._host = host
        self._items: list[_ToastItem] = []

    def show(self, message: str, kind: str = "info", duration_ms: int = 3500) -> None:
        toast = _ToastItem(message, kind, duration_ms, self._host)
        toast.destroyed.connect(lambda *_: self._remove(toast))
        self._items.append(toast)
        self._reposition()
        toast.show()
        toast.raise_()

    def _remove(self, toast: _ToastItem) -> None:
        if toast in self._items:
            self._items.remove(toast)
            self._reposition()

    def _reposition(self) -> None:
        try:
            rect = self._host.rect()
        except RuntimeError:
            return
        y = rect.bottom() - 36
        for toast in reversed(self._items):
            try:
                y -= toast.height()
                x = rect.right() - toast.width() - 18
                toast.move(max(12, x), max(12, y))
                y -= 8
            except RuntimeError:
                continue
