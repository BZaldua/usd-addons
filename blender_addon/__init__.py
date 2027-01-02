bl_info = {
    "name": "Pipeline Tools",
    "author": "BZaldua",
    "version": (1, 0),
    "blender": (5, 2, 1),
    "location": "TopBar > Pipeline tools",
    "description": "Personalized pipeline tools (Sanity Check & USD AMS Client)",
    "category": "Development",
}

import os
import sys
import tempfile

import bpy

from . import ams_operator
from .ams_client.hosts.base import DCCHostError
from .ams_client.hosts.blender import BlenderHost
from .usd_checker.errors import SanityCheckException
from .usd_checker.ui_window import SanityCheckWindow

qt_window_instance = None


class WM_OT_open_sanity_check(bpy.types.Operator):
    bl_idname = "wm.open_sanity_check"
    bl_label = "Sanity Check"
    bl_description = "Run Sanity Check"

    def execute(self, ctx):
        from PySide6.QtWidgets import QApplication

        global qt_window_instance

        if "PySide6" not in sys.modules:
            self.report({"ERROR"}, "PySide6 not installed in Blender's Python.")
            return {"CANCELLED"}

        app = QApplication.instance()
        if not app:
            app = QApplication(sys.argv)

        current_blender_file = bpy.data.filepath
        if not current_blender_file:
            self.report({"ERROR"}, "Please save your file before running Sanity Check")
            return {"CANCELLED"}

        # Export active scene via the shared BlenderHost adapter
        temp_dir = tempfile.gettempdir()
        temp_usd_path = os.path.join(temp_dir, "tmp_blender_sanity_check.usd")
        print(f"[Sanity Check] Exporting file to: {temp_usd_path}")

        try:
            BlenderHost().export_usd(temp_usd_path)
            print("[Sanity Check] USD file export completed.")
        except DCCHostError as exc:
            self.report({"ERROR"}, f"Unable to export to USD for Sanity Check: {exc}")
            return {"CANCELLED"}

        try:
            qt_window_instance = SanityCheckWindow(temp_usd_path)

            qt_window_instance.show()
            qt_window_instance.raise_()
            qt_window_instance.activateWindow()

            return {"FINISHED"}
        except SanityCheckException as sanity_ex:
            qt_window_instance = None
            self.report(
                {"ERROR"}, f"[Pipeline Error] Sanity Check error: {str(sanity_ex)}."
            )
            return {"CANCELLED"}
        except Exception as generic_err:
            qt_window_instance = None
            self.report(
                {"ERROR"},
                f"[Pipeline Error] Unexpected Sanity Check error: {str(generic_err)}",
            )
            return {"CANCELLED"}


class TOPBAR_MT_pipeline_tools_menu(bpy.types.Menu):
    bl_label = "Pipeline tools"
    bl_idname = "TOPBAR_MT_pipeline_tools_menu"

    def draw(self, ctx):
        layout = self.layout
        layout.operator("wm.open_sanity_check", text="Sanity Check", icon="CHECKMARK")
        layout.operator(
            "wm.open_usd_ams_client",
            text="USD AMS Client",
            icon="ASSET_MANAGER",
        )


def draw_menu_in_topbar(self, ctx):
    layout = self.layout
    layout.menu("TOPBAR_MT_pipeline_tools_menu")


def register():
    bpy.utils.register_class(WM_OT_open_sanity_check)
    ams_operator.register()
    bpy.utils.register_class(TOPBAR_MT_pipeline_tools_menu)
    bpy.types.TOPBAR_MT_editor_menus.append(draw_menu_in_topbar)


def unregister():
    global qt_window_instance
    if qt_window_instance:
        qt_window_instance.close()
        qt_window_instance = None

    bpy.types.TOPBAR_MT_editor_menus.remove(draw_menu_in_topbar)
    bpy.utils.unregister_class(TOPBAR_MT_pipeline_tools_menu)
    ams_operator.unregister()
    bpy.utils.unregister_class(WM_OT_open_sanity_check)
