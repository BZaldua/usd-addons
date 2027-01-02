"""Blender (bpy) host adapter isolating all Blender-specific USD operations."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from .base import BaseDCCHost, DCCHostError

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

_SUPPORTED_EXPORT_FORMATS = frozenset({"usd", "usda", "usdc"})


class BlenderHost(BaseDCCHost):
    """DCC host implementation for Blender using ``bpy.ops.wm.usd_import/export``."""

    @property
    def host_name(self) -> str:
        return "Blender"

    @property
    def can_export(self) -> bool:
        return True

    @property
    def can_import(self) -> bool:
        return True

    @staticmethod
    def _require_bpy():
        try:
            import bpy  # type: ignore

            return bpy
        except ImportError as exc:
            raise DCCHostError(
                "Blender (bpy) is not available. Run this tool inside Blender or pick a local USD file."
            ) from exc

    @classmethod
    def _get_context_override(cls, bpy) -> dict[str, Any]:
        window = bpy.context.window
        if window is None and bpy.data.window_managers:
            wm = bpy.data.window_managers[0]
            if wm.windows:
                window = wm.windows[0]
        if window is None:
            raise DCCHostError("No active Blender window detected.")

        scene = bpy.context.scene or (bpy.data.scenes[0] if bpy.data.scenes else None)
        if scene is None:
            raise DCCHostError("No active Blender scene detected.")

        return {
            "window": window,
            "workspace": window.workspace,
            "screen": window.screen,
            "scene": scene,
        }

    def import_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Import a USD/USDZ asset into the currently open Blender scene."""
        bpy = self._require_bpy()
        source = Path(filepath)
        if not source.is_file():
            raise DCCHostError(f"USD file does not exist: {source}")

        opts = dict(options or {})
        override = self._get_context_override(bpy)
        with bpy.context.temp_override(**override):
            try:
                result = bpy.ops.wm.usd_import(filepath=str(source), **opts)
            except Exception as exc:
                raise DCCHostError(f"USD import failed: {exc}") from exc

        if "FINISHED" not in result:
            raise DCCHostError(f"Blender USD import did not finish cleanly: {result}")
        return True

    def export_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Export the active Blender scene or selection to a USD file.

        Uses ``temp_override`` so calls originating from a PySide6 event handler
        execute reliably against Blender's active window/scene context.
        """
        bpy = self._require_bpy()
        opts = options or {}

        dest = Path(filepath)
        ext = dest.suffix.lower().lstrip(".")
        if ext not in _SUPPORTED_EXPORT_FORMATS:
            raise DCCHostError(f"Unsupported USD format: {dest.suffix or '(none)'}")

        dest.parent.mkdir(parents=True, exist_ok=True)
        override = self._get_context_override(bpy)

        selected_only = bool(
            opts.get("selected_objects_only", opts.get("selected_only", False))
        )
        export_materials = bool(opts.get("export_materials", True))
        export_textures = bool(opts.get("export_textures", export_materials))
        relative_paths = bool(opts.get("relative_paths", True))
        check_existing = bool(opts.get("check_existing", False))

        with bpy.context.temp_override(**override):
            try:
                result = bpy.ops.wm.usd_export(
                    filepath=str(dest),
                    check_existing=check_existing,
                    selected_objects_only=selected_only,
                    export_materials=export_materials,
                    export_textures=export_textures,
                    relative_paths=relative_paths,
                )
            except Exception as exc:
                raise DCCHostError(f"USD export failed: {exc}") from exc

        if "FINISHED" not in result or not dest.is_file():
            raise DCCHostError(f"Blender USD export did not finish cleanly: {result}")
        return True

    def get_current_scene_name(self) -> str:
        try:
            import bpy  # type: ignore
        except ImportError:
            return ""

        filepath = getattr(bpy.data, "filepath", "") or ""
        if filepath:
            return Path(filepath).stem
        scene = getattr(getattr(bpy, "context", None), "scene", None)
        return str(getattr(scene, "name", "") or "")

    def parent_window(self) -> QWidget | None:
        return None
