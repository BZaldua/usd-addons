from constants import STATUS_COLORS
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


class AssetCardWidget(QWidget):
    def __init__(self, name: str, tag: str, status: str = "Pending", parent=None):
        super().__init__(parent)
        self.name = name
        self.tag = tag
        self.status = status

        self._build_card()

    def _build_card(self):
        self.setFixedSize(160, 210)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # 1. Image
        self.lbl_imagen = QLabel()
        self.lbl_imagen.setFixedSize(120, 100)
        self.lbl_imagen.setStyleSheet("background-color: #555555; border-radius: 4px;")
        self.lbl_imagen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # self.lbl_imagen.setPixmap(QPixmap("ruta/imagen.png"))
        layout.addWidget(self.lbl_imagen, alignment=Qt.AlignmentFlag.AlignCenter)

        # 2. Asset name and Status container
        self.lbl_name = QLabel(self.name)
        self.lbl_name.setStyleSheet("font-weight: bold;")
        self.lbl_name.setWordWrap(True)
        self.lbl_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_name)

        widget_estado = QWidget()
        layout_status = QHBoxLayout(widget_estado)
        layout_status.setContentsMargins(0, 0, 0, 0)
        layout_status.setSpacing(6)
        layout_status.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

        # Círculo pequeño a la izquierda
        color_hex = STATUS_COLORS.get(self.status, "#ffffff")

        lbl_status = QLabel()
        lbl_status.setFixedSize(4, 4)
        lbl_status.setStyleSheet(f"background-color: {color_hex}; border-radius: 2px;")

        # Texto del estado a la derecha con el mismo color
        lbl_status_text = QLabel(self.status)
        lbl_status_text.setStyleSheet(
            f"color: {color_hex}; font-weight: 600; font-size: 12px;"
        )

        layout_status.addWidget(lbl_status)
        layout_status.addWidget(lbl_status_text)
        layout.addWidget(widget_estado, alignment=Qt.AlignmentFlag.AlignRight)

        # 3. Botón Descargar con Menú Desplegable
        self.btn_download = QToolButton()
        self.btn_download.setText("Download")
        self.btn_download.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )

        self.btn_download.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.btn_download.clicked.connect(self._on_download_clicked)

        self.btn_download.setStyleSheet("""
            QToolButton {
                background-color: #2a75d3; 
                color: white; 
                border-radius: 4px; 
                padding: 6px;
            }
            QToolButton:hover {
                background-color: #3b86e4;
            }
            /* Estilo para la pequeña flecha del menú (opcional) */
            QToolButton::menu-button {
                border-left: 1px solid #1a55a3;
                border-top-right-radius: 4px;
                border-bottom-right-radius: 4px;
                width: 16px;
            }
        """)

        # Menú contextual para el botón
        self.menu = QMenu(self)
        self.latest_action = QAction("Latest", self)
        self.select_version_action = QAction("Select version", self)

        self.latest_action.triggered.connect(self._on_latest_triggered)
        self.select_version_action.triggered.connect(self._on_select_version_triggered)

        self.menu.addAction(self.latest_action)
        self.menu.addAction(self.select_version_action)

        self.btn_download.setMenu(self.menu)
        layout.addWidget(self.btn_download)

    def _on_download_clicked(self):
        print(f"Start rest request to download file {self.name}")

    def _on_latest_triggered(self):
        print("'Latest' selected")

    def _on_select_version_triggered(self):
        from views import AssetVersionsWindow

        self.status_window = AssetVersionsWindow(asset_name="Character_Hero_Model_01")

        # 2. Simulate fetching data from a database or API
        mock_fetched_data = [
            {
                "version": 1,
                "status": "Approved",
                "comment": "Looks great!",
                "author": "John Doe",
                "reviewer": "Jane Smith",
            },
            {
                "version": 2,
                "status": "Pending",
                "comment": "",
                "author": "John Doe",
                "reviewer": "",
            },
        ]

        # 3. Load the data using the new method
        self.status_window.set_version_data(mock_fetched_data)

        # 4. Show the window (both will stay visible)
        self.status_window.show()
        self.status_window.activateWindow()
        self.status_window.raise_()
