"""Publish tab: upload local USD layers or export directly from the active DCC host scene."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ...constants import (
    DEFAULT_DEPARTMENTS,
    DEFAULT_VARIANT_NAME,
    DEPARTMENT_VARIANT_SETS,
    PROXY_DECIMATE_RATIO,
    PROXY_ENABLED,
    STUDIO_METERS_PER_UNIT,
    STUDIO_UP_AXIS,
)
from ...core.api_client import AMSApiClient
from ...core.workers import TaskManager
from ...domain import AssetItem
from ...hosts import BaseDCCHost, DCCHostError, detect_host
from ..components.loader import LoadingOverlay

_IMAGE_EXTENSIONS = frozenset(
    {".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff", ".hdr", ".tga", ".bmp", ".webp"}
)


class PublishTab(QWidget):
    """Handles POST /api/v1/assets/{asset_id}/departments/{department_name}/publish."""

    notify = Signal(str, str)
    published = Signal(int, str)  # (asset_id, department_name)

    def __init__(
        self,
        api: AMSApiClient,
        tasks: TaskManager,
        config_provider,
        host: BaseDCCHost | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._api = api
        self._tasks = tasks
        self._config_provider = config_provider
        self._host: BaseDCCHost = host if host is not None else detect_host()
        self._asset: AssetItem | None = None

        self._build_ui()
        self.loader = LoadingOverlay(self)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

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
        form_box.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum
        )
        form = QFormLayout(form_box)
        form.setContentsMargins(14, 18, 14, 14)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.lbl_target = QLabel("No asset selected.")
        self.lbl_target.setMinimumHeight(26)
        form.addRow("Target Asset:", self.lbl_target)

        self.cmb_dept = QComboBox()
        self.cmb_dept.setEditable(True)
        self.cmb_dept.setMinimumHeight(32)
        self.cmb_dept.addItems(list(DEFAULT_DEPARTMENTS))
        self.cmb_dept.currentTextChanged.connect(self._on_department_changed)
        form.addRow("Department:", self.cmb_dept)

        variant_row = QHBoxLayout()
        variant_row.setSpacing(10)
        self.txt_variant = QLineEdit(DEFAULT_VARIANT_NAME)
        self.txt_variant.setMinimumHeight(32)
        self.txt_variant.setPlaceholderText("e.g. default, damaged, night")
        self.lbl_variant_set = QLabel("")
        self.lbl_variant_set.setObjectName("subtitle")
        self.chk_generate_proxy = QCheckBox("Generate proxy (.usdc)")
        self.chk_generate_proxy.setChecked(PROXY_ENABLED)
        self.chk_generate_proxy.setToolTip(
            f"Headless Blender DECIMATE proxy (ratio={PROXY_DECIMATE_RATIO}) for model variants."
        )
        variant_row.addWidget(self.txt_variant, 1)
        variant_row.addWidget(self.lbl_variant_set)
        variant_row.addWidget(self.chk_generate_proxy)
        form.addRow("Variant Name:", variant_row)
        self._on_department_changed(self.cmb_dept.currentText())

        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        self.txt_usd = QLineEdit()
        self.txt_usd.setMinimumHeight(32)
        self.txt_usd.setPlaceholderText("Select .usd, .usda, or .usdc layer...")
        self.txt_usd.textChanged.connect(self._recompute_relative_paths_for_defaults)
        btn_browse = QPushButton("Browse USD...")
        btn_browse.setMinimumHeight(32)
        btn_browse.clicked.connect(self._browse_usd)
        file_row.addWidget(self.txt_usd, 1)
        file_row.addWidget(btn_browse)
        form.addRow("USD Layer File:", file_row)

        self.txt_author = QLineEdit()
        self.txt_author.setMinimumHeight(32)
        form.addRow("Author:", self.txt_author)

        self.txt_comment = QTextEdit()
        self.txt_comment.setMinimumHeight(76)
        self.txt_comment.setMaximumHeight(110)
        self.txt_comment.setPlaceholderText(
            "Publish note (merged into customLayerData / comment without overwriting DCC tags)..."
        )
        form.addRow("Comment:", self.txt_comment)
        root.addWidget(form_box)

        # DCC host export shortcut
        export_title = (
            f"{self._host.host_name} Scene Export Shortcut"
            if self._host.is_dcc
            else "Scene Export Shortcut (DCC Only)"
        )
        host_box = QGroupBox(export_title)
        host_layout = QHBoxLayout(host_box)
        host_layout.setContentsMargins(14, 16, 14, 12)

        self.cmb_export_fmt = QComboBox()
        self.cmb_export_fmt.setMinimumHeight(32)
        self.cmb_export_fmt.addItems(["usda", "usdc", "usd"])
        self.chk_selected = QCheckBox("Selected objects only")
        self.chk_materials = QCheckBox("Export materials && textures")
        self.chk_materials.setChecked(True)

        self.btn_host_export = QPushButton(self._host.export_button_label)
        self.btn_host_export.setMinimumHeight(32)
        self.btn_host_export.setEnabled(self._host.can_export)
        self.btn_host_export.setToolTip(self._host.export_tooltip)
        self.btn_host_export.clicked.connect(self._export_from_host)

        host_layout.addWidget(QLabel("Format:"))
        host_layout.addWidget(self.cmb_export_fmt)
        host_layout.addWidget(self.chk_selected)
        host_layout.addWidget(self.chk_materials)
        host_layout.addStretch()
        host_layout.addWidget(self.btn_host_export)
        root.addWidget(host_box)

        # Optional external dependencies table (editable relative path -> dependency_paths)
        dep_box = QGroupBox("Optional External Dependencies (Textures / UDIMs / Sub-layers)")
        dep_layout = QVBoxLayout(dep_box)
        dep_layout.setContentsMargins(14, 16, 14, 12)

        dep_hint = QLabel(
            "Each row sends <b>dependencies</b> (file) and <b>dependency_paths</b> "
            "(editable POSIX relative path, e.g. <code>textures/albedo.png</code>)."
        )
        dep_hint.setObjectName("subtitle")
        dep_hint.setWordWrap(True)
        dep_layout.addWidget(dep_hint)

        self.tbl_deps = QTableWidget(0, 2)
        self.tbl_deps.setHorizontalHeaderLabels(
            ["Local File", "Relative Path (dependency_paths)"]
        )
        self.tbl_deps.setAlternatingRowColors(True)
        self.tbl_deps.setMinimumHeight(130)
        self.tbl_deps.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_deps.itemChanged.connect(self._on_dep_item_changed)
        header = self.tbl_deps.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        dep_layout.addWidget(self.tbl_deps)

        dep_btns = QHBoxLayout()
        btn_add_deps = QPushButton("Add Files...")
        btn_add_deps.clicked.connect(self._add_dependencies)
        btn_rm_dep = QPushButton("Remove Selected")
        btn_rm_dep.clicked.connect(self._remove_selected_dependency)
        btn_clear_deps = QPushButton("Clear All")
        btn_clear_deps.clicked.connect(lambda: self.tbl_deps.setRowCount(0))
        dep_btns.addWidget(btn_add_deps)
        dep_btns.addWidget(btn_rm_dep)
        dep_btns.addWidget(btn_clear_deps)
        dep_btns.addStretch()
        dep_layout.addLayout(dep_btns)
        root.addWidget(dep_box)

        # Submit button & response output
        action_row = QHBoxLayout()
        action_row.addStretch()
        self.btn_publish = QPushButton("Validate && Publish Version")
        self.btn_publish.setObjectName("primary")
        self.btn_publish.setMinimumHeight(36)
        self.btn_publish.setMinimumWidth(220)
        self.btn_publish.clicked.connect(self._publish)
        action_row.addWidget(self.btn_publish)
        root.addLayout(action_row)

        self.txt_result = QTextEdit()
        self.txt_result.setReadOnly(True)
        self.txt_result.setMinimumHeight(120)
        self.txt_result.setPlaceholderText(
            "Server validation & publish response will appear here..."
        )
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

    def _on_department_changed(self, dept: str) -> None:
        key = dept.strip().lower()
        variant_set = DEPARTMENT_VARIANT_SETS.get(key)
        if variant_set:
            self.lbl_variant_set.setText(f"VariantSet: <b>{variant_set}</b>")
        else:
            self.lbl_variant_set.setText("LIVRPS layer (no VariantSet)")
        is_model = key == "model"
        self.chk_generate_proxy.setEnabled(is_model)
        self.chk_generate_proxy.setChecked(is_model and PROXY_ENABLED)

    def _compute_relative_path(self, dep_path_str: str) -> str:
        dep_path = Path(dep_path_str)
        usd_text = self.txt_usd.text().strip()
        if usd_text:
            usd_parent = Path(usd_text).resolve().parent
            try:
                return dep_path.resolve().relative_to(usd_parent).as_posix()
            except ValueError:
                pass
        if dep_path.suffix.lower() in _IMAGE_EXTENSIONS:
            return f"textures/{dep_path.name}"
        return dep_path.name

    def _on_dep_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 1:
            self.tbl_deps.blockSignals(True)
            item.setData(Qt.ItemDataRole.UserRole, True)
            self.tbl_deps.blockSignals(False)

    def _recompute_relative_paths_for_defaults(self) -> None:
        self.tbl_deps.blockSignals(True)
        for row in range(self.tbl_deps.rowCount()):
            local_item = self.tbl_deps.item(row, 0)
            rel_item = self.tbl_deps.item(row, 1)
            if local_item is None or rel_item is None:
                continue
            if rel_item.data(Qt.ItemDataRole.UserRole) is not True:
                rel_item.setText(self._compute_relative_path(local_item.text()))
        self.tbl_deps.blockSignals(False)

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
        existing = {
            self.tbl_deps.item(r, 0).text()
            for r in range(self.tbl_deps.rowCount())
            if self.tbl_deps.item(r, 0) is not None
        }
        self.tbl_deps.blockSignals(True)
        for path in paths:
            if path in existing:
                continue
            row = self.tbl_deps.rowCount()
            self.tbl_deps.insertRow(row)

            file_item = QTableWidgetItem(path)
            file_item.setFlags(file_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            file_item.setToolTip(path)
            self.tbl_deps.setItem(row, 0, file_item)

            rel_item = QTableWidgetItem(self._compute_relative_path(path))
            rel_item.setToolTip("Editable POSIX relative path sent as dependency_paths.")
            self.tbl_deps.setItem(row, 1, rel_item)
        self.tbl_deps.blockSignals(False)

    def _remove_selected_dependency(self) -> None:
        rows = sorted(
            {idx.row() for idx in self.tbl_deps.selectedIndexes()},
            reverse=True,
        )
        for row in rows:
            self.tbl_deps.removeRow(row)

    def _collect_dependencies(self) -> tuple[list[str], list[str]]:
        local_paths: list[str] = []
        rel_paths: list[str] = []
        for row in range(self.tbl_deps.rowCount()):
            local_item = self.tbl_deps.item(row, 0)
            rel_item = self.tbl_deps.item(row, 1)
            if local_item is None:
                continue
            local = local_item.text().strip()
            if not local:
                continue
            rel = (
                rel_item.text().strip().replace("\\", "/")
                if rel_item is not None and rel_item.text().strip()
                else self._compute_relative_path(local)
            )
            while rel.startswith("./"):
                rel = rel[2:]
            local_paths.append(local)
            rel_paths.append(rel or Path(local).name)
        return local_paths, rel_paths

    def _export_from_host(self) -> None:
        ext = self.cmb_export_fmt.currentText().lower().lstrip(".")
        stem = (
            self._host.get_current_scene_name()
            or (self._asset.name if self._asset else "untitled_export")
        )
        dest = Path(tempfile.gettempdir()) / "usd_ams_exports" / f"{stem}.{ext}"
        try:
            ok = self._host.export_usd(
                str(dest),
                options={
                    "selected_only": self.chk_selected.isChecked(),
                    "export_materials": self.chk_materials.isChecked(),
                    "export_textures": self.chk_materials.isChecked(),
                    "relative_paths": True,
                },
            )
            if ok:
                self.txt_usd.setText(str(dest))
                self.notify.emit(
                    f"Exported {self._host.host_name} scene to {dest.name}", "ok"
                )
            else:
                self.notify.emit(
                    f"{self._host.host_name} export is not available or was cancelled.",
                    "warn",
                )
        except DCCHostError as exc:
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

        deps, dep_rel_paths = self._collect_dependencies()
        comment = self.txt_comment.toPlainText().strip() or None
        variant_name = self.txt_variant.text().strip() or DEFAULT_VARIANT_NAME
        generate_proxy = (
            self.chk_generate_proxy.isEnabled() and self.chk_generate_proxy.isChecked()
        )
        asset_id = self._asset.id

        self.btn_publish.setEnabled(False)
        self.loader.show_loading(
            f"Validating & publishing {Path(usd_file).name} to {dept} ({variant_name})..."
        )
        self._tasks.run(
            self._api.publish_version,
            asset_id,
            dept,
            usd_file,
            author=author,
            comment=comment,
            variant_name=variant_name,
            generate_proxy=generate_proxy,
            dependency_paths=deps,
            dependency_relative_paths=dep_rel_paths,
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
        self.tbl_deps.setRowCount(0)
        self.published.emit(asset_id, dept)

    def _on_publish_error(self, exc: Exception) -> None:
        self.txt_result.setPlainText(f"PUBLISH FAILED:\n{exc}")
        self.notify.emit(str(exc), "err")
