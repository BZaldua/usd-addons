from components import AssetCardWidget
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QScrollArea, QWidget


class AssetGridWidget(QScrollArea):
    def __init__(self, column_max=5, spacing=15, parent=None):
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
        for indice, datos_asset in enumerate(page_items):
            fila = indice // self.column_max
            columna = indice % self.column_max

            tarjeta = AssetCardWidget(
                datos_asset["nombre"], datos_asset["tag"], datos_asset["status"]
            )
            self.grid_layout.addWidget(tarjeta, fila, columna)
