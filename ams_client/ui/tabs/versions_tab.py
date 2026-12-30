"""Versions, immutable review history, dependencies attach, and dailies review workflow."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ...constants import DEFAULT_VARIANT_NAME, REVIEW_STATUSES
from ...core.api_client import AMSApiClient
from ...core.workers import TaskManager
from ...domain import AssetItem, VersionItem
from ..components.loader import LoadingOverlay
from ..components.status_badge import StatusBadge


class VersionsTab(QWidget):
    """Manages department versions, dailies reviews, and attached dependencies."""

    notify = Signal(str, str)
    master_build_triggered = Signal(int)  # emitted when review status == Approved
    departments_updated = Signal(list)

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
        self._versions: list[VersionItem] = []

        self._build_ui()
        self.loader = LoadingOverlay(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Department & variant toolbar
        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Department:"))
        self.cmb_dept = QComboBox()
        self.cmb_dept.setMinimumWidth(145)
        self.cmb_dept.currentTextChanged.connect(self._on_department_changed)
        top_row.addWidget(self.cmb_dept)

        top_row.addWidget(QLabel("Variant:"))
        self.cmb_variant = QComboBox()
        self.cmb_variant.setEditable(True)
        self.cmb_variant.setMinimumWidth(135)
        self.cmb_variant.addItem("All variants", "")
        self.cmb_variant.addItem(DEFAULT_VARIANT_NAME, DEFAULT_VARIANT_NAME)
        self.cmb_variant.currentIndexChanged.connect(
            lambda _idx: self._on_variant_filter_changed()
        )
        if self.cmb_variant.lineEdit() is not None:
            self.cmb_variant.lineEdit().editingFinished.connect(
                self._on_variant_filter_changed
            )
        top_row.addWidget(self.cmb_variant)

        self.btn_refresh = QPushButton("Refresh Versions")
        self.btn_refresh.clicked.connect(self._fetch_versions)
        top_row.addWidget(self.btn_refresh)
        top_row.addStretch()
        root.addLayout(top_row)

        splitter = QSplitter(Qt.Orientation.Vertical)
        root.addWidget(splitter, 1)

        # Top table: versions
        self.tbl_versions = QTableWidget(0, 8)
        self.tbl_versions.setHorizontalHeaderLabels(
            ["Version", "Variant", "Format", "Proxy", "Author", "Status", "Deps", "Comment"]
        )
        self.tbl_versions.setAlternatingRowColors(True)
        self.tbl_versions.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_versions.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_versions.itemSelectionChanged.connect(self._on_version_selected)
        header = self.tbl_versions.horizontalHeader()
        for col in range(7):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        splitter.addWidget(self.tbl_versions)

        # Bottom details splitter: review history + review submission + dependencies
        bottom = QSplitter(Qt.Orientation.Horizontal)

        # Review history & submit
        review_box = QGroupBox("Dailies Review && Immutable History")
        review_layout = QVBoxLayout(review_box)

        self.tbl_reviews = QTableWidget(0, 4)
        self.tbl_reviews.setHorizontalHeaderLabels(
            ["Status", "Reviewer", "Date", "Comment"]
        )
        self.tbl_reviews.setAlternatingRowColors(True)
        self.tbl_reviews.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        r_header = self.tbl_reviews.horizontalHeader()
        r_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        r_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        r_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        r_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        review_layout.addWidget(self.tbl_reviews, 1)

        self.lbl_review_lock = QLabel("")
        self.lbl_review_lock.setWordWrap(True)
        self.lbl_review_lock.setStyleSheet(
            "background-color: #263140; color: #b9d4ff; padding: 6px 10px; "
            "border: 1px solid #3c5475; border-radius: 4px; font-size: 11px;"
        )
        self.lbl_review_lock.hide()
        review_layout.addWidget(self.lbl_review_lock)

        form = QFormLayout()
        self.cmb_status = QComboBox()
        self.cmb_status.addItems(list(REVIEW_STATUSES))
        form.addRow("New Status:", self.cmb_status)

        self.txt_reviewer = QLineEdit()
        form.addRow("Reviewer:", self.txt_reviewer)

        self.txt_review_comment = QTextEdit()
        self.txt_review_comment.setFixedHeight(58)
        self.txt_review_comment.setPlaceholderText(
            "Dailies notes (approving triggers master assembly build + turntable GIF)..."
        )
        form.addRow("Feedback:", self.txt_review_comment)
        review_layout.addLayout(form)

        self.btn_submit_review = QPushButton("Submit Review Transition")
        self.btn_submit_review.setObjectName("primary")
        self.btn_submit_review.clicked.connect(self._submit_review)
        review_layout.addWidget(self.btn_submit_review)
        bottom.addWidget(review_box)

        # Dependencies list & attach
        dep_box = QGroupBox("External Dependencies (Textures / UDIMs / Sub-layers)")
        dep_layout = QVBoxLayout(dep_box)

        self.tbl_deps = QTableWidget(0, 3)
        self.tbl_deps.setHorizontalHeaderLabels(["File / Name", "Relative Path", "SHA-256"])
        self.tbl_deps.setAlternatingRowColors(True)
        self.tbl_deps.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        d_header = self.tbl_deps.horizontalHeader()
        d_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        d_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        d_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        dep_layout.addWidget(self.tbl_deps, 1)

        dep_form = QFormLayout()
        pick_row = QHBoxLayout()
        self.txt_dep_file = QLineEdit()
        self.txt_dep_file.setPlaceholderText("Select texture, UDIM, or sub-layer...")
        btn_pick = QPushButton("Browse...")
        btn_pick.clicked.connect(self._pick_dependency_file)
        pick_row.addWidget(self.txt_dep_file, 1)
        pick_row.addWidget(btn_pick)
        dep_form.addRow("File:", pick_row)

        self.txt_dep_rel = QLineEdit()
        self.txt_dep_rel.setPlaceholderText("Optional, e.g. ./textures/albedo.png")
        dep_form.addRow("Relative Path:", self.txt_dep_rel)
        dep_layout.addLayout(dep_form)

        self.btn_attach_dep = QPushButton("Attach Dependency to Selected Version")
        self.btn_attach_dep.clicked.connect(self._attach_dependency)
        dep_layout.addWidget(self.btn_attach_dep)
        bottom.addWidget(dep_box)

        splitter.addWidget(bottom)
        splitter.setSizes([250, 290])

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_asset(self, asset: AssetItem) -> None:
        self._asset = asset
        self.txt_reviewer.setText(self._config_provider().author)
        self._versions = []
        self.tbl_versions.setRowCount(0)
        self.tbl_reviews.setRowCount(0)
        self.tbl_deps.setRowCount(0)
        self._update_review_controls(None)
        self._fetch_departments()

    def refresh_current(self) -> None:
        if self._asset is not None:
            self._fetch_departments()

    # ------------------------------------------------------------------
    # Data Loading
    # ------------------------------------------------------------------

    def _fetch_departments(self) -> None:
        if self._asset is None:
            return
        asset = self._asset
        self.loader.show_loading(f"Loading departments for {asset.name}...")
        self._tasks.run(
            self._api.list_departments,
            asset.id,
            on_success=lambda depts: self._on_departments_loaded(asset, depts),
            on_error=lambda exc: self.notify.emit(str(exc), "err"),
            on_finished=self.loader.hide_loading,
        )

    def _on_departments_loaded(self, asset: AssetItem, departments: list[str]) -> None:
        if self._asset is None or self._asset.id != asset.id:
            return
        prev = self.cmb_dept.currentText()
        self.cmb_dept.blockSignals(True)
        self.cmb_dept.clear()
        self.cmb_dept.addItems(departments)
        if prev in departments:
            self.cmb_dept.setCurrentText(prev)
        self.cmb_dept.blockSignals(False)
        self.departments_updated.emit(departments)
        if departments:
            self._fetch_versions()
        else:
            self._versions = []
            self.tbl_versions.setRowCount(0)
            self.tbl_reviews.setRowCount(0)
            self.tbl_deps.setRowCount(0)
            self._update_review_controls(None)

    def _active_variant_filter(self) -> str | None:
        text = self.cmb_variant.currentText().strip()
        if not text or text.lower() == "all variants":
            return None
        return text

    def _on_department_changed(self, _dept: str) -> None:
        self._versions = []
        self.tbl_versions.clearSelection()
        self.tbl_versions.setRowCount(0)
        self.tbl_reviews.setRowCount(0)
        self.tbl_deps.setRowCount(0)
        self._update_review_controls(None)
        self._fetch_versions()

    def _on_variant_filter_changed(self) -> None:
        self._fetch_versions()

    def _fetch_versions(self) -> None:
        dept = self.cmb_dept.currentText().strip()
        if self._asset is None or not dept:
            return
        asset = self._asset
        variant_filter = self._active_variant_filter()
        scope_label = f"{dept} ({variant_filter})" if variant_filter else dept
        self.loader.show_loading(f"Loading {scope_label} versions...")
        self._tasks.run(
            self._api.list_versions,
            asset.id,
            dept,
            variant_name=variant_filter,
            on_success=lambda vers: self._on_versions_loaded(
                asset, dept, vers, variant_filter
            ),
            on_error=lambda exc: self.notify.emit(str(exc), "err"),
            on_finished=self.loader.hide_loading,
        )

    def _on_versions_loaded(
        self,
        asset: AssetItem,
        dept: str,
        versions: list[VersionItem],
        variant_filter: str | None = None,
    ) -> None:
        if (
            self._asset is None
            or self._asset.id != asset.id
            or self.cmb_dept.currentText().strip() != dept
            or self._active_variant_filter() != variant_filter
        ):
            return

        # Keep known variants discoverable in the filter dropdown without re-triggering fetch
        known_variants = list(
            dict.fromkeys([DEFAULT_VARIANT_NAME, *(v.variant_name for v in versions)])
        )
        current_text = self.cmb_variant.currentText()
        self.cmb_variant.blockSignals(True)
        self.cmb_variant.clear()
        self.cmb_variant.addItem("All variants", "")
        for v_name in known_variants:
            self.cmb_variant.addItem(v_name, v_name)
        idx = self.cmb_variant.findText(current_text)
        if idx >= 0:
            self.cmb_variant.setCurrentIndex(idx)
        else:
            self.cmb_variant.setCurrentText(current_text)
        self.cmb_variant.blockSignals(False)

        self._versions = versions
        self.tbl_versions.blockSignals(True)
        self.tbl_versions.clearSelection()
        self.tbl_versions.setRowCount(len(versions))
        for row, v in enumerate(versions):
            ver_item = QTableWidgetItem(f"v{v.version_number:03d}")
            ver_item.setToolTip(
                f"Variant: {v.variant_name}\n"
                f"Storage: {v.storage_key}\n"
                f"SHA-256: {v.sha256}"
            )
            self.tbl_versions.setItem(row, 0, ver_item)
            self.tbl_versions.setItem(row, 1, QTableWidgetItem(v.variant_name))
            self.tbl_versions.setItem(row, 2, QTableWidgetItem(v.usd_format or "-"))

            proxy_text = "Yes (.usdc)" if v.has_proxy else "-"
            proxy_item = QTableWidgetItem(proxy_text)
            if v.proxy_storage_key:
                proxy_item.setToolTip(f"Proxy: {v.proxy_storage_key}")
            self.tbl_versions.setItem(row, 3, proxy_item)

            self.tbl_versions.setItem(row, 4, QTableWidgetItem(v.author or "-"))

            badge = StatusBadge(v.latest_review.status)
            self.tbl_versions.setCellWidget(row, 5, badge)

            self.tbl_versions.setItem(row, 6, QTableWidgetItem(str(len(v.dependencies))))
            self.tbl_versions.setItem(row, 7, QTableWidgetItem(v.comment or ""))

        if versions:
            self.tbl_versions.setCurrentCell(0, 0)
            self.tbl_versions.selectRow(0)
        self.tbl_versions.blockSignals(False)

        # Always refresh details panels even when row 0 was already selected.
        self._on_version_selected()

    def _selected_version(self) -> VersionItem | None:
        row = self.tbl_versions.currentRow()
        if row < 0 or row >= len(self._versions):
            return None
        return self._versions[row]

    def _update_review_controls(self, version: VersionItem | None) -> None:
        if version is None:
            locked = True
            self.lbl_review_lock.hide()
        elif version.is_review_finalized:
            locked = True
            final_status = version.latest_review.status
            self.lbl_review_lock.setText(
                f"Review finalized as <b>{final_status}</b>. "
                "Immutable review history cannot be modified."
            )
            self.lbl_review_lock.show()
        else:
            locked = False
            self.lbl_review_lock.hide()

        self.cmb_status.setEnabled(not locked)
        self.txt_reviewer.setEnabled(not locked)
        self.txt_review_comment.setEnabled(not locked)
        self.btn_submit_review.setEnabled(not locked)

    def _on_version_selected(self) -> None:
        version = self._selected_version()
        self._update_review_controls(version)
        if version is None:
            self.tbl_reviews.setRowCount(0)
            self.tbl_deps.setRowCount(0)
            return

        self.tbl_reviews.setRowCount(len(version.reviews))
        for row, rev in enumerate(version.reviews):
            self.tbl_reviews.setCellWidget(row, 0, StatusBadge(rev.status))
            self.tbl_reviews.setItem(row, 1, QTableWidgetItem(rev.reviewer or "-"))
            self.tbl_reviews.setItem(row, 2, QTableWidgetItem(rev.created_at or "-"))
            self.tbl_reviews.setItem(row, 3, QTableWidgetItem(rev.comment or ""))

        self.tbl_deps.setRowCount(len(version.dependencies))
        for row, dep in enumerate(version.dependencies):
            self.tbl_deps.setItem(row, 0, QTableWidgetItem(dep.name))
            self.tbl_deps.setItem(
                row, 1, QTableWidgetItem(dep.relative_path or dep.storage_key)
            )
            sha_short = f"{dep.sha256[:12]}..." if len(dep.sha256) > 12 else dep.sha256
            sha_item = QTableWidgetItem(sha_short or "-")
            sha_item.setToolTip(dep.sha256)
            self.tbl_deps.setItem(row, 2, sha_item)

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    def _submit_review(self) -> None:
        version = self._selected_version()
        dept = self.cmb_dept.currentText().strip()
        if self._asset is None or version is None or not dept:
            self.notify.emit("Select a department version first.", "warn")
            return
        if version.is_review_finalized:
            self.notify.emit(
                f"Version v{version.version_number:03d} is already finalized "
                f"({version.latest_review.status}) and cannot be changed.",
                "info",
            )
            return
        reviewer = self.txt_reviewer.text().strip()
        if not reviewer:
            self.notify.emit("Reviewer name is required.", "warn")
            return

        status = self.cmb_status.currentText()
        comment = self.txt_review_comment.toPlainText().strip() or None
        asset_id = self._asset.id

        self.btn_submit_review.setEnabled(False)
        self.loader.show_loading(
            f"Submitting '{status}' review for {version.variant_name} "
            f"v{version.version_number:03d}..."
        )
        self._tasks.run(
            self._api.submit_review,
            asset_id,
            dept,
            version.version_number,
            status=status,
            reviewer=reviewer,
            comment=comment,
            variant_name=version.variant_name,
            on_success=lambda _res: self._on_review_submitted(asset_id, dept, status),
            on_error=lambda exc: self.notify.emit(str(exc), "err"),
            on_finished=lambda: (
                self.loader.hide_loading(),
                self._update_review_controls(self._selected_version()),
            ),
        )

    def _on_review_submitted(self, asset_id: int, dept: str, status: str) -> None:
        self.txt_review_comment.clear()
        if status == "Approved":
            self.notify.emit(
                f"Approved {dept}! Master assembly build & turntable preview triggered.",
                "ok",
            )
            self.master_build_triggered.emit(asset_id)
        else:
            self.notify.emit(f"Review updated to '{status}'.", "ok")
        self._fetch_versions()

    def _pick_dependency_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select External Dependency File"
        )
        if path:
            self.txt_dep_file.setText(path)
            if not self.txt_dep_rel.text().strip():
                self.txt_dep_rel.setText(f"./textures/{Path(path).name}")

    def _attach_dependency(self) -> None:
        version = self._selected_version()
        dept = self.cmb_dept.currentText().strip()
        file_path = self.txt_dep_file.text().strip()
        if self._asset is None or version is None or not dept:
            self.notify.emit("Select a version before attaching a dependency.", "warn")
            return
        if not file_path:
            self.notify.emit("Pick a dependency file to upload.", "warn")
            return

        rel = self.txt_dep_rel.text().strip() or None
        self.btn_attach_dep.setEnabled(False)
        self.loader.show_loading(
            f"Attaching {Path(file_path).name} to {version.variant_name} "
            f"v{version.version_number:03d}..."
        )
        self._tasks.run(
            self._api.attach_dependency,
            self._asset.id,
            dept,
            version.version_number,
            file_path,
            variant_name=version.variant_name,
            relative_path=rel,
            on_success=lambda _res: self._on_dependency_attached(),
            on_error=lambda exc: self.notify.emit(str(exc), "err"),
            on_finished=lambda: (
                self.loader.hide_loading(),
                self.btn_attach_dep.setEnabled(True),
            ),
        )

    def _on_dependency_attached(self) -> None:
        self.txt_dep_file.clear()
        self.txt_dep_rel.clear()
        self.notify.emit("External dependency attached successfully.", "ok")
        self._fetch_versions()
