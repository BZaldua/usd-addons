from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QWidget


class SearchBarWidget(QWidget):
    text_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Search by name...")
        self.txt_search.textChanged.connect(self.text_changed.emit)
        layout.addWidget(self.txt_search)

    def setEnabled(self, enabled):
        self.txt_search.setEnabled(enabled)

    def text(self):
        return self.txt_search.text()
