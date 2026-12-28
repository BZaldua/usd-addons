"""Publish tab: upload local USD layers or export directly from active Blender scene."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ...blender.bridge import (
    BlenderBridgeError,
    export_current_scene_to_usd,
    is_blender_available,
)
from ...constants import DEFAULT_DEPARTMENTS, STUDIO_METERS_PER_UNIT, STUDIO_UP_AXIS
from ...core.api_client import AMSApiClient
from ...core.workers import TaskManager
from ...domain import AssetItem
from ..components.loader import LoadingOverlay


class PublishTab(QWidget):
    """Handles POST /api/v1/assets/{asset_id}/departments/{department_name}/publish."""

    notify = Signal(str, str)
    published = Signal(int, str)  # (asset_id, department_name)

    def __init__(
        self,
        api: AMSApiClient,
        tasks: TaskManager,
        config_provider,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._api = api
        self._tasks = tasks
        self._config_provider = config_provider
        self._asset: AssetItem | None = None

        self._build_ui()
        self.loader = LoadingOverlay(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        # Studio USD standard reminder
        hint = QLabel(
            f"Pipeline standards enforced by server: "
            f"<b>defaultPrim</b> required | <b>upAxis={STUDIO_UP_AXIS}</b> | "
            f"<b>metersPerUnit={STUDIO_METERS_PER_UNIT}</b> | "
            f"portable relative asset paths."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            "background-color: #1f2b3d; color: #b9d4ff; padding: 8px 12px; "
            "border: 1px solid #30496b; border-radius: 5px; font-size: 11px;"
        )
        root.addWidget(hint)

        form_box = QGroupBox("Publish New Department Version")
        form = QFormLayout(form_box)

        self.lbl_target = QLabel("No asset selected.")
        form.addRow("Target Asset:", self.lbl_target)

        self.cmb_dept = QComboBox()
        self.cmb_dept.setEditable(True)
        self.cmb_dept.addItems(list(DEFAULT_DEPARTMENTS))
        form.addRow("Department:", self.cmb_dept)

        file_row = QHBoxLayout()
        self.txt_usd = QLineEdit()
        self.txt_usd.setPlaceholderText("Select .usd, .usda, or .usdc layer...")
        btn_browse = QPushButton("Browse USD...")
        btn_browse.clicked.connect(self._browse_usd)
        file_row.addWidget(self.txt_usd, 1)
        file_row.addWidget(btn_browse)
        form.addRow("USD Layer File:", file_row)

        self.txt_author = QLineEdit()
        form.addRow("Author:", self.txt_author)

        self.txt_comment = QTextEdit()
        self.txt_comment.setFixedHeight(68)
        self.txt_comment.setPlaceholderText(
            "Publish note (merged into customLayerData / comment without overwriting DCC tags)..."
        )
        form.addRow("Comment:", self.txt_comment)
        root.addWidget(form_box)

        # Blender export shortcut
        blender_box = QGroupBox("Blender Scene Export Shortcut")
        blender_layout = QHBoxLayout(blender_box)

        self.cmb_export_fmt = QComboBox()
        self.cmb_export_fmt.addItems(["usda", "usdc", "usd"])
        self.chk_selected = QCheckBox("Selected objects only")
        self.chk_materials = QCheckBox("Export materials & textures")
        self.chk_materials.setChecked(True)

        self.btn_blender_export = QPushButton("Export Active Scene to USD")
        self.btn_blender_export.setEnabled(is_blender_available())
        if not is_blender_available():
            self.btn_blender_export.setToolTip(
                "Available when launched inside Blender (bpy)."
            )
        self.btn_blender_export.clicked.connect(self._export_from_blender)

        blender_layout.addWidget(QLabel("Format:"))
        blender_layout.addWidget(self.cmb_export_fmt)
        blender_layout.addWidget(self.chk_selected)
        blender_layout.addWidget(self.chk_materials)
        blender_layout.addStretch()
        blender_layout.addWidget(self.btn_blender_export)
        root.addWidget(blender_box)

        # Optional external dependencies list
        dep_box = QGroupBox("Optional External Dependencies (Textures / UDIMs / Sub-layers)")
        dep_layout = QVBoxLayout(dep_box)
        self.list_deps = QListWidget()
        self.list_deps.setMaximumHeight(110)
        dep_layout.addWidget(self.list_deps)

        dep_btns = QHBoxLayout()
        btn_add_deps = QPushButton("Add Files...")
        btn_add_deps.clicked.connect(self._add_dependencies)
        btn_rm_dep = QPushButton("Remove Selected")
        btn_rm_dep.clicked.connect(self._remove_selected_dependency)
        btn_clear_deps = QPushButton("Clear All")
        btn_clear_deps.clicked.connect(self.list_deps.clear)
        dep_btns.addWidget(btn_add_deps)
        dep_btns.addWidget(btn_rm_dep)
        dep_btns.addWidget(btn_clear_deps)
        dep_btns.addStretch()
        dep_layout.addLayout(dep_btns)
        root.addWidget(dep_box)

        # Submit button & response output
        action_row = QHBoxLayout()
        action_row.addStretch()
        self.btn_publish = QPushButton("Validate & Publish Version")
        self.btn_publish.setObjectName("primary")
        self.btn_publish.setMinimumWidth(220)
        self.btn_publish.clicked.connect(self._publish)
        action_row.addWidget(self.btn_publish)
        root.addLayout(action_row)

        self.txt_result = QTextEdit()
        self.txt_result.setReadOnly(True)
        self.txt_result.setPlaceholderText("Server validation & publish response will appear here...")
        root.addWidget(self.txt_result, 1)

    def set_asset(self, asset: AssetItem) -> None:
        self._asset = asset
        self.lbl_target.setText(f"<b>{asset.name}</b> ({asset.asset_type}) — ID #{asset.id}")
        self.txt_author.setText(self._config_provider().author)
        self.txt_result.clear()

    def set_departments(self, departments: list[str]) -> None:
        current = self.cmb_dept.currentText()
        merged = list(dict.fromkeys([*departments, *DEFAULT_DEPARTMENTS]))
        self.cmb_dept.clear()
        self.cmb_dept.addItems(merged)
        if current in merged:
            self.cmb_dept.setCurrentText(current)

    def _browse_usd(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select USD Layer",
            "",
            "USD Files (*.usd *.usda *.usdc);;All Files (*)",
        )
        if path:
            self.txt_usd.setText(path)

    def _add_dependencies(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Add External Dependencies")
        existing = {self.list_deps.item(i).text() for i in range(self.list_deps.count())}
        for path in paths:
            if path not in existing:
                self.list_deps.addItem(path)

    def _remove_selected_dependency(self) -> None:
        for item in self.list_deps.selectedItems():
            self.list_deps.takeItem(self.list_deps.row(item))

    def _export_from_blender(self) -> None:
        try:
            dest = export_current_scene_to_usd(
                usd_format=self.cmb_export_fmt.currentText(),
                selected_only=self.chk_selected.isChecked(),
                export_materials=self.chk_materials.isChecked(),
                export_textures=self.chk_materials.isChecked(),
                relative_paths=True,
            )
            self.txt_usd.setText(str(dest))
            self.notify.emit(f"Exported Blender scene to {dest.name}", "ok")
        except BlenderBridgeError as exc:
            self.notify.emit(str(exc), "err")

    def _publish(self) -> None:
        if self._asset is None:
            self.notify.emit("Select an asset first.", "warn")
            return
        dept = self.cmb_dept.currentText().strip()
        usd_file = self.txt_usd.text().strip()
        author = self.txt_author.text().strip()
        if not dept:
            self.notify.emit("Department name is required.", "warn")
            return
        if not usd_file or not Path(usd_file).is_file():
            self.notify.emit("Select an existing .usd / .usda / .usdc file.", "warn")
            return
        if not author:
            self.notify.emit("Author name is required.", "warn")
            return

        deps = [self.list_deps.item(i).text() for i in range(self.list_deps.count())]
        comment = self.txt_comment.toPlainText().strip() or None
        asset_id = self._asset.id

        self.btn_publish.setEnabled(False)
        self.loader.show_loading(f"Validating & publishing {Path(usd_file).name} to {dept}...")
        self._tasks.run(
            self._api.publish_version,
            asset_id,
            dept,
            usd_file,
            author=author,
            comment=comment,
            dependency_paths=deps,
            on_success=lambda res: self._on_published(asset_id, dept, res),
            on_error=self._on_publish_error,
            on_finished=lambda: (
                self.loader.hide_loading(),
                self.btn_publish.setEnabled(True),
            ),
        )

    def _on_published(self, asset_id: int, dept: str, response: dict) -> None:
        self.txt_result.setPlainText(json.dumps(response, indent=2))
        ver = response.get("version_number")
        label = f"v{int(ver):03d}" if ver is not None else "new version"
        self.notify.emit(f"Published {label} to '{dept}' successfully.", "ok")
        self.txt_comment.clear()
        self.list_deps.clear()
        self.published.emit(asset_id, dept)

    def _on_publish_error(self, exc: Exception) -> None:
        self.txt_result.setPlainText(f"PUBLISH FAILED:\n{exc}")
        self.notify.emit(str(exc), "err")
