"""Overview tab: turntable GIF preview, USDZ resolution, DCC host import, and manifest viewer."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt, Signal
from PySide6.QtGui import QGuiApplication, QMovie
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSlider,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...config import ClientConfig
from ...core.api_client import AMSApiClient
from ...core.cache import LocalCacheManager
from ...core.workers import TaskManager
from ...domain import AssetItem, ManifestFile, ResolveManifest
from ...exceptions import AMSNotFoundError
from ...hosts import BaseDCCHost, DCCHostError, detect_host
from ..components.loader import LoadingOverlay


class OverviewTab(QWidget):
    """Displays turntable GIF preview, Resolve (.usdz) actions, and manifest checksums."""

    notify = Signal(str, str)  # (message, kind)

    def __init__(
        self,
        api: AMSApiClient,
        tasks: TaskManager,
        cache: LocalCacheManager,
        config_provider,
        host: BaseDCCHost | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._api = api
        self._tasks = tasks
        self._cache = cache
        self._config_provider = config_provider
        self._host: BaseDCCHost = host if host is not None else detect_host()
        self._asset: AssetItem | None = None
        self._manifest: ResolveManifest | None = None
        self._gif_bytes: bytes = b""
        self._gif_buffer: QBuffer | None = None
        self._movie: QMovie | None = None

        self._build_ui()
        self.loader = LoadingOverlay(self)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, 1)

        # Left column: Turntable GIF Preview
        preview_box = QGroupBox("Turntable Preview (GIF)")
        preview_layout = QVBoxLayout(preview_box)

        self.lbl_preview = QLabel("Select an asset to load its turntable preview.")
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setMinimumSize(280, 280)
        self.lbl_preview.setStyleSheet(
            "background-color: #121418; border: 1px solid #2e343e; "
            "border-radius: 6px; color: #7d8798;"
        )
        preview_layout.addWidget(self.lbl_preview, 1)

        controls = QHBoxLayout()
        self.btn_play = QPushButton("Pause")
        self.btn_play.setEnabled(False)
        self.btn_play.clicked.connect(self._toggle_playback)

        self.slider_frame = QSlider(Qt.Orientation.Horizontal)
        self.slider_frame.setEnabled(False)
        self.slider_frame.valueChanged.connect(self._seek_frame)

        self.btn_save_gif = QPushButton("Save GIF")
        self.btn_save_gif.setEnabled(False)
        self.btn_save_gif.clicked.connect(self._save_preview_gif)

        self.btn_reload_preview = QPushButton("Refresh")
        self.btn_reload_preview.clicked.connect(self._fetch_preview)

        controls.addWidget(self.btn_play)
        controls.addWidget(self.slider_frame, 1)
        controls.addWidget(self.btn_save_gif)
        controls.addWidget(self.btn_reload_preview)
        preview_layout.addLayout(controls)

        splitter.addWidget(preview_box)

        # Right column: Asset Resolve & Manifest
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        actions_box = QGroupBox("Resolve Master Assembly")
        actions_layout = QVBoxLayout(actions_box)

        self.lbl_meta = QLabel("No asset selected.")
        self.lbl_meta.setWordWrap(True)
        self.lbl_meta.setObjectName("subtitle")
        actions_layout.addWidget(self.lbl_meta)

        btn_row = QHBoxLayout()
        self.btn_resolve = QPushButton("Download .USDZ")
        self.btn_resolve.setObjectName("primary")
        self.btn_resolve.clicked.connect(lambda: self._download_usdz(import_to_host=False))

        self.btn_import_host = QPushButton(self._host.import_button_label)
        self.btn_import_host.setObjectName("success")
        self.btn_import_host.setEnabled(self._host.can_import)
        self.btn_import_host.setToolTip(self._host.import_tooltip)
        self.btn_import_host.clicked.connect(
            lambda: self._download_usdz(import_to_host=True)
        )

        self.btn_manifest = QPushButton("Load Manifest")
        self.btn_manifest.clicked.connect(self._fetch_manifest)

        btn_row.addWidget(self.btn_resolve)
        btn_row.addWidget(self.btn_import_host)
        btn_row.addWidget(self.btn_manifest)
        actions_layout.addLayout(btn_row)
        right_layout.addWidget(actions_box)

        manifest_box = QGroupBox("Resolve Manifest (Pre-signed URLs & SHA-256)")
        manifest_layout = QVBoxLayout(manifest_box)

        self.lbl_manifest_info = QLabel("Manifest not loaded.")
        self.lbl_manifest_info.setObjectName("subtitle")
        manifest_layout.addWidget(self.lbl_manifest_info)

        self.tbl_manifest = QTableWidget(0, 4)
        self.tbl_manifest.setHorizontalHeaderLabels(["Role", "Path", "SHA-256", "Size"])
        self.tbl_manifest.setAlternatingRowColors(True)
        self.tbl_manifest.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_manifest.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.tbl_manifest.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        manifest_layout.addWidget(self.tbl_manifest, 1)

        m_actions = QHBoxLayout()
        self.btn_copy_sha = QPushButton("Copy Selected SHA-256")
        self.btn_copy_sha.clicked.connect(self._copy_selected_sha)
        self.btn_copy_url = QPushButton("Copy Pre-signed URL")
        self.btn_copy_url.clicked.connect(self._copy_selected_url)
        self.btn_download_item = QPushButton("Download Selected File")
        self.btn_download_item.clicked.connect(self._download_selected_manifest_file)
        m_actions.addWidget(self.btn_copy_sha)
        m_actions.addWidget(self.btn_copy_url)
        m_actions.addWidget(self.btn_download_item)
        manifest_layout.addLayout(m_actions)

        right_layout.addWidget(manifest_box, 1)

        variants_box = QGroupBox("VariantSets, Proxies (purpose) && extentsHint")
        variants_layout = QVBoxLayout(variants_box)
        self.tree_variants = QTreeWidget()
        self.tree_variants.setHeaderLabels(["VariantSet / Variant / Extent", "Details"])
        self.tree_variants.header().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tree_variants.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.tree_variants.setMaximumHeight(165)
        variants_layout.addWidget(self.tree_variants)
        right_layout.addWidget(variants_box)

        splitter.addWidget(right)
        splitter.setSizes([380, 560])

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_asset(self, asset: AssetItem) -> None:
        self._asset = asset
        self._manifest = None
        self.tbl_manifest.setRowCount(0)
        self.tree_variants.clear()
        self.lbl_manifest_info.setText("Loading manifest...")
        self.lbl_meta.setText(
            f"Asset: <b>{asset.name}</b> &nbsp;|&nbsp; "
            f"Type: <b>{asset.asset_type}</b> &nbsp;|&nbsp; "
            f"ID: <b>#{asset.id}</b>"
            + (
                f" &nbsp;|&nbsp; Master: <b>v{asset.latest_master_version:03d}</b>"
                if asset.latest_master_version
                else ""
            )
        )
        self._clear_movie()
        self._fetch_preview()
        self._fetch_manifest()

    # ------------------------------------------------------------------
    # Preview GIF handling
    # ------------------------------------------------------------------

    def _clear_movie(self) -> None:
        if self._movie is not None:
            self._movie.stop()
            self.lbl_preview.setMovie(None)
            self._movie.deleteLater()
            self._movie = None
        if self._gif_buffer is not None:
            self._gif_buffer.close()
            self._gif_buffer = None
        self._gif_bytes = b""
        self.btn_play.setEnabled(False)
        self.btn_save_gif.setEnabled(False)
        self.slider_frame.setEnabled(False)
        self.slider_frame.setRange(0, 0)

    def _fetch_preview(self) -> None:
        if self._asset is None:
            return
        asset = self._asset
        self.loader.show_loading(f"Loading turntable preview for {asset.name}...")
        self._tasks.run(
            self._api.download_preview_gif,
            asset.id,
            on_success=lambda data: self._on_preview_loaded(asset, data),
            on_error=self._on_preview_error,
            on_finished=self.loader.hide_loading,
            inject_progress=True,
        )

    def _on_preview_loaded(self, asset: AssetItem, data: bytes) -> None:
        if self._asset is None or self._asset.id != asset.id:
            return
        self._clear_movie()
        if not data:
            self.lbl_preview.setText("No preview GIF available.")
            return

        self._gif_bytes = data
        self._gif_buffer = QBuffer(self)
        self._gif_buffer.setData(QByteArray(data))
        self._gif_buffer.open(QIODevice.OpenModeFlag.ReadOnly)

        movie = QMovie(self._gif_buffer, b"gif", self)
        if not movie.isValid():
            self.lbl_preview.setText("Preview data is not a valid GIF.")
            movie.deleteLater()
            return

        self._movie = movie
        self.lbl_preview.setMovie(movie)
        movie.frameChanged.connect(self._sync_frame_slider)
        movie.start()

        count = movie.frameCount()
        self.btn_play.setEnabled(True)
        self.btn_play.setText("Pause")
        self.btn_save_gif.setEnabled(True)
        if count > 1:
            self.slider_frame.setEnabled(True)
            self.slider_frame.setRange(0, count - 1)
        else:
            self.slider_frame.setEnabled(False)

        # Cache locally for quick reuse
        self._cache.write_bytes(self._cache.preview_path(asset.id, asset.name), data)

    def _on_preview_error(self, exc: Exception) -> None:
        if isinstance(exc, AMSNotFoundError):
            self.lbl_preview.setText("No master turntable preview rendered yet.")
            self.notify.emit("No approved master preview available yet.", "info")
            return
        self.lbl_preview.setText(f"Failed to load preview:\n{exc}")
        self.notify.emit(str(exc), "warn")

    def _toggle_playback(self) -> None:
        if self._movie is None:
            return
        if self._movie.state() == QMovie.MovieState.Running:
            self._movie.setPaused(True)
            self.btn_play.setText("Play")
        else:
            self._movie.setPaused(False)
            self.btn_play.setText("Pause")

    def _sync_frame_slider(self, frame_number: int) -> None:
        if self.slider_frame.isEnabled() and not self.slider_frame.isSliderDown():
            self.slider_frame.blockSignals(True)
            self.slider_frame.setValue(frame_number)
            self.slider_frame.blockSignals(False)

    def _seek_frame(self, frame_number: int) -> None:
        if self._movie is None:
            return
        self._movie.setPaused(True)
        self.btn_play.setText("Play")
        self._movie.jumpToFrame(frame_number)

    def _save_preview_gif(self) -> None:
        if not self._gif_bytes or self._asset is None:
            return
        default_name = f"{self._asset.name}_preview.gif"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Turntable GIF", default_name, "GIF Image (*.gif)"
        )
        if path:
            Path(path).write_bytes(self._gif_bytes)
            self.notify.emit(f"Saved preview to {path}", "ok")

    # ------------------------------------------------------------------
    # Resolve USDZ & Manifest
    # ------------------------------------------------------------------

    def _download_usdz(self, *, import_to_host: bool) -> None:
        if self._asset is None:
            return
        asset = self._asset
        if import_to_host:
            dest = self._cache.usdz_path(asset.id, asset.name)
        else:
            picked, _ = QFileDialog.getSaveFileName(
                self,
                "Save Resolved USDZ",
                f"{asset.name}_master.usdz",
                "USDZ Package (*.usdz)",
            )
            if not picked:
                return
            dest = Path(picked)

        self.loader.show_loading(f"Resolving {asset.name} (.usdz)...")
        self.btn_resolve.setEnabled(False)
        self.btn_import_host.setEnabled(False)

        self._tasks.run(
            self._api.download_resolved_usdz,
            asset.id,
            dest,
            on_progress=lambda cur, tot: self.loader.update_progress(
                cur, tot, f"Downloading {asset.name}.usdz..."
            ),
            on_success=lambda path: self._on_usdz_ready(path, import_to_host=import_to_host),
            on_error=lambda exc: self.notify.emit(
                "No approved master assembly available yet."
                if isinstance(exc, AMSNotFoundError)
                else str(exc),
                "info" if isinstance(exc, AMSNotFoundError) else "err",
            ),
            on_finished=self._finish_resolve,
            inject_progress=True,
        )

    def _finish_resolve(self) -> None:
        self.loader.hide_loading()
        self.btn_resolve.setEnabled(True)
        self.btn_import_host.setEnabled(self._host.can_import)

    def _on_usdz_ready(self, path: Path, *, import_to_host: bool) -> None:
        if import_to_host:
            try:
                ok = self._host.import_usd(str(path))
                if ok:
                    if self._host.is_dcc:
                        self.notify.emit(
                            f"Imported {path.name} into {self._host.host_name}.", "ok"
                        )
                    else:
                        self.notify.emit(f"Opened {path.name}.", "ok")
                else:
                    self.notify.emit(
                        f"{self._host.host_name} import did not complete for {path.name}.",
                        "warn",
                    )
            except DCCHostError as exc:
                self.notify.emit(str(exc), "err")
        else:
            self.notify.emit(f"Resolved USDZ saved to {path}", "ok")

    def _fetch_manifest(self) -> None:
        if self._asset is None:
            return
        asset = self._asset
        self.loader.show_loading(f"Fetching resolve manifest for {asset.name}...")
        self._tasks.run(
            self._api.get_resolve_manifest,
            asset.id,
            on_success=lambda m: self._on_manifest_loaded(asset, m),
            on_error=self._on_manifest_error,
            on_finished=self.loader.hide_loading,
        )

    def _on_manifest_loaded(self, asset: AssetItem, manifest: ResolveManifest) -> None:
        if self._asset is None or self._asset.id != asset.id:
            return
        self._manifest = manifest
        ver = f"v{manifest.master_version:03d}" if manifest.master_version else "latest"
        expiry = (
            f" | URLs expire in {manifest.expires_in_seconds}s"
            if manifest.expires_in_seconds
            else ""
        )
        self.lbl_manifest_info.setText(
            f"Master {ver} | {len(manifest.files)} files{expiry}"
        )
        self.tbl_manifest.setRowCount(len(manifest.files))
        for row, entry in enumerate(manifest.files):
            self.tbl_manifest.setItem(row, 0, QTableWidgetItem(entry.role))
            self.tbl_manifest.setItem(row, 1, QTableWidgetItem(entry.path))
            sha_short = f"{entry.sha256[:16]}..." if len(entry.sha256) > 16 else entry.sha256
            sha_item = QTableWidgetItem(sha_short)
            sha_item.setToolTip(entry.sha256)
            self.tbl_manifest.setItem(row, 2, sha_item)
            size_text = f"{entry.size_bytes:,} B" if entry.size_bytes is not None else "-"
            self.tbl_manifest.setItem(row, 3, QTableWidgetItem(size_text))

        self._render_variants_manifest(manifest.variants_manifest)

    def _render_variants_manifest(self, variants_manifest: dict) -> None:
        self.tree_variants.clear()
        if not variants_manifest:
            self.tree_variants.addTopLevelItem(
                QTreeWidgetItem(["No variants_manifest reported.", ""])
            )
            return

        for key, value in variants_manifest.items():
            if key == "extentsHint":
                ext_item = QTreeWidgetItem(["extentsHint (BBoxCache)", str(value)])
                self.tree_variants.addTopLevelItem(ext_item)
                continue
            if isinstance(value, dict):
                set_item = QTreeWidgetItem([str(key), "VariantSet"])
                for var_name, var_info in value.items():
                    if isinstance(var_info, dict):
                        parts = []
                        if var_info.get("version_number") is not None:
                            parts.append(f"v{int(var_info['version_number']):03d}")
                        if var_info.get("render_purpose") or var_info.get("render"):
                            parts.append("render (Payload)")
                        if var_info.get("proxy_storage_key") or var_info.get("proxy"):
                            parts.append("proxy (Ref .usdc)")
                        if var_info.get("default"):
                            parts.append("default")
                        detail = " | ".join(parts) or str(var_info.get("storage_key") or "")
                    else:
                        detail = str(var_info)
                    set_item.addChild(QTreeWidgetItem([str(var_name), detail]))
                self.tree_variants.addTopLevelItem(set_item)
            else:
                self.tree_variants.addTopLevelItem(QTreeWidgetItem([str(key), str(value)]))
        self.tree_variants.expandAll()

    def _on_manifest_error(self, exc: Exception) -> None:
        self.tree_variants.clear()
        if isinstance(exc, AMSNotFoundError):
            self.lbl_manifest_info.setText("No approved master assembly yet.")
            self.notify.emit("No approved master manifest available yet.", "info")
            return
        self.lbl_manifest_info.setText(f"Manifest unavailable: {exc}")
        self.notify.emit(str(exc), "warn")

    def _selected_manifest_entry(self) -> ManifestFile | None:
        if self._manifest is None:
            return None
        row = self.tbl_manifest.currentRow()
        if row < 0 or row >= len(self._manifest.files):
            return None
        return self._manifest.files[row]

    def _copy_selected_sha(self) -> None:
        entry = self._selected_manifest_entry()
        if not entry or not entry.sha256:
            self.notify.emit("Select a manifest row with a SHA-256 checksum.", "warn")
            return
        QGuiApplication.clipboard().setText(entry.sha256)
        self.notify.emit("SHA-256 checksum copied to clipboard.", "ok")

    def _copy_selected_url(self) -> None:
        entry = self._selected_manifest_entry()
        if not entry or not entry.url:
            self.notify.emit("Select a manifest row with a pre-signed URL.", "warn")
            return
        QGuiApplication.clipboard().setText(entry.url)
        self.notify.emit("Pre-signed URL copied to clipboard.", "ok")

    def _download_selected_manifest_file(self) -> None:
        entry = self._selected_manifest_entry()
        if not entry or not entry.url:
            self.notify.emit("Select a manifest file to download.", "warn")
            return
        suggested = Path(entry.path).name or "asset_file"
        picked, _ = QFileDialog.getSaveFileName(self, "Save Manifest File", suggested)
        if not picked:
            return

        cfg: ClientConfig = self._config_provider()
        self.loader.show_loading(f"Downloading {suggested}...")
        self._tasks.run(
            self._api.download_url_to_file,
            entry.url,
            Path(picked),
            expected_sha256=entry.sha256,
            verify_sha256=cfg.auto_verify_sha256,
            on_progress=lambda cur, tot: self.loader.update_progress(
                cur, tot, f"Downloading {suggested}..."
            ),
            on_success=lambda p: self.notify.emit(
                f"Downloaded & verified {p.name}"
                if cfg.auto_verify_sha256 and entry.sha256
                else f"Downloaded {p.name}",
                "ok",
            ),
            on_error=lambda exc: self.notify.emit(str(exc), "err"),
            on_finished=self.loader.hide_loading,
            inject_progress=True,
        )
