"""Standalone OS host adapter used outside Blender and Autodesk Maya."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .base import BaseDCCHost, DCCHostError

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

logger = logging.getLogger(__name__)


class StandaloneHost(BaseDCCHost):
    """Fallback host when no DCC Python runtime is detected."""

    @property
    def host_name(self) -> str:
        return "Standalone"

    @property
    def can_export(self) -> bool:
        return False

    @property
    def can_import(self) -> bool:
        return True

    @property
    def is_dcc(self) -> bool:
        return False

    @property
    def import_button_label(self) -> str:
        return "Open in Folder"

    @property
    def import_tooltip(self) -> str:
        if shutil.which("usdview"):
            return "Resolve the master USDZ and launch usdview (or reveal in folder)."
        return "Resolve the master USDZ and open its containing folder."

    @property
    def export_tooltip(self) -> str:
        return "Scene export is disabled in Standalone mode. Launch inside Blender or Maya."

    def import_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Open a resolved USD/USDZ in ``usdview`` if available, else the OS file explorer."""
        source = Path(filepath).expanduser().resolve()
        if not source.is_file():
            raise DCCHostError(f"USD file does not exist: {source}")

        opts = options or {}
        force_folder = bool(opts.get("open_folder", False))
        usdview_bin = None if force_folder else shutil.which("usdview")

        if usdview_bin:
            try:
                subprocess.Popen([usdview_bin, str(source)])
                return True
            except OSError as exc:
                logger.warning("Failed to launch usdview (%s); falling back to folder.", exc)

        return self._reveal_in_file_explorer(source)

    def export_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Scene export is unsupported in Standalone mode."""
        logger.warning(
            "StandaloneHost.export_usd called for '%s', but export is disabled.",
            filepath,
        )
        return False

    def get_current_scene_name(self) -> str:
        return ""

    def parent_window(self) -> QWidget | None:
        return None

    @staticmethod
    def _reveal_in_file_explorer(source: Path) -> bool:
        try:
            if sys.platform.startswith("win"):
                try:
                    subprocess.Popen(["explorer", f"/select,{source}"])
                except OSError:
                    os.startfile(str(source.parent))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(source)])
            else:
                subprocess.Popen(["xdg-open", str(source.parent)])
            return True
        except OSError as exc:
            raise DCCHostError(f"Failed to open containing folder for {source}: {exc}") from exc
