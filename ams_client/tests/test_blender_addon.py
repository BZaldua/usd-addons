"""Unit tests for Blender add-on registration and menu integration."""

from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from ams_client.blender import addon_operator


def _make_fake_bpy():
    bpy = types.ModuleType("bpy")

    class _BaseOperator:
        pass

    class _BaseMenu:
        pass

    bpy_types = types.SimpleNamespace(
        Operator=_BaseOperator,
        Menu=_BaseMenu,
        TOPBAR_MT_editor_menus=MagicMock(),
    )
    bpy_types.TOPBAR_MT_editor_menus._items = []
    bpy_types.TOPBAR_MT_editor_menus.append.side_effect = (
        bpy_types.TOPBAR_MT_editor_menus._items.append
    )
    bpy_types.TOPBAR_MT_editor_menus.remove.side_effect = (
        bpy_types.TOPBAR_MT_editor_menus._items.remove
    )

    bpy_utils = types.SimpleNamespace(
        registered=[],
        unregistered=[],
    )

    def _register_class(cls):
        bpy_utils.registered.append(cls)

    def _unregister_class(cls):
        bpy_utils.unregistered.append(cls)

    bpy_utils.register_class = _register_class
    bpy_utils.unregister_class = _unregister_class

    bpy.types = bpy_types
    bpy.utils = bpy_utils
    return bpy


class TestAddonOperator(unittest.TestCase):
    def tearDown(self) -> None:
        addon_operator._qt_window_instance = None
        addon_operator.__dict__.pop("WM_OT_open_ams_client", None)
        addon_operator.__dict__.pop("TOPBAR_MT_ams_pipeline_menu", None)
        addon_operator.__dict__.pop("_draw_menu_in_topbar", None)

    def test_register_without_topbar_menu(self) -> None:
        fake_bpy = _make_fake_bpy()
        with patch.dict(sys.modules, {"bpy": fake_bpy}):
            addon_operator.register(add_topbar_menu=False)
            self.assertEqual(
                [cls.bl_idname for cls in fake_bpy.utils.registered],
                ["wm.open_usd_ams_client"],
            )
            self.assertEqual(fake_bpy.types.TOPBAR_MT_editor_menus._items, [])

            addon_operator.unregister()
            self.assertEqual(
                [cls.bl_idname for cls in fake_bpy.utils.unregistered],
                ["wm.open_usd_ams_client"],
            )

    def test_register_with_topbar_menu(self) -> None:
        fake_bpy = _make_fake_bpy()
        with patch.dict(sys.modules, {"bpy": fake_bpy}):
            addon_operator.register(add_topbar_menu=True)
            self.assertEqual(
                [cls.bl_idname for cls in fake_bpy.utils.registered],
                ["wm.open_usd_ams_client", "TOPBAR_MT_ams_pipeline_menu"],
            )
            self.assertEqual(len(fake_bpy.types.TOPBAR_MT_editor_menus._items), 1)

            addon_operator.unregister()
            self.assertEqual(
                [cls.bl_idname for cls in fake_bpy.utils.unregistered],
                ["TOPBAR_MT_ams_pipeline_menu", "wm.open_usd_ams_client"],
            )
            self.assertEqual(fake_bpy.types.TOPBAR_MT_editor_menus._items, [])

    def test_unregister_closes_active_window(self) -> None:
        fake_bpy = _make_fake_bpy()
        fake_window = MagicMock()
        with patch.dict(sys.modules, {"bpy": fake_bpy}):
            addon_operator.register(add_topbar_menu=False)
            addon_operator._qt_window_instance = fake_window
            addon_operator.unregister()

        fake_window.destroyed.disconnect.assert_called_once()
        fake_window.close.assert_called_once()
        self.assertIsNone(addon_operator._qt_window_instance)


class TestBlenderAddonIntegration(unittest.TestCase):
    def test_staged_pipeline_tools_registers_both_menu_options(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        fake_bpy = _make_fake_bpy()

        with tempfile.TemporaryDirectory() as tmp:
            pkg_dir = Path(tmp) / "test_pipeline_tools_pkg"
            pkg_dir.mkdir()
            shutil.copy2(repo_root / "blender_addon" / "__init__.py", pkg_dir / "__init__.py")
            shutil.copytree(
                repo_root / "usd_checker",
                pkg_dir / "usd_checker",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            shutil.copytree(
                repo_root / "ams_client",
                pkg_dir / "ams_client",
                ignore=shutil.ignore_patterns("__pycache__", "tests"),
            )

            fake_pxr = types.ModuleType("pxr")
            fake_pxr.Ar = MagicMock()
            fake_pxr.Pcp = MagicMock()
            fake_pxr.Sdf = MagicMock()
            fake_pxr.Usd = MagicMock()
            fake_pxr.UsdGeom = MagicMock()

            sys.path.insert(0, tmp)
            try:
                with patch.dict(sys.modules, {"bpy": fake_bpy, "pxr": fake_pxr}):
                    addon = importlib.import_module("test_pipeline_tools_pkg")
                    # Ensure nested relative imports inside ams_client resolve properly.
                    importlib.import_module(
                        "test_pipeline_tools_pkg.ams_client.ui.main_window"
                    )
                    addon.register()

                    registered_ids = [cls.bl_idname for cls in fake_bpy.utils.registered]
                    self.assertIn("wm.open_sanity_check", registered_ids)
                    self.assertIn("wm.open_usd_ams_client", registered_ids)
                    self.assertIn("TOPBAR_MT_pipeline_tools_menu", registered_ids)
                    self.assertNotIn("TOPBAR_MT_ams_pipeline_menu", registered_ids)
                    self.assertEqual(len(fake_bpy.types.TOPBAR_MT_editor_menus._items), 1)

                    menu = addon.TOPBAR_MT_pipeline_tools_menu()
                    menu.layout = MagicMock()
                    menu.draw(None)
                    called_ops = [
                        call.args[0] for call in menu.layout.operator.call_args_list
                    ]
                    self.assertEqual(
                        called_ops,
                        ["wm.open_sanity_check", "wm.open_usd_ams_client"],
                    )

                    addon.unregister()
                    unregistered_ids = [
                        cls.bl_idname for cls in fake_bpy.utils.unregistered
                    ]
                    self.assertIn("TOPBAR_MT_pipeline_tools_menu", unregistered_ids)
                    self.assertIn("wm.open_usd_ams_client", unregistered_ids)
                    self.assertIn("wm.open_sanity_check", unregistered_ids)
                    self.assertEqual(fake_bpy.types.TOPBAR_MT_editor_menus._items, [])
            finally:
                sys.path.remove(tmp)
                for key in list(sys.modules.keys()):
                    if key == "test_pipeline_tools_pkg" or key.startswith(
                        "test_pipeline_tools_pkg."
                    ):
                        sys.modules.pop(key, None)


if __name__ == "__main__":
    unittest.main()
