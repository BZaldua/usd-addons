"""Autodesk Maya Python API host adapter isolating all ``maya`` imports."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .base import BaseDCCHost, DCCHostError

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

logger = logging.getLogger(__name__)

_MAYA_USD_PLUGIN = "mayaUsdPlugin"
_SUPPORTED_EXPORT_FORMATS = frozenset({"usd", "usda", "usdc"})


class MayaHost(BaseDCCHost):
    """DCC host implementation for Autodesk Maya using ``mayaUsdPlugin``."""

    @property
    def host_name(self) -> str:
        return "Maya"

    @property
    def can_export(self) -> bool:
        return True

    @property
    def can_import(self) -> bool:
        return True

    @property
    def import_button_label(self) -> str:
        return "Import into Maya"

    @staticmethod
    def _require_maya_cmds():
        try:
            import maya.cmds as cmds  # type: ignore

            return cmds
        except ImportError as exc:
            raise DCCHostError(
                "Autodesk Maya (maya.cmds) is not available in this runtime."
            ) from exc

    @staticmethod
    def _ensure_usd_plugin(cmds) -> None:
        if not hasattr(cmds, "pluginInfo") or not hasattr(cmds, "loadPlugin"):
            return
        try:
            loaded = bool(cmds.pluginInfo(_MAYA_USD_PLUGIN, query=True, loaded=True))
            if not loaded:
                cmds.loadPlugin(_MAYA_USD_PLUGIN, quiet=True)
        except Exception as exc:
            raise DCCHostError(
                f"Failed to load Maya USD plugin '{_MAYA_USD_PLUGIN}': {exc}"
            ) from exc

    def import_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Import a USD/USDZ asset into the active Maya scene.

        Supports two modes via ``options["mode"]``:
        - ``"import"`` (default): imports via ``maya.cmds.mayaUSDImport``.
        - ``"proxy_shape"``: creates a non-destructive ``mayaUsdProxyShape`` node
          pointing at ``filepath`` (standard Maya USD stage workflow).
        """
        cmds = self._require_maya_cmds()
        source = Path(filepath)
        if not source.is_file():
            raise DCCHostError(f"USD file does not exist: {source}")

        self._ensure_usd_plugin(cmds)
        opts = options or {}
        mode = str(opts.get("mode", "import")).lower()

        if mode == "proxy_shape":
            return self._import_as_proxy_shape(cmds, source, opts)
        return self._import_via_usd_command(cmds, source, opts)

    @staticmethod
    def _import_via_usd_command(cmds, source: Path, options: dict[str, Any]) -> bool:
        try:
            if hasattr(cmds, "mayaUSDImport"):
                kwargs: dict[str, Any] = {
                    "file": str(source),
                    "readAnimData": bool(options.get("read_anim_data", True)),
                }
                if "shading_mode" in options:
                    kwargs["shadingMode"] = options["shading_mode"]
                cmds.mayaUSDImport(**kwargs)
            else:
                cmds.file(
                    str(source),
                    i=True,
                    type="USD Import",
                    ignoreVersion=True,
                    mergeNamespacesOnClash=False,
                    namespace=str(options.get("namespace", source.stem)),
                )
            return True
        except Exception as exc:
            raise DCCHostError(f"Maya USD import failed: {exc}") from exc

    @staticmethod
    def _import_as_proxy_shape(cmds, source: Path, options: dict[str, Any]) -> bool:
        try:
            node_name = str(options.get("node_name", f"{source.stem}ProxyShape"))
            shape = cmds.createNode("mayaUsdProxyShape", name=node_name)
            cmds.setAttr(f"{shape}.filePath", str(source), type="string")
            return True
        except Exception as exc:
            raise DCCHostError(f"Maya mayaUsdProxyShape creation failed: {exc}") from exc

    def export_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Export the active Maya scene or selection to a USD file."""
        cmds = self._require_maya_cmds()
        opts = options or {}

        dest = Path(filepath)
        ext = dest.suffix.lower().lstrip(".")
        if ext not in _SUPPORTED_EXPORT_FORMATS:
            raise DCCHostError(f"Unsupported USD format: {dest.suffix or '(none)'}")

        dest.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_usd_plugin(cmds)

        selected_only = bool(opts.get("selected_only", False))
        export_materials = bool(opts.get("export_materials", True))
        shading_mode = str(
            opts.get("shading_mode", "useRegistry" if export_materials else "none")
        )
        default_usd_format = "usdc" if ext == "usdc" else "usda"

        try:
            cmds.mayaUSDExport(
                file=str(dest),
                selection=selected_only,
                shadingMode=shading_mode,
                exportUVs=bool(opts.get("export_uvs", True)),
                defaultUSDFormat=default_usd_format,
            )
        except Exception as exc:
            raise DCCHostError(f"Maya USD export failed: {exc}") from exc

        if not dest.is_file():
            raise DCCHostError(f"Maya USD export did not produce output file: {dest}")
        return True

    def get_current_scene_name(self) -> str:
        try:
            import maya.cmds as cmds  # type: ignore
        except ImportError:
            return ""

        try:
            scene_path = cmds.file(query=True, sceneName=True) or ""
            return Path(scene_path).stem if scene_path else ""
        except Exception:
            return ""

    def parent_window(self) -> QWidget | None:
        """Return Maya's main QWidget window using OpenMayaUI and shiboken6."""
        try:
            import maya.OpenMayaUI as omui  # type: ignore
            from PySide6.QtWidgets import QWidget
            from shiboken6 import wrapInstance  # type: ignore

            ptr = omui.MQtUtil.mainWindow()
            if ptr is None:
                return None
            return wrapInstance(int(ptr), QWidget)
        except Exception as exc:
            logger.debug("Could not resolve Maya main window: %s", exc)
            return None
