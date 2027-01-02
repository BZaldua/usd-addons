"""Blender operator registration for launching the USD AMS Client."""

from __future__ import annotations

import sys

_qt_window_instance = None


def _clear_window_ref(*_args) -> None:
    global _qt_window_instance
    _qt_window_instance = None


def _close_active_window() -> None:
    global _qt_window_instance
    if _qt_window_instance is None:
        return
    previous = _qt_window_instance
    _qt_window_instance = None
    try:
        previous.destroyed.disconnect()
    except (RuntimeError, TypeError):
        pass
    try:
        previous.close()
    except RuntimeError:
        pass


def register() -> None:
    """Register the ``wm.open_usd_ams_client`` operator inside Blender."""
    import bpy  # type: ignore

    class WM_OT_open_ams_client(bpy.types.Operator):
        bl_idname = "wm.open_usd_ams_client"
        bl_label = "USD AMS Client"
        bl_description = "Open the USD Asset Management System (AMS) browser and pipeline client"

        def execute(self, ctx):
            global _qt_window_instance

            try:
                from PySide6.QtWidgets import QApplication
            except ImportError:
                self.report(
                    {"ERROR"},
                    "PySide6 is not installed in Blender's Python interpreter. "
                    "Install PySide6 and requests into Blender's Python.",
                )
                return {"CANCELLED"}

            try:
                import requests  # noqa: F401
            except ImportError:
                self.report(
                    {"ERROR"},
                    "requests is not installed in Blender's Python interpreter.",
                )
                return {"CANCELLED"}

            app = QApplication.instance()
            if app is None:
                app = QApplication(sys.argv)

            try:
                from .ams_client.hosts.blender import BlenderHost
                from .ams_client.ui.main_window import AMSMainWindow

                _close_active_window()

                window = AMSMainWindow(host=BlenderHost())
                _qt_window_instance = window
                window.destroyed.connect(_clear_window_ref)
                window.show()
                window.raise_()
                window.activateWindow()
                return {"FINISHED"}
            except Exception as exc:
                _qt_window_instance = None
                self.report({"ERROR"}, f"[USD AMS] Failed to open window: {exc}")
                return {"CANCELLED"}

    globals()["WM_OT_open_ams_client"] = WM_OT_open_ams_client
    bpy.utils.register_class(WM_OT_open_ams_client)


def unregister() -> None:
    """Close any active client window and unregister the operator inside Blender."""
    import bpy  # type: ignore

    _close_active_window()

    cls = globals().pop("WM_OT_open_ams_client", None)
    if cls is not None:
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
