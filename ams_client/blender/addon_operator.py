"""Blender operator and TopBar menu registration for the USD AMS Client."""

from __future__ import annotations

import sys

_qt_window_instance = None


def register() -> None:
    """Register the operator and menu item inside Blender."""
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
                from ..ui.main_window import AMSMainWindow

                if _qt_window_instance is not None:
                    try:
                        _qt_window_instance.close()
                    except RuntimeError:
                        pass

                _qt_window_instance = AMSMainWindow()
                _qt_window_instance.destroyed.connect(lambda *_: _clear_window_ref())
                _qt_window_instance.show()
                _qt_window_instance.raise_()
                _qt_window_instance.activateWindow()
                return {"FINISHED"}
            except Exception as exc:
                _qt_window_instance = None
                self.report({"ERROR"}, f"[USD AMS] Failed to open window: {exc}")
                return {"CANCELLED"}

    class TOPBAR_MT_ams_pipeline_menu(bpy.types.Menu):
        bl_label = "AMS Pipeline"
        bl_idname = "TOPBAR_MT_ams_pipeline_menu"

        def draw(self, ctx):
            self.layout.operator(
                "wm.open_usd_ams_client",
                text="USD AMS Client",
                icon="ASSET_MANAGER",
            )

    def draw_menu_in_topbar(self, ctx):
        self.layout.menu("TOPBAR_MT_ams_pipeline_menu")

    globals()["WM_OT_open_ams_client"] = WM_OT_open_ams_client
    globals()["TOPBAR_MT_ams_pipeline_menu"] = TOPBAR_MT_ams_pipeline_menu
    globals()["_draw_menu_in_topbar"] = draw_menu_in_topbar

    bpy.utils.register_class(WM_OT_open_ams_client)
    bpy.utils.register_class(TOPBAR_MT_ams_pipeline_menu)
    bpy.types.TOPBAR_MT_editor_menus.append(draw_menu_in_topbar)


def _clear_window_ref() -> None:
    global _qt_window_instance
    _qt_window_instance = None


def unregister() -> None:
    """Unregister the operator and menu item inside Blender."""
    import bpy  # type: ignore

    global _qt_window_instance
    if _qt_window_instance is not None:
        try:
            _qt_window_instance.close()
        except RuntimeError:
            pass
        _qt_window_instance = None

    draw_fn = globals().get("_draw_menu_in_topbar")
    if draw_fn is not None:
        try:
            bpy.types.TOPBAR_MT_editor_menus.remove(draw_fn)
        except ValueError:
            pass

    for cls_name in ("TOPBAR_MT_ams_pipeline_menu", "WM_OT_open_ams_client"):
        cls = globals().get(cls_name)
        if cls is not None:
            try:
                bpy.utils.unregister_class(cls)
            except RuntimeError:
                pass
