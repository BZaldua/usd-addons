from domain import Asset
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget


class AssetCardWidget(QWidget):
    def __init__(self, asset: Asset):
        super().__init__()
        self.asset_name = asset["name"]
        self._build_card()

    def _build_card(self):
        self.setFixedSize(160, 184)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self.asset_name)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 1. Image
        self.lbl_imagen = QLabel()
        self.lbl_imagen.setFixedSize(120, 100)
        self.lbl_imagen.setStyleSheet("background-color: #555555; border-radius: 4px;")
        self.lbl_imagen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # self.lbl_imagen.setPixmap(QPixmap("ruta/imagen.png"))
        layout.addWidget(self.lbl_imagen, alignment=Qt.AlignmentFlag.AlignCenter)

        # 2. Asset name and Status container
        self.lbl_name = QLabel(self.asset_name)
        self.lbl_name.setStyleSheet("font-weight: bold;")
        self.lbl_name.setWordWrap(True)
        self.lbl_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_name)

        # 3. Get button
        self.btn_get = QToolButton()
        self.btn_get.setText("Get")
        self.btn_get.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.btn_get.clicked.connect(self._on_get_clicked)

        self.btn_get.setStyleSheet("""
            QToolButton {
                background-color: #2a75d3; 
                color: white; 
                border-radius: 4px; 
                padding: 6px;
            }
            QToolButton:hover {
                background-color: #3b86e4;
            }
        """)
        layout.addWidget(self.btn_get)

    def _on_get_clicked(self):
        print(f"Start rest request to download file {self.asset_name}")
