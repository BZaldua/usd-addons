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

from .ams_client.blender import addon_operator as ams_addon_operator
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

        # 2. Define temporal file path
        temp_dir = tempfile.gettempdir()
        temp_usd_path = os.path.join(temp_dir, "tmp_blender_sanity_check.usd")
        print(f"[Sanity Check] Exporting file to: {temp_usd_path}")

        # Context Override & Export
        window = None
        if bpy.context.window:
            window = bpy.context.window
        elif bpy.data.window_managers:
            wm = bpy.data.window_managers[0]
            if wm.windows:
                window = wm.windows[0]

        if not window:
            self.report({"ERROR"}, "No active Blender window detected")
            return {"CANCELLED"}

        workspace = window.workspace
        screen = window.screen
        scene = bpy.data.scenes[0] if bpy.data.scenes else bpy.context.scene
        print(
            f"[Sanity Check] Using Window: {window}, Workspace: {workspace}, Screen: {screen}, Scene: {scene}"
        )

        with bpy.context.temp_override(
            window=window, workspace=workspace, screen=screen, scene=scene
        ):
            try:
                bpy.ops.wm.usd_export(filepath=temp_usd_path, check_existing=False)
                print("[Sanity Check] USD file export completed.")
            except Exception as e:
                self.report({"ERROR"}, "Unable to export to USD for Sanity Check")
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
                {"ERROR", f"[Pipeline Error] Sanity Check error: {str(sanity_ex)}."}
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
    ams_addon_operator.register(add_topbar_menu=False)
    bpy.utils.register_class(TOPBAR_MT_pipeline_tools_menu)
    bpy.types.TOPBAR_MT_editor_menus.append(draw_menu_in_topbar)


def unregister():
    global qt_window_instance
    if qt_window_instance:
        qt_window_instance.close()
        qt_window_instance = None

    bpy.types.TOPBAR_MT_editor_menus.remove(draw_menu_in_topbar)
    bpy.utils.unregister_class(TOPBAR_MT_pipeline_tools_menu)
    ams_addon_operator.unregister()
    bpy.utils.unregister_class(WM_OT_open_sanity_check)
