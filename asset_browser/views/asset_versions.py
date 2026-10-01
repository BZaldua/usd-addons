from constants import STATUS_COLORS
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class AssetVersionsWindow(QWidget):
    def __init__(self, asset_name: str):
        super().__init__()

        self.setWindowTitle("Asset Version Selector")
        self.resize(900, 450)

        # 1. Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # 2. Scroll Area setup
        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        main_layout.addWidget(scroll_area)

        content_widget = QWidget()
        scroll_area.setWidget(content_widget)

        content_layout = QVBoxLayout(content_widget)

        # 3. Top Label (Asset Name)
        self.label_asset = QLabel(asset_name, self)
        font = QFont("Arial", 16, QFont.Bold)
        self.label_asset.setFont(font)
        self.label_asset.setAlignment(Qt.AlignmentFlag.AlignLeft)
        content_layout.addWidget(self.label_asset)

        # 4. Table Setup
        self.table = QTableWidget(self)
        column_headers = [
            "Version",
            "Status",
            "Review comment",
            "Author",
            "Reviewer",
            "Actions",
        ]
        self.table.setColumnCount(len(column_headers))
        self.table.setHorizontalHeaderLabels(column_headers)

        self.table.verticalHeader().setVisible(False)

        # Column resizing configuration
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )  # Status custom cell
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )  # Review comment stretches
        header.setSectionResizeMode(
            5, QHeaderView.ResizeMode.ResizeToContents
        )  # Actions fits button

        content_layout.addWidget(self.table)

    def set_version_data(self, data: list):
        """
        Method to populate or update the table data.
        """
        self.table.setRowCount(len(data))

        for row_idx, row_data in enumerate(data):
            version = str(row_data.get("version", ""))
            status_value = str(row_data.get("status", ""))
            comment = str(row_data.get("comment", ""))
            author = str(row_data.get("author", ""))
            reviewer = str(row_data.get("reviewer", ""))

            # Populate basic text cells
            self.table.setItem(row_idx, 0, QTableWidgetItem(version))
            self.table.setItem(row_idx, 2, QTableWidgetItem(comment))
            self.table.setItem(row_idx, 3, QTableWidgetItem(author))
            self.table.setItem(row_idx, 4, QTableWidgetItem(reviewer))

            color_hex = STATUS_COLORS.get(status_value, "#ffffff")

            # The colored indicator circle
            lbl_status_dot = QLabel()
            lbl_status_dot.setFixedSize(4, 4)
            lbl_status_dot.setStyleSheet(
                f"background-color: {color_hex}; border-radius: 2px;"
            )

            # The status text label next to the circle
            lbl_status_text = QLabel(status_value)
            lbl_status_text.setStyleSheet(
                f"color: {color_hex}; font-weight: 600; font-size: 12px;"
            )

            # Layout container for the status cell (Horizontal layout)
            status_container = QWidget()
            status_layout = QHBoxLayout(status_container)
            status_layout.addWidget(lbl_status_dot)
            status_layout.addWidget(lbl_status_text)
            status_layout.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            status_layout.setContentsMargins(10, 2, 10, 2)
            status_layout.setSpacing(6)  # Space between the dot and the text

            # Set the container widget into the "Status" column (index 1)
            self.table.setCellWidget(row_idx, 1, status_container)

            # --- DOWNLOAD BUTTON ---
            btn_download = QPushButton("Download")
            btn_download.setStyleSheet(
                """background-color: #2a75d3; color: white; border-radius: 4px; padding: 6px;"""
            )
            btn_download.clicked.connect(
                lambda checked=False, v=version: self._download_version(v)
            )

            btn_container = QWidget()
            btn_layout = QHBoxLayout(btn_container)
            btn_layout.addWidget(btn_download)
            btn_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            btn_layout.setContentsMargins(5, 2, 5, 2)

            self.table.setCellWidget(row_idx, 5, btn_container)

    def _download_version(self, version_num: str):
        """Action triggered when a download button is clicked."""
        print(f"Triggering download for Version: {version_num}")
