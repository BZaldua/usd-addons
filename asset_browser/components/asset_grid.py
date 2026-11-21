from typing import List

from components import AssetCardWidget
from constants import COLUMN_MAX
from domain import Asset
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QScrollArea, QWidget


class AssetGridWidget(QScrollArea):
    asset_selected = Signal(Asset)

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

    def render(self, page_items: List[Asset]):
        self._clean_grid()
        for idx, asset in enumerate(page_items):
            row = idx // self.column_max
            column = idx % self.column_max
            card = AssetCardWidget(asset)

            card.clicked.connect(self.asset_selected.emit)

            self.grid_layout.addWidget(card, row, column)
