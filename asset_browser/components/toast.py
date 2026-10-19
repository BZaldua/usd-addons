from constants import TOAST_STYLES
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class ToastWidget(QWidget):
    def __init__(self, message: str, type="err", parent=None):
        super().__init__(parent)

        self.setAttribute(Qt.WA_TranslucentBackground)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        style_config = TOAST_STYLES.get(type, TOAST_STYLES["info"])
        self.label = QLabel(message, self)
        self.label.setStyleSheet(f"""
            QLabel {{
                background-color: {style_config["bg"]};
                color: {style_config["text"]};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 14px;
                font-weight: bold;
                padding: 15px 25px;
                border-radius: 6px;
                border: 1px solid rgba(0, 0, 0, 0.1);
            }}
        """)
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)

        self.adjustSize()

        if parent:
            self._position_inside_parent()

        # Toast timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.close)
        self.timer.start(3000)

    def _position_inside_parent(self):
        parent_rect = self.parent().rect()
        parent_height = parent_rect.height()

        margin_right = 10
        margin_bottom = int(parent_height * 0.1)

        x = parent_rect.right() - self.width() - margin_right
        y = parent_rect.bottom() - self.height() - margin_bottom

        self.move(x, y)
