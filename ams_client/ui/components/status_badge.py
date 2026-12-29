"""Color-coded pill badge for review states, diagnostics, and diff statuses."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from ...constants import STATUS_COLORS


class StatusBadge(QLabel):
    """Compact rounded status indicator."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_status(text)

    def set_status(self, text: str, color_override: str | None = None) -> None:
        display = text or "unknown"
        self.setText(display)
        color = color_override or STATUS_COLORS.get(display.strip().lower(), "#607d8b")
        self.setStyleSheet(
            f"QLabel {{ background-color: {color}; color: #111317; "
            "font-size: 10px; font-weight: 700; padding: 2px 8px; "
            "border-radius: 9px; }"
        )
