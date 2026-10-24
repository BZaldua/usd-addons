from components import AssetCardWidget
from constants import COLUMN_MAX
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QScrollArea, QWidget


class AssetGridWidget(QScrollArea):
    def __init__(self, column_max=COLUMN_MAX, spacing=15, parent=None):
        super().__init__(parent)
        self.column_max = column_max
        self.setWidgetResizable(True)
        self.setStyleSheet("border: none; background-color: #222222;")

        self.contenedor_grid = QWidget()
        self.grid_layout = QGridLayout(self.contenedor_grid)
        self.grid_layout.setSpacing(spacing)
        self.grid_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self.setWidget(self.contenedor_grid)

    def _clean_grid(self):
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def render(self, page_items):
        self._clean_grid()
        card_count = 0

        for asset_data in page_items:
            asset_name = asset_data.get("name", "")
            departments = asset_data.get("departments", [])

            if not departments:
                row = card_count // self.column_max
                column = card_count % self.column_max
                self._add_card(row, column, asset_name)
                card_count += 1
                continue

            for department in departments:
                row = card_count // self.column_max
                column = card_count % self.column_max

                department_name = department.get("name", "")
                versions = department.get("versions", [])
                review_status = ""

                if versions:
                    latest_version = versions[-1]
                    review_status = latest_version.get("review", {}).get("status", "")

                self._add_card(row, column, asset_name, department_name, review_status)
                card_count += 1

    def _add_card(
        self,
        row: int,
        column: int,
        asset_name: str,
        asset_department: str = "",
        asset_latests_review_status: str = "",
    ) -> None:
        card = AssetCardWidget(
            asset_name, asset_department, asset_latests_review_status
        )
        self.grid_layout.addWidget(card, row, column)
