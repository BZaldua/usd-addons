"""Reusable pagination footer widget."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class PaginationWidget(QWidget):
    page_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.current_page = 1
        self.total_pages = 1

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)

        self.btn_prev = QPushButton("< Prev")
        self.btn_prev.clicked.connect(self._go_prev)

        self.lbl_page = QLabel("Page 1 of 1")
        self.lbl_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_page.setObjectName("subtitle")

        self.btn_next = QPushButton("Next >")
        self.btn_next.clicked.connect(self._go_next)

        layout.addWidget(self.btn_prev)
        layout.addWidget(self.lbl_page, 1)
        layout.addWidget(self.btn_next)

    def update_status(self, current_page: int, total_pages: int) -> None:
        self.current_page = max(1, current_page)
        self.total_pages = max(1, total_pages)
        self.lbl_page.setText(f"Page {self.current_page} of {self.total_pages}")
        self.btn_prev.setEnabled(self.current_page > 1)
        self.btn_next.setEnabled(self.current_page < self.total_pages)

    def _go_prev(self) -> None:
        if self.current_page > 1:
            self.page_changed.emit(self.current_page - 1)

    def _go_next(self) -> None:
        if self.current_page < self.total_pages:
            self.page_changed.emit(self.current_page + 1)
