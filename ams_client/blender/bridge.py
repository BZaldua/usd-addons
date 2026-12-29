"""Safe bpy bridge for exporting and importing USD/USDZ files inside Blender."""

from __future__ import annotations

import tempfile
from pathlib import Path


class BlenderBridgeError(RuntimeError):
    """Raised when a Blender USD operation fails or bpy is unavailable."""


def is_blender_available() -> bool:
    """Return True when running inside Blender's embedded Python interpreter."""
    try:
        import bpy  # type: ignore  # noqa: F401

        return True
    except ImportError:
        return False


def get_current_blend_filepath() -> str:
    """Return the active .blend filepath, or an empty string outside Blender."""
    if not is_blender_available():
        return ""
    import bpy  # type: ignore

    return str(bpy.data.filepath or "")


def _get_context_override():
    import bpy  # type: ignore

    window = bpy.context.window
    if window is None and bpy.data.window_managers:
        wm = bpy.data.window_managers[0]
        if wm.windows:
            window = wm.windows[0]
    if window is None:
        raise BlenderBridgeError("No active Blender window detected.")

    scene = bpy.context.scene or (bpy.data.scenes[0] if bpy.data.scenes else None)
    if scene is None:
        raise BlenderBridgeError("No active Blender scene detected.")

    return {
        "window": window,
        "workspace": window.workspace,
        "screen": window.screen,
        "scene": scene,
    }


def export_current_scene_to_usd(
    *,
    usd_format: str = "usda",
    selected_only: bool = False,
    export_materials: bool = True,
    export_textures: bool = True,
    relative_paths: bool = True,
    output_path: str | Path | None = None,
) -> Path:
    """Export the active Blender scene or selection to a USD file.

    Uses `temp_override` so calls originating from a PySide6 event handler
    execute reliably against Blender's active window/scene context.
    """
    if not is_blender_available():
        raise BlenderBridgeError(
            "Blender (bpy) is not available. Run this tool inside Blender or pick a local USD file."
        )

    import bpy  # type: ignore

    ext = usd_format.lower().lstrip(".")
    if ext not in ("usd", "usda", "usdc"):
        raise BlenderBridgeError(f"Unsupported USD format: {usd_format}")

    if output_path is None:
        stem = Path(bpy.data.filepath).stem if bpy.data.filepath else "untitled_export"
        dest = Path(tempfile.gettempdir()) / "usd_ams_exports" / f"{stem}.{ext}"
    else:
        dest = Path(output_path)

    dest.parent.mkdir(parents=True, exist_ok=True)
    override = _get_context_override()

    with bpy.context.temp_override(**override):
        try:
            result = bpy.ops.wm.usd_export(
                filepath=str(dest),
                check_existing=False,
                selected_objects_only=selected_only,
                export_materials=export_materials,
                export_textures=export_textures,
                relative_paths=relative_paths,
            )
        except Exception as exc:
            raise BlenderBridgeError(f"USD export failed: {exc}") from exc

    if "FINISHED" not in result or not dest.is_file():
        raise BlenderBridgeError(f"Blender USD export did not finish cleanly: {result}")
    return dest


def import_usd_into_scene(file_path: str | Path) -> None:
    """Import a USD/USDZ asset into the currently open Blender scene."""
    if not is_blender_available():
        raise BlenderBridgeError(
            "Blender (bpy) is not available. Open the downloaded USDZ inside Blender."
        )

    import bpy  # type: ignore

    source = Path(file_path)
    if not source.is_file():
        raise BlenderBridgeError(f"USD file does not exist: {source}")

    override = _get_context_override()
    with bpy.context.temp_override(**override):
        try:
            result = bpy.ops.wm.usd_import(filepath=str(source))
        except Exception as exc:
            raise BlenderBridgeError(f"USD import failed: {exc}") from exc

    if "FINISHED" not in result:
        raise BlenderBridgeError(f"Blender USD import did not finish cleanly: {result}")
