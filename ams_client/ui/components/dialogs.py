"""Modal dialogs for creating assets and editing client settings."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...config import ClientConfig
from ...constants import DEFAULT_ASSET_TYPES


class CreateAssetDialog(QDialog):
    """Collects name & asset_type for POST /api/v1/assets."""

    def __init__(
        self,
        existing_types: list[str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Create New Asset")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("e.g. Robot_Guard")
        form.addRow("Asset Name:", self.txt_name)

        self.cmb_type = QComboBox()
        self.cmb_type.setEditable(True)
        types = list(dict.fromkeys([*(existing_types or []), *DEFAULT_ASSET_TYPES]))
        self.cmb_type.addItems(types)
        form.addRow("Asset Type:", self.cmb_type)

        layout.addLayout(form)

        self.lbl_error = QLabel("")
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setStyleSheet("color: #ff6b6b; font-size: 11px;")
        self.lbl_error.hide()
        layout.addWidget(self.lbl_error)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primary")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Create")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate_and_accept(self) -> None:
        if not self.txt_name.text().strip():
            self.lbl_error.setText("Asset name is required.")
            self.lbl_error.show()
            return
        if not self.cmb_type.currentText().strip():
            self.lbl_error.setText("Asset type is required.")
            self.lbl_error.show()
            return
        self.accept()

    def values(self) -> tuple[str, str]:
        return self.txt_name.text().strip(), self.cmb_type.currentText().strip()


class SettingsDialog(QDialog):
    """Edits connection, author, cache directory, and integrity settings."""

    def __init__(self, config: ClientConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("USD AMS Client Settings")
        self.setMinimumWidth(480)
        self._config = config

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_url = QLineEdit(config.api_base_url)
        self.txt_url.setPlaceholderText("http://localhost:8000/api/v1")
        form.addRow("API Base URL:", self.txt_url)

        self.txt_author = QLineEdit(config.author)
        form.addRow("Default Author / Reviewer:", self.txt_author)

        cache_row = QHBoxLayout()
        self.txt_cache = QLineEdit(config.cache_dir)
        btn_browse = QPushButton("Browse...")
        btn_browse.clicked.connect(self._pick_cache_dir)
        cache_row.addWidget(self.txt_cache, 1)
        cache_row.addWidget(btn_browse)
        form.addRow("Local Cache Dir:", cache_row)

        self.spin_timeout = QSpinBox()
        self.spin_timeout.setRange(5, 300)
        self.spin_timeout.setValue(config.request_timeout)
        self.spin_timeout.setSuffix(" s")
        form.addRow("API Timeout:", self.spin_timeout)

        self.spin_transfer = QSpinBox()
        self.spin_transfer.setRange(15, 900)
        self.spin_transfer.setValue(config.transfer_timeout)
        self.spin_transfer.setSuffix(" s")
        form.addRow("Transfer Timeout:", self.spin_transfer)

        self.chk_sha = QCheckBox("Verify SHA-256 checksums on manifest downloads")
        self.chk_sha.setChecked(config.auto_verify_sha256)
        form.addRow("", self.chk_sha)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primary")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_cache_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Local Cache Directory")
        if folder:
            self.txt_cache.setText(folder)

    def updated_config(self) -> ClientConfig:
        return ClientConfig(
            api_base_url=self.txt_url.text().strip(),
            author=self.txt_author.text().strip() or self._config.author,
            cache_dir=self.txt_cache.text().strip() or self._config.cache_dir,
            request_timeout=self.spin_timeout.value(),
            transfer_timeout=self.spin_transfer.value(),
            auto_verify_sha256=self.chk_sha.isChecked(),
        )
