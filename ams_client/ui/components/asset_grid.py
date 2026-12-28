"""Searchable, type-filterable, paginated asset browser grid."""

from __future__ import annotations

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...constants import ELEMENTS_PER_PAGE, GRID_COLUMNS
from ...domain import AssetItem
from .asset_card import AssetCardWidget
from .pagination import PaginationWidget


class AssetGridWidget(QWidget):
    """Left-hand asset browser supporting live search, type chips, and pagination."""

    asset_selected = Signal(object)

    def __init__(
        self,
        *,
        columns: int = GRID_COLUMNS,
        page_size: int = ELEMENTS_PER_PAGE,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._columns = columns
        self._page_size = page_size
        self._assets: list[AssetItem] = []
        self._filtered: list[AssetItem] = []
        self._selected_id: int | None = None
        self._active_type: str | None = None
        self._current_page = 1
        self._type_buttons: dict[str | None, QPushButton] = {}
        self._cards: dict[int, AssetCardWidget] = {}

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search assets by name or ID...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filters)
        layout.addWidget(self.search_input)

        # Horizontal filter chip bar
        self.chip_container = QWidget()
        self.chip_layout = QHBoxLayout(self.chip_container)
        self.chip_layout.setContentsMargins(0, 0, 0, 0)
        self.chip_layout.setSpacing(6)
        self.chip_layout.addStretch()

        chip_scroll = QScrollArea()
        chip_scroll.setWidgetResizable(True)
        chip_scroll.setFixedHeight(34)
        chip_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        chip_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        chip_scroll.setWidget(self.chip_container)
        layout.addWidget(chip_scroll)

        self.lbl_count = QLabel("0 assets")
        self.lbl_count.setObjectName("subtitle")
        layout.addWidget(self.lbl_count)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid_layout = QGridLayout(self.grid_host)
        self.grid_layout.setSpacing(10)
        self.grid_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self.scroll.setWidget(self.grid_host)
        layout.addWidget(self.scroll, 1)

        self.pagination = PaginationWidget()
        self.pagination.page_changed.connect(self._on_page_changed)
        layout.addWidget(self.pagination)

    def set_data(self, assets: list[AssetItem], asset_types: list[str]) -> None:
        self._assets = list(assets)
        merged_types = list(
            dict.fromkeys([*asset_types, *(a.asset_type for a in self._assets if a.asset_type)])
        )
        self._rebuild_type_chips(merged_types)
        self._apply_filters()

    def set_selected_asset(self, asset_id: int | None) -> None:
        self._selected_id = asset_id
        for card_id, card in self._cards.items():
            card.set_selected(card_id == asset_id)

    def _rebuild_type_chips(self, types: list[str]) -> None:
        while self.chip_layout.count():
            item = self.chip_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._type_buttons.clear()

        def _make_chip(label: str, value: str | None) -> QPushButton:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(self._active_type == value)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { font-size: 10px; font-weight: 600; padding: 3px 9px; "
                "border-radius: 10px; background: #262b33; border: 1px solid #3c4452; }"
                "QPushButton:checked { background: #2a75d3; border-color: #2a75d3; color: #fff; }"
            )
            btn.clicked.connect(lambda _checked=False, v=value: self._select_type(v))
            self._type_buttons[value] = btn
            return btn

        self.chip_layout.addWidget(_make_chip("ALL", None))
        for asset_type in types:
            self.chip_layout.addWidget(_make_chip(asset_type.upper(), asset_type))
        self.chip_layout.addStretch()

    def _select_type(self, value: str | None) -> None:
        self._active_type = value
        for key, btn in self._type_buttons.items():
            btn.setChecked(key == value)
        self._apply_filters()

    def _apply_filters(self) -> None:
        query = self.search_input.text().strip().lower()
        self._filtered = [
            asset
            for asset in self._assets
            if (
                self._active_type is None
                or asset.asset_type.lower() == self._active_type.lower()
            )
            and (
                not query
                or query in asset.name.lower()
                or query == str(asset.id)
                or query in asset.asset_type.lower()
            )
        ]
        self._current_page = 1
        self.lbl_count.setText(
            f"{len(self._filtered)} of {len(self._assets)} assets"
        )
        self._render_page()

    def _on_page_changed(self, page: int) -> None:
        self._current_page = page
        self._render_page()

    def _render_page(self) -> None:
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards.clear()

        total_pages = max(1, math.ceil(len(self._filtered) / self._page_size))
        self._current_page = min(self._current_page, total_pages)
        start = (self._current_page - 1) * self._page_size
        page_items = self._filtered[start : start + self._page_size]

        if not page_items:
            empty = QLabel("No assets match the current filter.")
            empty.setObjectName("subtitle")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid_layout.addWidget(empty, 0, 0, 1, self._columns)
        else:
            for idx, asset in enumerate(page_items):
                row = idx // self._columns
                col = idx % self._columns
                card = AssetCardWidget(
                    asset, is_selected=(asset.id == self._selected_id)
                )
                card.selected.connect(self._on_card_selected)
                self._cards[asset.id] = card
                self.grid_layout.addWidget(card, row, col)

        self.pagination.update_status(self._current_page, total_pages)

    def _on_card_selected(self, asset: AssetItem) -> None:
        self.set_selected_asset(asset.id)
        self.asset_selected.emit(asset)
