"""Studio asset card widget for the paginated browser grid."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...domain import AssetItem


class AssetCardWidget(QFrame):
    selected = Signal(object)

    def __init__(
        self,
        asset: AssetItem,
        *,
        is_selected: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.asset = asset
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(166, 132)
        self.setToolTip(f"{asset.name} ({asset.asset_type}) — ID #{asset.id}")
        self.set_selected(is_selected)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        header = QHBoxLayout()
        lbl_type = QLabel(asset.asset_type.upper())
        lbl_type.setStyleSheet(
            "background-color: #2f3b52; color: #9ec1ff; font-size: 9px; "
            "font-weight: 700; padding: 2px 6px; border-radius: 3px;"
        )
        lbl_id = QLabel(f"#{asset.id}")
        lbl_id.setStyleSheet("color: #7d8798; font-size: 10px;")
        header.addWidget(lbl_type)
        header.addStretch()
        header.addWidget(lbl_id)
        layout.addLayout(header)

        self.lbl_thumb = QLabel(asset.name[:2].upper())
        self.lbl_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_thumb.setFixedHeight(52)
        self.lbl_thumb.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.lbl_thumb.setStyleSheet(
            "background-color: #16191d; color: #5b6577; font-size: 18px; "
            "font-weight: 700; border-radius: 4px; border: 1px solid #2b313c;"
        )
        layout.addWidget(self.lbl_thumb)

        self.lbl_name = QLabel(asset.name)
        self.lbl_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_name.setWordWrap(True)
        self.lbl_name.setStyleSheet("font-weight: 600; color: #f0f3f8;")
        layout.addWidget(self.lbl_name)

    def set_thumbnail(self, pixmap: QPixmap) -> None:
        if not pixmap.isNull():
            scaled = pixmap.scaled(
                self.lbl_thumb.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.lbl_thumb.setPixmap(scaled)

    def set_selected(self, selected: bool) -> None:
        border = "#3b82f6" if selected else "#303640"
        bg = "#253042" if selected else "#23272e"
        self.setStyleSheet(
            f"AssetCardWidget {{ background-color: {bg}; border: 1px solid {border}; "
            "border-radius: 6px; }"
            "AssetCardWidget:hover { border-color: #5b9dff; background-color: #29313d; }"
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self.selected.emit(self.asset)
        super().mousePressEvent(event)
