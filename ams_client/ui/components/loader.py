"""Reusable inline and overlay loaders shown during every async request."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)


class LoadingWidget(QWidget):
    """Centered indeterminate or determinate progress loader."""

    def __init__(self, message: str = "Loading...", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(10)

        self.progress = QProgressBar(self)
        self.progress.setRange(0, 0)
        self.progress.setFixedWidth(220)
        self.progress.setTextVisible(False)

        self.label = QLabel(message, self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("font-size: 13px; color: #d0d7e2; font-weight: 500;")

        layout.addWidget(self.progress, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label, alignment=Qt.AlignmentFlag.AlignCenter)

    def set_message(self, message: str) -> None:
        self.label.setText(message)

    def set_progress(self, current: int, total: int) -> None:
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, int((current / total) * 100)))
            self.progress.setTextVisible(True)
        else:
            self.progress.setRange(0, 0)
            self.progress.setTextVisible(False)


class LoadingOverlay(QWidget):
    """Semi-transparent overlay attached to any parent widget during requests.

    Uses a reference counter so overlapping requests keep the loader visible
    until the final in-flight call completes.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._active_requests = 0
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background-color: rgba(16, 18, 22, 185);")
        self.hide()

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame(self)
        card.setStyleSheet(
            "QFrame { background-color: #23272e; border: 1px solid #3c4452; "
            "border-radius: 8px; padding: 14px 20px; }"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 14)

        self.loader = LoadingWidget("Loading...", card)
        card_layout.addWidget(self.loader)
        outer.addWidget(card, alignment=Qt.AlignmentFlag.AlignCenter)

        parent.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt override
        if watched is self.parent() and event.type() == QEvent.Type.Resize:
            self.setGeometry(self.parent().rect())
        return super().eventFilter(watched, event)

    def show_loading(self, message: str = "Loading...") -> None:
        self._active_requests += 1
        self.loader.set_message(message)
        self.loader.set_progress(0, 0)
        if self.parent() is not None:
            self.setGeometry(self.parent().rect())
        self.raise_()
        self.show()

    def update_progress(self, current: int, total: int, message: str | None = None) -> None:
        if message:
            self.loader.set_message(message)
        self.loader.set_progress(current, total)

    def hide_loading(self) -> None:
        self._active_requests = max(0, self._active_requests - 1)
        if self._active_requests == 0:
            self.hide()

    def force_hide(self) -> None:
        self._active_requests = 0
        self.hide()
