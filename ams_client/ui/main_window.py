"""Main studio workspace window tying together all usd-ams-api capabilities."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from ..config import ClientConfig
from ..core.api_client import AMSApiClient
from ..core.cache import LocalCacheManager
from ..core.workers import TaskManager
from ..domain import AssetItem
from ..exceptions import AMSConflictError
from ..hosts import BaseDCCHost, detect_host
from .components import (
    AssetGridWidget,
    CreateAssetDialog,
    LoadingOverlay,
    SettingsDialog,
    ToastManager,
)
from .tabs import DependenciesTab, DiffTab, OverviewTab, PublishTab, VersionsTab
from .theme import STUDIO_QSS


class AMSMainWindow(QMainWindow):
    """Full-featured PySide6 client for the USD Asset Management API."""

    def __init__(
        self,
        api_base_url: str | None = None,
        host: BaseDCCHost | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self._host: BaseDCCHost = host if host is not None else detect_host()
        self._host_attached = False
        effective_parent = parent if parent is not None else self._host.parent_window()
        super().__init__(effective_parent)
        self.setWindowTitle(
            f"USD AMS Client — Studio Pipeline Browser ({self._host.host_name})"
        )
        self.resize(1380, 820)
        self.setMinimumSize(1024, 640)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setStyleSheet(STUDIO_QSS)

        self._config = ClientConfig.load()
        if api_base_url:
            self._config.api_base_url = api_base_url

        self._api = AMSApiClient(
            base_url=self._config.normalized_base_url(),
            timeout=self._config.request_timeout,
            transfer_timeout=self._config.transfer_timeout,
        )
        self._cache = LocalCacheManager(self._config.cache_dir)
        self._tasks = TaskManager(self)
        self._toasts = ToastManager(self)

        self._assets: list[AssetItem] = []
        self._asset_types: list[str] = []
        self._selected_asset: AssetItem | None = None

        self._build_toolbar()
        self._build_ui()
        self._build_status_bar()
        self.global_loader = LoadingOverlay(self.centralWidget())

        self.refresh_catalog()

    def _get_config(self) -> ClientConfig:
        return self._config

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Main Toolbar", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        act_refresh = QAction("Refresh Catalog", self)
        act_refresh.setShortcut("F5")
        act_refresh.triggered.connect(self.refresh_catalog)
        toolbar.addAction(act_refresh)

        act_new = QAction("+ New Asset", self)
        act_new.setShortcut("Ctrl+N")
        act_new.triggered.connect(self._open_create_asset_dialog)
        toolbar.addAction(act_new)

        toolbar.addSeparator()

        act_settings = QAction("Settings", self)
        act_settings.setShortcut("Ctrl+,")
        act_settings.triggered.connect(self._open_settings_dialog)
        toolbar.addAction(act_settings)

        spacer = QWidget()
        spacer.setFixedWidth(12)
        toolbar.addWidget(spacer)

        env_label = self._host.status_label
        env_color = "#2ecc71" if self._host.is_dcc else "#98a2b3"
        self.lbl_env = QLabel(f"● {env_label}")
        self.lbl_env.setStyleSheet(
            f"color: {env_color}; font-size: 11px; font-weight: 600; padding: 0 8px;"
        )
        toolbar.addWidget(self.lbl_env)

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(10, 10, 10, 10)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        outer.addWidget(splitter, 1)

        # Left panel: Asset browser grid
        left = QFrame()
        left.setObjectName("panel")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(10, 10, 10, 10)
        lbl_catalog = QLabel("Asset Catalog")
        lbl_catalog.setObjectName("title")
        left_layout.addWidget(lbl_catalog)

        self.asset_grid = AssetGridWidget(columns=2, page_size=12)
        self.asset_grid.asset_selected.connect(self._on_asset_selected)
        left_layout.addWidget(self.asset_grid, 1)
        splitter.addWidget(left)

        # Right panel: Empty state OR Inspector Tabs
        self.right_stack = QStackedWidget()

        empty_panel = QFrame()
        empty_panel.setObjectName("panel")
        empty_layout = QVBoxLayout(empty_panel)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_empty = QLabel("Select an asset from the catalog to inspect versions, previews, dependencies, and diffs.")
        lbl_empty.setObjectName("subtitle")
        lbl_empty.setWordWrap(True)
        lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(lbl_empty)
        self.right_stack.addWidget(empty_panel)

        # Inspector container
        inspector = QWidget()
        insp_layout = QVBoxLayout(inspector)
        insp_layout.setContentsMargins(0, 0, 0, 0)
        insp_layout.setSpacing(8)

        header = QFrame()
        header.setObjectName("panel")
        hdr_layout = QHBoxLayout(header)
        hdr_layout.setContentsMargins(14, 10, 14, 10)
        self.lbl_asset_title = QLabel("Asset")
        self.lbl_asset_title.setObjectName("title")
        self.lbl_asset_meta = QLabel("")
        self.lbl_asset_meta.setObjectName("subtitle")
        hdr_layout.addWidget(self.lbl_asset_title)
        hdr_layout.addWidget(self.lbl_asset_meta)
        hdr_layout.addStretch()
        insp_layout.addWidget(header)

        self.tabs = QTabWidget()
        self.overview_tab = OverviewTab(
            self._api, self._tasks, self._cache, self._get_config, host=self._host
        )
        self.versions_tab = VersionsTab(self._api, self._tasks, self._get_config)
        self.publish_tab = PublishTab(
            self._api, self._tasks, self._get_config, host=self._host
        )
        self.dependencies_tab = DependenciesTab(self._api, self._tasks)
        self.diff_tab = DiffTab(self._api, self._tasks, self._cache)

        for tab in (
            self.overview_tab,
            self.versions_tab,
            self.publish_tab,
            self.dependencies_tab,
            self.diff_tab,
        ):
            tab.notify.connect(self._toasts.show)

        self.versions_tab.departments_updated.connect(self._on_departments_synced)
        self.versions_tab.master_build_triggered.connect(
            lambda _asset_id: self.overview_tab.set_asset(self._selected_asset)
            if self._selected_asset
            else None
        )
        self.publish_tab.published.connect(self._on_version_published)

        self.tabs.addTab(self.overview_tab, "Overview && Resolve")
        self.tabs.addTab(self.versions_tab, "Versions && Reviews")
        self.tabs.addTab(self.publish_tab, "Publish")
        self.tabs.addTab(self.dependencies_tab, "Dependencies && Impact")
        self.tabs.addTab(self.diff_tab, "Diff && Compare")
        insp_layout.addWidget(self.tabs, 1)

        self.right_stack.addWidget(inspector)
        splitter.addWidget(self.right_stack)
        splitter.setSizes([410, 940])

    def _build_status_bar(self) -> None:
        status = QStatusBar(self)
        self.setStatusBar(status)
        self.lbl_server = QLabel(f"API: {self._config.normalized_base_url()}")
        status.addPermanentWidget(self.lbl_server)
        status.showMessage("Ready")

    # ------------------------------------------------------------------
    # Catalog & Asset Creation
    # ------------------------------------------------------------------

    def refresh_catalog(self) -> None:
        self.global_loader.show_loading("Loading asset catalog and types...")
        self.statusBar().showMessage("Fetching assets...")

        def _fetch_catalog():
            assets = self._api.list_assets()
            try:
                types = self._api.list_asset_types()
            except Exception:
                types = sorted({a.asset_type for a in assets if a.asset_type})
            return assets, types

        self._tasks.run(
            _fetch_catalog,
            on_success=self._on_catalog_loaded,
            on_error=self._on_catalog_error,
            on_finished=self.global_loader.hide_loading,
        )

    def _on_catalog_loaded(self, payload: tuple[list[AssetItem], list[str]]) -> None:
        assets, types = payload
        self._assets = assets
        self._asset_types = types
        self.asset_grid.set_data(assets, types)
        self.statusBar().showMessage(f"Loaded {len(assets)} assets.")
        if self._selected_asset is not None:
            still_present = next(
                (a for a in assets if a.id == self._selected_asset.id), None
            )
            if still_present is not None:
                self.asset_grid.set_selected_asset(still_present.id)
        elif assets:
            self._on_asset_selected(assets[0])
            self.asset_grid.set_selected_asset(assets[0].id)

    def _on_catalog_error(self, exc: Exception) -> None:
        self.statusBar().showMessage(f"Error: {exc}")
        self._toasts.show(str(exc), "err", duration_ms=5000)

    def _on_asset_selected(self, asset: AssetItem) -> None:
        self._selected_asset = asset
        self.lbl_asset_title.setText(asset.name)
        self.lbl_asset_meta.setText(f"  |  {asset.asset_type.upper()}  |  ID #{asset.id}")
        self.right_stack.setCurrentIndex(1)

        self.overview_tab.set_asset(asset)
        self.versions_tab.set_asset(asset)
        self.publish_tab.set_asset(asset)
        self.dependencies_tab.set_asset(asset)
        self.diff_tab.set_asset(asset)

    def _on_departments_synced(self, departments: list[str]) -> None:
        self.publish_tab.set_departments(departments)
        self.dependencies_tab.set_departments(departments)
        self.diff_tab.set_departments(departments)

    def _on_version_published(self, _asset_id: int, _dept: str) -> None:
        self.versions_tab.refresh_current()
        self.tabs.setCurrentWidget(self.versions_tab)

    def _open_create_asset_dialog(self) -> None:
        dialog = CreateAssetDialog(existing_types=self._asset_types, parent=self)
        if not dialog.exec():
            return
        name, asset_type = dialog.values()
        self.global_loader.show_loading(f"Creating asset '{name}' ({asset_type})...")
        self._tasks.run(
            self._api.create_asset,
            name,
            asset_type,
            on_success=self._on_asset_created,
            on_error=self._on_create_error,
            on_finished=self.global_loader.hide_loading,
        )

    def _on_asset_created(self, asset: AssetItem) -> None:
        self._toasts.show(f"Created asset '{asset.name}' (#{asset.id}).", "ok")
        self._selected_asset = asset
        self.refresh_catalog()

    def _on_create_error(self, exc: Exception) -> None:
        if isinstance(exc, AMSConflictError):
            self._toasts.show(f"Type conflict (409): {exc}", "warn", duration_ms=5000)
        else:
            self._toasts.show(str(exc), "err", duration_ms=5000)

    def _open_settings_dialog(self) -> None:
        dialog = SettingsDialog(self._config, parent=self)
        if not dialog.exec():
            return
        self._config = dialog.updated_config()
        self._config.save()
        self._api.set_base_url(self._config.normalized_base_url())
        self._api.timeout = self._config.request_timeout
        self._api.transfer_timeout = self._config.transfer_timeout
        self._cache = LocalCacheManager(self._config.cache_dir)
        self.overview_tab._cache = self._cache
        self.diff_tab._cache = self._cache
        self.lbl_server.setText(f"API: {self._config.normalized_base_url()}")
        self._toasts.show("Settings saved. Reloading catalog...", "info")
        self.refresh_catalog()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        if not self._host_attached:
            self._host_attached = True
            self._host.attach_window(self)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._api.close()
        self._tasks.shutdown()
        super().closeEvent(event)
