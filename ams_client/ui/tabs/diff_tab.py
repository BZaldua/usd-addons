"""USD Version Diff & Side-by-Side Comparison tab (/diff and /diff/image)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...constants import STATUS_COLORS
from ...core.api_client import AMSApiClient
from ...core.cache import LocalCacheManager
from ...core.workers import TaskManager
from ...domain import AssetItem, DiffResult
from ...exceptions import AMSNotFoundError
from ..components.loader import LoadingOverlay
from ..components.status_badge import StatusBadge


class DiffTab(QWidget):
    """Compares two master assemblies or department versions (geometry, prims, materials, PNG)."""

    notify = Signal(str, str)

    def __init__(
        self,
        api: AMSApiClient,
        tasks: TaskManager,
        cache: LocalCacheManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._api = api
        self._tasks = tasks
        self._cache = cache
        self._asset: AssetItem | None = None
        self._last_png_bytes: bytes = b""
        self._last_pixmap: QPixmap | None = None

        self._build_ui()
        self.loader = LoadingOverlay(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Controls bar
        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Branch:"))
        self.cmb_dept = QComboBox()
        self.cmb_dept.addItem("Master Assembly", "")
        self.cmb_dept.setMinimumWidth(145)
        ctrl.addWidget(self.cmb_dept)

        ctrl.addWidget(QLabel("Base:"))
        self.spin_v1 = QSpinBox()
        self.spin_v1.setRange(1, 9999)
        self.spin_v1.setPrefix("v")
        self.spin_v1.setValue(1)
        ctrl.addWidget(self.spin_v1)

        ctrl.addWidget(QLabel("Target:"))
        self.spin_v2 = QSpinBox()
        self.spin_v2.setRange(1, 9999)
        self.spin_v2.setPrefix("v")
        self.spin_v2.setValue(2)
        ctrl.addWidget(self.spin_v2)

        self.chk_tree = QCheckBox("include_tree")
        self.chk_tree.setChecked(True)
        ctrl.addWidget(self.chk_tree)

        self.chk_image = QCheckBox("include_image")
        self.chk_image.setChecked(True)
        ctrl.addWidget(self.chk_image)

        ctrl.addWidget(QLabel("Variants:"))
        self.txt_variants = QLineEdit()
        self.txt_variants.setPlaceholderText("geo:damaged,shading:night")
        self.txt_variants.setMinimumWidth(165)
        self.txt_variants.setToolTip(
            "Optional active VariantSet selections (?variants=set:variant,...)."
        )
        ctrl.addWidget(self.txt_variants)

        ctrl.addStretch()
        self.btn_compare = QPushButton("Compare Versions")
        self.btn_compare.setObjectName("primary")
        self.btn_compare.clicked.connect(self._run_diff)
        ctrl.addWidget(self.btn_compare)
        root.addLayout(ctrl)

        # KPI delta row
        kpi_row = QHBoxLayout()
        self.kpi_verts = self._make_kpi("Vertex Delta", "0")
        self.kpi_polys = self._make_kpi("Polygon Delta", "0")
        self.kpi_added = self._make_kpi("Added Prims", "0")
        self.kpi_removed = self._make_kpi("Removed Prims", "0")
        self.kpi_mats = self._make_kpi("Material Changes", "0")
        for box in (
            self.kpi_verts,
            self.kpi_polys,
            self.kpi_added,
            self.kpi_removed,
            self.kpi_mats,
        ):
            kpi_row.addWidget(box)
        root.addLayout(kpi_row)

        # Content tabs
        subtabs = QTabWidget()
        root.addWidget(subtabs, 1)

        # Side-by-side PNG tab
        img_page = QWidget()
        img_layout = QVBoxLayout(img_page)

        img_bar = QHBoxLayout()
        img_bar.addWidget(QLabel("Image Source:"))
        self.badge_source = StatusBadge("unavailable")
        img_bar.addWidget(self.badge_source)
        self.lbl_img_note = QLabel("Run a comparison to inspect the side-by-side PNG.")
        self.lbl_img_note.setObjectName("subtitle")
        img_bar.addWidget(self.lbl_img_note, 1)

        self.btn_fetch_img = QPushButton("Reload Image")
        self.btn_fetch_img.clicked.connect(self._fetch_diff_image)
        self.btn_save_img = QPushButton("Save PNG...")
        self.btn_save_img.setEnabled(False)
        self.btn_save_img.clicked.connect(self._save_png)
        img_bar.addWidget(self.btn_fetch_img)
        img_bar.addWidget(self.btn_save_img)
        img_layout.addLayout(img_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.lbl_image = QLabel("No side-by-side image loaded.")
        self.lbl_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_image.setStyleSheet(
            "background-color: #121418; border: 1px solid #2e343e; color: #7d8798;"
        )
        scroll.setWidget(self.lbl_image)
        img_layout.addWidget(scroll, 1)
        subtabs.addTab(img_page, "Side-by-Side Comparison PNG")

        # Mesh deltas tab
        mesh_page = QWidget()
        mesh_layout = QVBoxLayout(mesh_page)
        self.tbl_meshes = QTableWidget(0, 6)
        self.tbl_meshes.setHorizontalHeaderLabels(
            ["Mesh Prim", "Status", "Verts v1→v2", "Δ Verts", "Polys v1→v2", "Δ Polys"]
        )
        self.tbl_meshes.setAlternatingRowColors(True)
        self.tbl_meshes.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        mh = self.tbl_meshes.horizontalHeader()
        mh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for idx in range(1, 6):
            mh.setSectionResizeMode(idx, QHeaderView.ResizeMode.ResizeToContents)
        mesh_layout.addWidget(self.tbl_meshes)
        subtabs.addTab(mesh_page, "Mesh Deltas")

        # Prim tree changes tab
        prim_page = QWidget()
        prim_layout = QVBoxLayout(prim_page)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        tree_box = QGroupBox("Hierarchical Prim Tree Diff")
        t_layout = QVBoxLayout(tree_box)
        self.tree_prims = QTreeWidget()
        self.tree_prims.setHeaderLabels(["Prim Path", "Change", "Type"])
        self.tree_prims.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        t_layout.addWidget(self.tree_prims)
        splitter.addWidget(tree_box)

        flat_box = QGroupBox("Flat Prim Summary (added / removed / type_changed)")
        f_layout = QVBoxLayout(flat_box)
        self.tbl_prim_flat = QTableWidget(0, 3)
        self.tbl_prim_flat.setHorizontalHeaderLabels(["Change", "Prim Path", "Details"])
        self.tbl_prim_flat.setAlternatingRowColors(True)
        self.tbl_prim_flat.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        fh = self.tbl_prim_flat.horizontalHeader()
        fh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        fh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        fh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        f_layout.addWidget(self.tbl_prim_flat)
        splitter.addWidget(flat_box)
        splitter.setSizes([460, 440])
        prim_layout.addWidget(splitter)
        subtabs.addTab(prim_page, "Prim Tree")

        # Materials & MaterialBindingAPI tab
        mat_page = QWidget()
        mat_layout = QVBoxLayout(mat_page)
        self.tbl_materials = QTableWidget(0, 4)
        self.tbl_materials.setHorizontalHeaderLabels(
            ["Kind", "Status", "Target / Material", "Binding Change"]
        )
        self.tbl_materials.setAlternatingRowColors(True)
        self.tbl_materials.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        mah = self.tbl_materials.horizontalHeader()
        mah.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        mah.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        mah.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        mah.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        mat_layout.addWidget(self.tbl_materials)
        subtabs.addTab(mat_page, "Materials & Bindings")

    @staticmethod
    def _make_kpi(title: str, value: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("panel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)
        lbl_val = QLabel(value)
        lbl_val.setObjectName("kpiValue")
        lbl_title = QLabel(title)
        lbl_title.setObjectName("kpiLabel")
        layout.addWidget(lbl_val)
        layout.addWidget(lbl_title)
        frame._val_label = lbl_val  # type: ignore[attr-defined]
        return frame

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_asset(self, asset: AssetItem) -> None:
        self._asset = asset
        self._last_png_bytes = b""
        self.btn_save_img.setEnabled(False)
        self.lbl_image.clear()
        self.lbl_image.setText("Click 'Compare Versions' to generate/load diff.")

    def set_departments(self, departments: list[str]) -> None:
        prev = self.cmb_dept.currentData()
        self.cmb_dept.clear()
        self.cmb_dept.addItem("Master Assembly", "")
        for dept in departments:
            self.cmb_dept.addItem(f"Department: {dept}", dept)
        idx = self.cmb_dept.findData(prev)
        if idx >= 0:
            self.cmb_dept.setCurrentIndex(idx)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _run_diff(self) -> None:
        if self._asset is None:
            self.notify.emit("Select an asset first.", "warn")
            return
        asset = self._asset
        v1 = self.spin_v1.value()
        v2 = self.spin_v2.value()
        dept = self.cmb_dept.currentData() or None
        variants = self.txt_variants.text().strip() or None
        include_tree = self.chk_tree.isChecked()
        include_image = self.chk_image.isChecked()

        self.btn_compare.setEnabled(False)
        self.loader.show_loading(
            f"Comparing {asset.name} v{v1:03d} vs v{v2:03d}"
            + (f" [{variants}]" if variants else "")
            + "..."
        )
        self._tasks.run(
            self._api.get_diff,
            asset.id,
            v1,
            v2,
            department_name=dept,
            variants=variants,
            include_tree=include_tree,
            include_image=include_image,
            on_success=lambda res: self._on_diff_loaded(asset, res, include_image),
            on_error=self._on_diff_error,
            on_finished=lambda: (
                self.loader.hide_loading(),
                self.btn_compare.setEnabled(True),
            ),
        )

    def _on_diff_error(self, exc: Exception) -> None:
        if isinstance(exc, AMSNotFoundError):
            self.notify.emit(
                "No approved master versions available yet for comparison.",
                "info",
            )
            self.lbl_img_note.setText("No master versions found yet.")
            return
        self.notify.emit(str(exc), "err")

    def _on_diff_loaded(
        self, asset: AssetItem, diff: DiffResult, include_image: bool
    ) -> None:
        if self._asset is None or self._asset.id != asset.id:
            return

        # KPIs
        vert_delta = int(diff.summary.get("vertex_delta", 0))
        poly_delta = int(diff.summary.get("polygon_delta", 0))
        added_prims = diff.prim_tree.get("added") or []
        removed_prims = diff.prim_tree.get("removed") or []
        type_changed = diff.prim_tree.get("type_changed") or []

        mats_added = diff.materials.get("added") or []
        mats_removed = diff.materials.get("removed") or []
        binding_changes = diff.materials.get("binding_changes") or []
        mat_total = len(mats_added) + len(mats_removed) + len(binding_changes)

        self._set_delta_kpi(self.kpi_verts, vert_delta)
        self._set_delta_kpi(self.kpi_polys, poly_delta)
        self.kpi_added._val_label.setText(str(len(added_prims)))  # type: ignore[attr-defined]
        self.kpi_removed._val_label.setText(str(len(removed_prims)))  # type: ignore[attr-defined]
        self.kpi_mats._val_label.setText(str(mat_total))  # type: ignore[attr-defined]

        # Meshes
        self.tbl_meshes.setRowCount(len(diff.meshes))
        for row, m in enumerate(diff.meshes):
            path = str(m.get("path") or m.get("name") or "-")
            status = str(m.get("status") or "modified")
            v1_verts = m.get("v1_vertices", m.get("vertices_v1", 0))
            v2_verts = m.get("v2_vertices", m.get("vertices_v2", 0))
            dv = int(m.get("vertex_delta", v2_verts - v1_verts))
            v1_polys = m.get("v1_polygons", m.get("polygons_v1", 0))
            v2_polys = m.get("v2_polygons", m.get("polygons_v2", 0))
            dp = int(m.get("polygon_delta", v2_polys - v1_polys))

            self.tbl_meshes.setItem(row, 0, QTableWidgetItem(path))
            self.tbl_meshes.setCellWidget(row, 1, StatusBadge(status))
            self.tbl_meshes.setItem(row, 2, QTableWidgetItem(f"{v1_verts} → {v2_verts}"))
            self.tbl_meshes.setItem(row, 3, QTableWidgetItem(f"{dv:+d}"))
            self.tbl_meshes.setItem(row, 4, QTableWidgetItem(f"{v1_polys} → {v2_polys}"))
            self.tbl_meshes.setItem(row, 5, QTableWidgetItem(f"{dp:+d}"))

        # Prim tree
        self.tree_prims.clear()
        tree_root = diff.prim_tree.get("tree")
        if isinstance(tree_root, dict):
            self.tree_prims.addTopLevelItem(self._build_prim_node(tree_root))
            self.tree_prims.expandAll()
        else:
            msg = (
                "Tree skipped (include_tree=false)."
                if not self.chk_tree.isChecked()
                else "No hierarchical prim tree returned."
            )
            self.tree_prims.addTopLevelItem(QTreeWidgetItem([msg, "", ""]))

        flat_rows: list[tuple[str, str, str]] = []
        for p in added_prims:
            flat_rows.append(("added", str(p), ""))
        for p in removed_prims:
            flat_rows.append(("removed", str(p), ""))
        for tc in type_changed:
            if isinstance(tc, dict):
                flat_rows.append(
                    (
                        "type_changed",
                        str(tc.get("path", "")),
                        f"{tc.get('old_type', '')} → {tc.get('new_type', '')}",
                    )
                )
            else:
                flat_rows.append(("type_changed", str(tc), ""))

        self.tbl_prim_flat.setRowCount(len(flat_rows))
        for row, (status, path, detail) in enumerate(flat_rows):
            self.tbl_prim_flat.setCellWidget(row, 0, StatusBadge(status))
            self.tbl_prim_flat.setItem(row, 1, QTableWidgetItem(path))
            self.tbl_prim_flat.setItem(row, 2, QTableWidgetItem(detail))

        # Materials & MaterialBindingAPI
        mat_rows: list[tuple[str, str, str, str]] = []
        for name in mats_added:
            mat_rows.append(("Material", "added", str(name), "-"))
        for name in mats_removed:
            mat_rows.append(("Material", "removed", str(name), "-"))
        for chg in binding_changes:
            if isinstance(chg, dict):
                mat_rows.append(
                    (
                        "Binding",
                        "modified",
                        str(chg.get("prim_path") or chg.get("path") or "-"),
                        f"{chg.get('v1_material') or chg.get('old') or 'none'} → "
                        f"{chg.get('v2_material') or chg.get('new') or 'none'}",
                    )
                )

        self.tbl_materials.setRowCount(len(mat_rows))
        for row, (kind, status, target, change) in enumerate(mat_rows):
            self.tbl_materials.setItem(row, 0, QTableWidgetItem(kind))
            self.tbl_materials.setCellWidget(row, 1, StatusBadge(status))
            self.tbl_materials.setItem(row, 2, QTableWidgetItem(target))
            self.tbl_materials.setItem(row, 3, QTableWidgetItem(change))

        # Side-by-side image metadata
        sbs = diff.side_by_side_image
        source = str(sbs.get("source") or ("unavailable" if not include_image else "cached"))
        self.badge_source.set_status(source)
        if not include_image:
            self.lbl_img_note.setText("Image skipped (include_image=false).")
        elif sbs.get("available") is False:
            reason = sbs.get("unavailable_reason") or "Image unavailable."
            self.lbl_img_note.setText(str(reason))
            self.lbl_image.clear()
            self.lbl_image.setText(f"Side-by-side image unavailable:\n{reason}")
        else:
            self.lbl_img_note.setText(f"Source: {source}")
            self._fetch_diff_image()

    @staticmethod
    def _set_delta_kpi(box: QFrame, delta: int) -> None:
        lbl = box._val_label  # type: ignore[attr-defined]
        lbl.setText(f"{delta:+d}")
        color = "#2ecc71" if delta > 0 else "#e74c3c" if delta < 0 else "#e6e8ec"
        lbl.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {color};")

    def _build_prim_node(self, node: dict) -> QTreeWidgetItem:
        name = str(node.get("path") or node.get("name") or "/")
        status = str(node.get("status") or "unchanged")
        prim_type = str(node.get("type") or node.get("prim_type") or "")
        item = QTreeWidgetItem([name, status, prim_type])
        if status in STATUS_COLORS:
            item.setForeground(1, QColor(STATUS_COLORS[status]))
        for child in node.get("children") or []:
            if isinstance(child, dict):
                item.addChild(self._build_prim_node(child))
        return item

    def _fetch_diff_image(self) -> None:
        if self._asset is None:
            return
        asset = self._asset
        v1 = self.spin_v1.value()
        v2 = self.spin_v2.value()
        dept = self.cmb_dept.currentData() or None
        variants = self.txt_variants.text().strip() or None

        self.loader.show_loading(
            f"Loading side-by-side PNG (v{v1:03d} vs v{v2:03d})..."
        )
        self._tasks.run(
            self._api.download_diff_image,
            asset.id,
            v1,
            v2,
            department_name=dept,
            variants=variants,
            on_success=lambda data: self._on_image_loaded(
                asset, v1, v2, dept, variants, data
            ),
            on_error=self._on_image_error,
            on_finished=self.loader.hide_loading,
            inject_progress=True,
        )

    def _on_image_loaded(
        self,
        asset: AssetItem,
        v1: int,
        v2: int,
        dept: str | None,
        variants: str | None,
        data: bytes,
    ) -> None:
        if self._asset is None or self._asset.id != asset.id:
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(data, "PNG"):
            self.lbl_image.setText("Server returned invalid PNG bytes.")
            self.btn_save_img.setEnabled(False)
            return
        self._last_png_bytes = data
        self._last_pixmap = pixmap
        self.lbl_image.setPixmap(pixmap)
        self.btn_save_img.setEnabled(True)
        self._cache.write_bytes(
            self._cache.diff_image_path(asset.id, v1, v2, dept, variants), data
        )

    def _on_image_error(self, exc: Exception) -> None:
        self.btn_save_img.setEnabled(False)
        self.lbl_image.clear()
        if isinstance(exc, AMSNotFoundError):
            self.badge_source.set_status("unavailable")
            self.lbl_image.setText("Side-by-side PNG not available for these versions (404).")
            return
        self.lbl_image.setText(f"Failed to load diff PNG:\n{exc}")
        self.notify.emit(str(exc), "warn")

    def _save_png(self) -> None:
        if not self._last_png_bytes or self._asset is None:
            return
        default = f"{self._asset.name}_v{self.spin_v1.value():03d}_vs_v{self.spin_v2.value():03d}.png"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Side-by-Side Comparison PNG", default, "PNG Image (*.png)"
        )
        if path:
            Path(path).write_bytes(self._last_png_bytes)
            self.notify.emit(f"Saved comparison PNG to {path}", "ok")
