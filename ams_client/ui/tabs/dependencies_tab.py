"""Dependency Graph (/dependencies/graph) and Reverse Impact Analysis (/impact) tab."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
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
from ...core.workers import TaskManager
from ...domain import AssetItem, DependencyGraph, ImpactReport
from ...exceptions import AMSNotFoundError
from ..components.loader import LoadingOverlay
from ..components.status_badge import StatusBadge


class DependenciesTab(QWidget):
    """Visualizes forward USD dependency graphs and reverse downstream blast-radius impact."""

    notify = Signal(str, str)

    def __init__(
        self,
        api: AMSApiClient,
        tasks: TaskManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._api = api
        self._tasks = tasks
        self._asset: AssetItem | None = None

        self._build_ui()
        self.loader = LoadingOverlay(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Controls bar
        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Target:"))
        self.cmb_scope = QComboBox()
        self.cmb_scope.addItems(["Latest Master Assembly", "Specific Department Version"])
        self.cmb_scope.currentIndexChanged.connect(self._toggle_scope_inputs)
        ctrl.addWidget(self.cmb_scope)

        self.cmb_dept = QComboBox()
        self.cmb_dept.setEditable(True)
        self.cmb_dept.setMinimumWidth(110)
        self.cmb_dept.setEnabled(False)
        ctrl.addWidget(self.cmb_dept)

        self.spin_ver = QSpinBox()
        self.spin_ver.setRange(1, 9999)
        self.spin_ver.setPrefix("v")
        self.spin_ver.setEnabled(False)
        ctrl.addWidget(self.spin_ver)

        self.chk_include_tree = QCheckBox("include_tree")
        self.chk_include_tree.setChecked(True)
        self.chk_include_tree.setToolTip(
            "Disable for very large stages to skip nested tree serialization."
        )
        ctrl.addWidget(self.chk_include_tree)

        ctrl.addStretch()
        self.btn_load_graph = QPushButton("Analyze Graph")
        self.btn_load_graph.setObjectName("primary")
        self.btn_load_graph.clicked.connect(self._fetch_graph)
        ctrl.addWidget(self.btn_load_graph)

        self.btn_load_impact = QPushButton("Analyze Impact")
        self.btn_load_impact.clicked.connect(self._fetch_impact)
        ctrl.addWidget(self.btn_load_impact)
        root.addLayout(ctrl)

        # Summary KPI row
        kpi_row = QHBoxLayout()
        self.kpi_layers = self._make_kpi("Layers", "0")
        self.kpi_assets = self._make_kpi("Linked Assets", "0")
        self.kpi_edges = self._make_kpi("Edges", "0")
        self.kpi_broken = self._make_kpi("Broken Paths", "0")
        self.kpi_cycles = self._make_kpi("Cycles", "No")
        for box in (
            self.kpi_layers,
            self.kpi_assets,
            self.kpi_edges,
            self.kpi_broken,
            self.kpi_cycles,
        ):
            kpi_row.addWidget(box)
        root.addLayout(kpi_row)

        self.lbl_variant_context = QLabel("Variant Context: default")
        self.lbl_variant_context.setStyleSheet(
            "background-color: #1f2b3d; color: #b9d4ff; padding: 5px 10px; "
            "border: 1px solid #30496b; border-radius: 4px; font-size: 11px;"
        )
        root.addWidget(self.lbl_variant_context)

        # Sub-tabs: Forward Graph & Reverse Impact
        subtabs = QTabWidget()
        root.addWidget(subtabs, 1)

        # --- Subtab 1: Forward Dependency Graph ---
        graph_page = QWidget()
        graph_layout = QVBoxLayout(graph_page)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        tree_box = QGroupBox("USD Layer Tree (diamond DAG safe: is_shared / cycle)")
        tree_layout = QVBoxLayout(tree_box)
        self.tree_graph = QTreeWidget()
        self.tree_graph.setHeaderLabels(["Layer / Asset", "Arc / Status"])
        self.tree_graph.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree_graph.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        tree_layout.addWidget(self.tree_graph)
        splitter.addWidget(tree_box)

        right_split = QSplitter(Qt.Orientation.Vertical)
        broken_box = QGroupBox("Broken Path Diagnostics")
        broken_layout = QVBoxLayout(broken_box)
        self.tbl_broken = QTableWidget(0, 4)
        self.tbl_broken.setHorizontalHeaderLabels(
            ["Reason", "Arc", "Source", "Target"]
        )
        self.tbl_broken.setAlternatingRowColors(True)
        self.tbl_broken.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        bh = self.tbl_broken.horizontalHeader()
        bh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        bh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        bh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        bh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        broken_layout.addWidget(self.tbl_broken)
        right_split.addWidget(broken_box)

        edges_box = QGroupBox("Flat Edge List")
        edges_layout = QVBoxLayout(edges_box)
        self.tbl_edges = QTableWidget(0, 4)
        self.tbl_edges.setHorizontalHeaderLabels(
            ["Source", "Target", "Arc Type", "Status"]
        )
        self.tbl_edges.setAlternatingRowColors(True)
        self.tbl_edges.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        eh = self.tbl_edges.horizontalHeader()
        eh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        eh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        eh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        eh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        edges_layout.addWidget(self.tbl_edges)
        right_split.addWidget(edges_box)

        splitter.addWidget(right_split)
        splitter.setSizes([380, 520])
        graph_layout.addWidget(splitter)
        subtabs.addTab(graph_page, "Forward Graph (/dependencies/graph)")

        # --- Subtab 2: Reverse Impact Analysis ---
        impact_page = QWidget()
        impact_layout = QHBoxLayout(impact_page)

        self.tbl_masters = self._make_impact_table(
            "Affected Masters (Internal)",
            ["Master", "Version", "Relation"],
        )
        self.tbl_affected_assets = self._make_impact_table(
            "Downstream Affected Assets",
            ["Asset", "Type", "Depth"],
        )
        self.tbl_affected_scenes = self._make_impact_table(
            "Downstream Affected Scenes / Shots",
            ["Scene / Shot", "Type", "Depth"],
        )
        impact_layout.addWidget(self.tbl_masters[0])
        impact_layout.addWidget(self.tbl_affected_assets[0])
        impact_layout.addWidget(self.tbl_affected_scenes[0])
        subtabs.addTab(impact_page, "Blast Radius / Impact (/impact)")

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

    @staticmethod
    def _make_impact_table(title: str, headers: list[str]) -> tuple[QGroupBox, QTableWidget]:
        box = QGroupBox(title)
        layout = QVBoxLayout(box)
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for idx in range(1, len(headers)):
            header.setSectionResizeMode(idx, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(table)
        return box, table

    def _toggle_scope_inputs(self, idx: int) -> None:
        specific = idx == 1
        self.cmb_dept.setEnabled(specific)
        self.spin_ver.setEnabled(specific)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_asset(self, asset: AssetItem) -> None:
        self._asset = asset
        self._fetch_graph()
        self._fetch_impact()

    def set_departments(self, departments: list[str]) -> None:
        current = self.cmb_dept.currentText()
        self.cmb_dept.clear()
        self.cmb_dept.addItems(departments)
        if current in departments:
            self.cmb_dept.setCurrentText(current)

    # ------------------------------------------------------------------
    # Fetchers
    # ------------------------------------------------------------------

    def _fetch_graph(self) -> None:
        if self._asset is None:
            return
        asset = self._asset
        dept = None
        ver = None
        if self.cmb_scope.currentIndex() == 1:
            dept = self.cmb_dept.currentText().strip() or None
            ver = self.spin_ver.value() if dept else None
        include_tree = self.chk_include_tree.isChecked()

        self.loader.show_loading(f"Analyzing dependency graph for {asset.name}...")
        self._tasks.run(
            self._api.get_dependency_graph,
            asset.id,
            department_name=dept,
            version_number=ver,
            include_tree=include_tree,
            on_success=lambda g: self._render_graph(asset, g),
            on_error=self._on_graph_error,
            on_finished=self.loader.hide_loading,
        )

    def _on_graph_error(self, exc: Exception) -> None:
        if isinstance(exc, AMSNotFoundError):
            self.lbl_variant_context.setText("Variant Context: unavailable (no approved master)")
            self.tree_graph.clear()
            self.tree_graph.addTopLevelItem(
                QTreeWidgetItem(["No approved master assembly available yet.", ""])
            )
            self.tbl_broken.setRowCount(0)
            self.tbl_edges.setRowCount(0)
            self.kpi_layers._val_label.setText("0")  # type: ignore[attr-defined]
            self.kpi_assets._val_label.setText("0")  # type: ignore[attr-defined]
            self.kpi_edges._val_label.setText("0")  # type: ignore[attr-defined]
            self.kpi_broken._val_label.setText("0")  # type: ignore[attr-defined]
            self.kpi_cycles._val_label.setText("No")  # type: ignore[attr-defined]
            self.notify.emit("No approved master found for dependency graph.", "info")
            return
        self.notify.emit(str(exc), "err")

    def _fetch_impact(self) -> None:
        if self._asset is None:
            return
        asset = self._asset
        self.loader.show_loading(f"Computing reverse impact for {asset.name}...")
        self._tasks.run(
            self._api.get_impact,
            asset.id,
            on_success=lambda report: self._render_impact(asset, report),
            on_error=self._on_impact_error,
            on_finished=self.loader.hide_loading,
        )

    def _on_impact_error(self, exc: Exception) -> None:
        if isinstance(exc, AMSNotFoundError):
            self.tbl_masters[1].setRowCount(0)
            self.tbl_affected_assets[1].setRowCount(0)
            self.tbl_affected_scenes[1].setRowCount(0)
            self.notify.emit("No approved master found for impact analysis.", "info")
            return
        self.notify.emit(str(exc), "err")

    # ------------------------------------------------------------------
    # Renderers
    # ------------------------------------------------------------------

    def _render_graph(self, asset: AssetItem, graph: DependencyGraph) -> None:
        if self._asset is None or self._asset.id != asset.id:
            return
        self.kpi_layers._val_label.setText(str(len(graph.layers)))  # type: ignore[attr-defined]
        self.kpi_assets._val_label.setText(str(len(graph.assets)))  # type: ignore[attr-defined]
        self.kpi_edges._val_label.setText(str(len(graph.edges)))  # type: ignore[attr-defined]
        self.kpi_broken._val_label.setText(str(len(graph.broken_paths)))  # type: ignore[attr-defined]
        cycles_lbl = self.kpi_cycles._val_label  # type: ignore[attr-defined]
        cycles_lbl.setText("YES" if graph.has_cycles else "No")
        cycles_lbl.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: "
            f"{'#e67e22' if graph.has_cycles else '#2ecc71'};"
        )

        if graph.variant_context:
            ctx_parts = [f"{k}={v}" for k, v in graph.variant_context.items()]
            self.lbl_variant_context.setText("Variant Context: " + " | ".join(ctx_parts))
        else:
            self.lbl_variant_context.setText("Variant Context: default")

        # Tree
        self.tree_graph.clear()
        if graph.tree:
            root_item = self._build_tree_item(graph.tree)
            self.tree_graph.addTopLevelItem(root_item)
            self.tree_graph.expandAll()
        else:
            msg = (
                "Tree skipped (include_tree=false)."
                if not self.chk_include_tree.isChecked()
                else "No tree returned by server."
            )
            self.tree_graph.addTopLevelItem(QTreeWidgetItem([msg, ""]))

        # Broken paths
        self.tbl_broken.setRowCount(len(graph.broken_paths))
        for row, bp in enumerate(graph.broken_paths):
            self.tbl_broken.setCellWidget(row, 0, StatusBadge(bp.reason))
            self.tbl_broken.setItem(row, 1, QTableWidgetItem(bp.arc_type or "-"))
            self.tbl_broken.setItem(row, 2, QTableWidgetItem(bp.source))
            self.tbl_broken.setItem(row, 3, QTableWidgetItem(bp.target))

        # Flat edges
        self.tbl_edges.setRowCount(len(graph.edges))
        for row, edge in enumerate(graph.edges):
            src = str(edge.get("source") or edge.get("from") or "")
            dst = str(edge.get("target") or edge.get("to") or "")
            arc = str(edge.get("arc_type") or edge.get("arc") or "-")
            status = str(edge.get("status") or "resolved")
            self.tbl_edges.setItem(row, 0, QTableWidgetItem(src))
            self.tbl_edges.setItem(row, 1, QTableWidgetItem(dst))
            self.tbl_edges.setItem(row, 2, QTableWidgetItem(arc))
            self.tbl_edges.setCellWidget(row, 3, StatusBadge(status))

    def _build_tree_item(self, node: dict) -> QTreeWidgetItem:
        name = str(node.get("path") or node.get("name") or "layer")
        tags: list[str] = []
        if node.get("arc_type"):
            tags.append(str(node["arc_type"]))
        status = str(node.get("status") or "")
        if node.get("is_shared"):
            tags.append("is_shared")
        if status and status != "resolved":
            tags.append(status)

        item = QTreeWidgetItem([name, " | ".join(tags) or "root"])
        if status in STATUS_COLORS:
            item.setForeground(1, QColor(STATUS_COLORS[status]))
        elif node.get("is_shared"):
            item.setForeground(1, QColor("#9ec1ff"))

        for child in node.get("children") or []:
            if isinstance(child, dict):
                item.addChild(self._build_tree_item(child))
        return item

    def _render_impact(self, asset: AssetItem, report: ImpactReport) -> None:
        if self._asset is None or self._asset.id != asset.id:
            return
        self._fill_masters(self.tbl_masters[1], report.affected_masters)
        self._fill_downstream(self.tbl_affected_assets[1], report.affected_assets)
        self._fill_downstream(self.tbl_affected_scenes[1], report.affected_scenes)

    @staticmethod
    def _fill_masters(table: QTableWidget, items: list[dict]) -> None:
        table.setRowCount(len(items))
        for row, entry in enumerate(items):
            table.setItem(
                row, 0, QTableWidgetItem(str(entry.get("name") or entry.get("master") or "-"))
            )
            ver = entry.get("version_number") or entry.get("version")
            table.setItem(
                row,
                1,
                QTableWidgetItem(f"v{int(ver):03d}" if isinstance(ver, int) else str(ver or "-")),
            )
            table.setItem(
                row, 2, QTableWidgetItem(str(entry.get("relation") or entry.get("arc_type") or "component"))
            )

    @staticmethod
    def _fill_downstream(table: QTableWidget, items: list[dict]) -> None:
        table.setRowCount(len(items))
        for row, entry in enumerate(items):
            table.setItem(
                row, 0, QTableWidgetItem(str(entry.get("name") or entry.get("asset_name") or "-"))
            )
            table.setItem(
                row,
                1,
                QTableWidgetItem(str(entry.get("asset_type") or entry.get("type") or "-")),
            )
            depth = entry.get("depth")
            table.setItem(
                row,
                2,
                QTableWidgetItem(str(depth) if depth is not None else "1"),
            )
