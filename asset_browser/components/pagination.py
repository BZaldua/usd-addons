from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class PaginationWidget(QWidget):
    page_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_page = 1
        self.total_pages = 1
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.btn_previous = QPushButton("< Previous")
        self.btn_previous.clicked.connect(self.go_previous)

        self.lbl_page = QLabel("")
        self.lbl_page.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_next = QPushButton("Next >")
        self.btn_next.clicked.connect(self.go_next)

        layout.addWidget(self.btn_previous)
        layout.addWidget(self.lbl_page)
        layout.addWidget(self.btn_next)

    def update_status(self, current_page, total_pages):
        self.current_page = current_page
        self.total_pages = total_pages
        self.lbl_page.setText(f"Page {self.current_page} of {self.total_pages}")
        self.btn_previous.setEnabled(self.current_page > 1)
        self.btn_next.setEnabled(self.current_page < self.total_pages)

    def setEnabled(self, enabled):
        self.btn_previous.setEnabled(enabled if not enabled else self.current_page > 1)
        self.btn_next.setEnabled(
            enabled if not enabled else self.current_page < self.total_pages
        )

    def go_previous(self):
        if self.current_page > 1:
            self.page_changed.emit(self.current_page - 1)

    def go_next(self):
        if self.current_page < self.total_pages:
            self.page_changed.emit(self.current_page + 1)
