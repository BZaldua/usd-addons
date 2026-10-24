from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton


class ChipWidget(QPushButton):

    def __init__(self, text: str):
        super().__init__(text)
        self.setCheckable(True)

        self.setSizePolicy(
            self.sizePolicy().Policy.Maximum, self.sizePolicy().Policy.Fixed
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setStyleSheet("""
            ChipWidget {
                background-color: transparent;
                color: #ffffff;
                border: 1px solid #555555;
                border-radius: 0px;
                font-size: 10px;
                font-weight: 500;
                padding: 3px 8px;
                text-transform: uppercase;
            }
            ChipWidget:hover {
                background-color: rgba(255, 255, 255, 0.1);
                border: 1px solid #888888;
            }
            ChipWidget:checked {
                background-color: #2a75d3;
                border: 1px solid #2a75d3;
            }
        """)
