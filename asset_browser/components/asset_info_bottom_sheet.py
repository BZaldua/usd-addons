from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRect, Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class AssetInfoBottomSheet(QWidget):

    def __init__(self, parent: QWidget, sheet_height: int = 280):
        super().__init__(parent)
        self.sheet_height = sheet_height
        self.hide()

        self.overlay = QWidget(self)
        self.overlay.setStyleSheet("background-color: rgba(0, 0, 0, 140);")
        self.overlay.mousePressEvent = lambda event: self.close_sheet()

        self.sheet = QFrame(self)
        self.sheet.setStyleSheet("""
            QFrame {
                background-color: #2b2b2b;
                border-top-left-radius: 16px;
                border-top-right-radius: 16px;
                color: white;
            }
        """)

        self.sheet_layout = QVBoxLayout(self.sheet)
        self.sheet_layout.setContentsMargins(24, 16, 24, 24)

        header = QHBoxLayout()
        self.lbl_title = QLabel("Selected Asset Info")
        self.lbl_title.setStyleSheet("font-size: 18px; font-weight: bold;")

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(30, 30)
        btn_close.setStyleSheet(
            "background: transparent; font-size: 16px; border: none;"
        )
        btn_close.clicked.connect(self.close_sheet)

        header.addWidget(self.lbl_title)
        header.addStretch()
        header.addWidget(btn_close)
        self.sheet_layout.addLayout(header)
        self.sheet_layout.addStretch()

        self._setup_table()
        self.sheet_layout.addWidget(self.table)

        self.anim = QPropertyAnimation(self.sheet, b"geometry")
        self.anim.setDuration(250)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        parent.installEventFilter(self)

    def _setup_table(self):
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Version", "Status", "Actions"])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Estilos integrados con el BottomSheet oscuro
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #232323;
                border: 1px solid #3c3c3c;
                border-radius: 8px;
                gridline-color: #383838;
                color: white;
            }
            QHeaderView::section {
                background-color: #333333;
                color: #cccccc;
                font-weight: bold;
                padding: 6px;
                border: none;
                border-bottom: 1px solid #444444;
            }
            QTableWidget::item {
                padding: 4px;
            }
        """)

    def populate_table(self, versions_data: list):
        """Rellena la tabla con una lista de tuplas/dicts: [(version, status, color_hex), ...]"""
        self.table.setRowCount(len(versions_data))

        for row, (version, status, color_hex) in enumerate(versions_data):
            # 1. Version (numérico)
            item_version = QTableWidgetItem()
            item_version.setData(Qt.ItemDataRole.DisplayRole, version)
            item_version.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, item_version)

            # 2. Status (texto con color)
            item_status = QTableWidgetItem(status)
            item_status.setForeground(QBrush(QColor(color_hex)))
            item_status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            font = item_status.font()
            font.setBold(True)
            item_status.setFont(font)
            self.table.setItem(row, 1, item_status)

            # 3. Actions (botones Get y + Info)
            btn_container = QWidget()
            btn_container.setStyleSheet("background: transparent;")
            btn_layout = QHBoxLayout(btn_container)
            btn_layout.setContentsMargins(6, 2, 6, 2)
            btn_layout.setSpacing(6)

            btn_get = QPushButton("Get")
            btn_info = QPushButton("+ Info")

            btn_get.setStyleSheet("""
                QPushButton {
                    background-color: #1976D2;
                    color: white;
                    border-radius: 4px;
                    padding: 4px 10px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #1E88E5; }
            """)
            btn_info.setStyleSheet("""
                QPushButton {
                    background-color: #424242;
                    color: white;
                    border-radius: 4px;
                    padding: 4px 10px;
                }
                QPushButton:hover { background-color: #555555; }
            """)

            btn_get.clicked.connect(
                lambda checked=False, v=version: self._on_get_clicked(v)
            )
            btn_info.clicked.connect(
                lambda checked=False, v=version: self._on_info_clicked(v)
            )

            btn_layout.addWidget(btn_get)
            btn_layout.addWidget(btn_info)

            self.table.setCellWidget(row, 2, btn_container)
            self.table.setRowHeight(row, 38)

    def _on_get_clicked(self, version):
        print(f"[{self.lbl_title.text()}] Get version: {version}")

    def _on_info_clicked(self, version):
        print(f"[{self.lbl_title.text()}] + Info version: {version}")

    def eventFilter(self, obj, event):
        if obj == self.parent() and event.type() == QEvent.Type.Resize:
            self._update_geometry(is_open=self.isVisible())
        return super().eventFilter(obj, event)

    def _update_geometry(self, is_open: bool):
        parent_rect = self.parent().rect()
        self.setGeometry(parent_rect)
        self.overlay.setGeometry(parent_rect)

        w = parent_rect.width()
        h = parent_rect.height()
        y_pos = h - self.sheet_height if is_open else h
        self.sheet.setGeometry(0, y_pos, w, self.sheet_height)

    def open_sheet(self, asset_data: dict):
        self.lbl_title.setText(asset_data.get("name", "Asset"))

        # Cargar versiones desde asset_data o usar datos de ejemplo por defecto
        versions = asset_data.get(
            "versions",
            [
                (1.0, "Obsolete", "#EF5350"),
                (2.0, "Stable", "#66BB6A"),
                (2.1, "Latest", "#42A5F5"),
            ],
        )
        self.populate_table(versions)

        self._update_geometry(is_open=False)
        self.raise_()
        self.show()

        w = self.width()
        h = self.height()
        self.anim.stop()
        self.anim.setStartValue(QRect(0, h, w, self.sheet_height))
        self.anim.setEndValue(QRect(0, h - self.sheet_height, w, self.sheet_height))
        self.anim.start()

    def close_sheet(self):
        w = self.width()
        h = self.height()
        self.anim.stop()
        self.anim.setStartValue(self.sheet.geometry())
        self.anim.setEndValue(QRect(0, h, w, self.sheet_height))
        self.anim.finished.connect(self._on_close_finished)
        self.anim.start()

    def _on_close_finished(self):
        self.anim.finished.disconnect(self._on_close_finished)
        self.hide()
