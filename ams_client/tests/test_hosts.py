"""Unit tests for the DCC host abstraction layer and decoupled UI delegation."""

from __future__ import annotations

import os
import re
import sys
import tempfile
import types
import unittest
from contextlib import nullcontext
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ams_client.hosts import (
    BaseDCCHost,
    BlenderHost,
    DCCHostError,
    MayaHost,
    StandaloneHost,
    detect_host,
)


class MockDCCHost(BaseDCCHost):
    """Test double recording import/export/attach calls without requiring any DCC."""

    def __init__(
        self,
        *,
        name: str = "MockDCC",
        can_import: bool = True,
        can_export: bool = True,
        is_dcc: bool = True,
        scene_name: str = "hero_scene",
        import_result: bool = True,
        export_result: bool = True,
    ) -> None:
        self._name = name
        self._can_import = can_import
        self._can_export = can_export
        self._is_dcc = is_dcc
        self._scene_name = scene_name
        self._import_result = import_result
        self._export_result = export_result
        self.imported: list[tuple[str, dict[str, Any] | None]] = []
        self.exported: list[tuple[str, dict[str, Any] | None]] = []
        self.attached_windows: list[Any] = []

    @property
    def host_name(self) -> str:
        return self._name

    @property
    def can_export(self) -> bool:
        return self._can_export

    @property
    def can_import(self) -> bool:
        return self._can_import

    @property
    def is_dcc(self) -> bool:
        return self._is_dcc

    def import_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        self.imported.append((filepath, options))
        return self._import_result

    def export_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        self.exported.append((filepath, options))
        return self._export_result

    def get_current_scene_name(self) -> str:
        return self._scene_name

    def parent_window(self):
        return None

    def attach_window(self, window) -> None:
        self.attached_windows.append(window)


class TestDetectHost(unittest.TestCase):
    def test_detect_standalone_without_dcc_modules(self) -> None:
        with patch.dict(sys.modules, {"bpy": None, "maya": None, "maya.cmds": None}):
            host = detect_host()
        self.assertIsInstance(host, StandaloneHost)
        self.assertEqual(host.host_name, "Standalone")
        self.assertFalse(host.can_export)
        self.assertTrue(host.can_import)

    def test_detect_blender_when_bpy_present(self) -> None:
        fake_bpy = types.ModuleType("bpy")
        with patch.dict(
            sys.modules, {"bpy": fake_bpy, "maya": None, "maya.cmds": None}
        ):
            host = detect_host()
        self.assertIsInstance(host, BlenderHost)
        self.assertEqual(host.host_name, "Blender")

    def test_detect_maya_when_only_maya_cmds_present(self) -> None:
        fake_maya = types.ModuleType("maya")
        fake_cmds = types.ModuleType("maya.cmds")
        fake_maya.cmds = fake_cmds
        with patch.dict(
            sys.modules, {"bpy": None, "maya": fake_maya, "maya.cmds": fake_cmds}
        ):
            host = detect_host()
        self.assertIsInstance(host, MayaHost)
        self.assertEqual(host.host_name, "Maya")

    def test_detect_host_override(self) -> None:
        mock_host = MockDCCHost(name="CustomDCC")
        with patch.dict(sys.modules, {"bpy": None, "maya": None, "maya.cmds": None}):
            host = detect_host(override=mock_host)
        self.assertIs(host, mock_host)


class TestStandaloneHost(unittest.TestCase):
    def test_export_returns_false(self) -> None:
        host = StandaloneHost()
        self.assertFalse(host.can_export)
        self.assertFalse(host.export_usd("/tmp/does_not_matter.usda"))
        self.assertEqual(host.get_current_scene_name(), "")
        self.assertIsNone(host.parent_window())

    def test_import_launches_usdview_when_available(self) -> None:
        host = StandaloneHost()
        with tempfile.NamedTemporaryFile(suffix=".usdz", delete=False) as tmp:
            path = Path(tmp.name)
        try:
            with patch(
                "ams_client.hosts.standalone.shutil.which",
                return_value="/usr/bin/usdview",
            ), patch("ams_client.hosts.standalone.subprocess.Popen") as popen:
                ok = host.import_usd(str(path))
            self.assertTrue(ok)
            popen.assert_called_once_with(["/usr/bin/usdview", str(path.resolve())])
        finally:
            path.unlink(missing_ok=True)

    def test_import_falls_back_to_file_explorer(self) -> None:
        host = StandaloneHost()
        with tempfile.NamedTemporaryFile(suffix=".usdz", delete=False) as tmp:
            path = Path(tmp.name)
        try:
            with patch(
                "ams_client.hosts.standalone.shutil.which", return_value=None
            ), patch("ams_client.hosts.standalone.subprocess.Popen") as popen:
                ok = host.import_usd(str(path))
            self.assertTrue(ok)
            popen.assert_called_once()
        finally:
            path.unlink(missing_ok=True)

    def test_import_missing_file_raises(self) -> None:
        host = StandaloneHost()
        with self.assertRaises(DCCHostError):
            host.import_usd("C:/nonexistent/missing_asset.usdz")


class TestBlenderHost(unittest.TestCase):
    @staticmethod
    def _make_fake_bpy(export_target: Path | None = None):
        bpy = types.ModuleType("bpy")
        fake_window = types.SimpleNamespace(workspace="ws", screen="scr")
        fake_scene = types.SimpleNamespace(name="SceneMain")

        def _usd_export(**kwargs):
            if export_target is not None:
                Path(kwargs["filepath"]).write_text("#usda 1.0\n", encoding="utf-8")
            return {"FINISHED"}

        usd_import = MagicMock(return_value={"FINISHED"})
        usd_export = MagicMock(side_effect=_usd_export)

        bpy.data = types.SimpleNamespace(
            filepath="/projects/show/hero_char.blend",
            window_managers=[],
            scenes=[fake_scene],
        )
        bpy.context = types.SimpleNamespace(
            window=fake_window,
            scene=fake_scene,
            temp_override=lambda **_kw: nullcontext(),
        )
        bpy.ops = types.SimpleNamespace(
            wm=types.SimpleNamespace(usd_import=usd_import, usd_export=usd_export)
        )
        return bpy

    def test_import_and_export_delegate_to_bpy(self) -> None:
        host = BlenderHost()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "asset.usdz"
            src.write_bytes(b"usdz")
            dest = Path(tmp) / "out.usda"
            fake_bpy = self._make_fake_bpy(export_target=dest)

            with patch.dict(sys.modules, {"bpy": fake_bpy}):
                self.assertEqual(host.get_current_scene_name(), "hero_char")
                self.assertTrue(host.import_usd(str(src)))
                self.assertTrue(
                    host.export_usd(
                        str(dest),
                        options={"selected_only": True, "export_materials": False},
                    )
                )

            fake_bpy.ops.wm.usd_import.assert_called_once_with(filepath=str(src))
            fake_bpy.ops.wm.usd_export.assert_called_once_with(
                filepath=str(dest),
                check_existing=False,
                selected_objects_only=True,
                export_materials=False,
                export_textures=False,
                relative_paths=True,
            )


class TestMayaHost(unittest.TestCase):
    @staticmethod
    def _make_fake_maya(plugin_loaded: bool = False):
        maya = types.ModuleType("maya")
        cmds = types.ModuleType("maya.cmds")
        omui = types.ModuleType("maya.OpenMayaUI")

        cmds.pluginInfo = MagicMock(return_value=plugin_loaded)
        cmds.loadPlugin = MagicMock()
        cmds.mayaUSDImport = MagicMock()

        def _maya_usd_export(**kwargs):
            Path(kwargs["file"]).write_text("#usda 1.0\n", encoding="utf-8")

        cmds.mayaUSDExport = MagicMock(side_effect=_maya_usd_export)
        cmds.createNode = MagicMock(return_value="propProxyShape")
        cmds.setAttr = MagicMock()
        cmds.file = MagicMock(return_value="/projects/show/seq010_sh020.ma")

        omui.MQtUtil = types.SimpleNamespace(mainWindow=MagicMock(return_value=9999))

        maya.cmds = cmds
        maya.OpenMayaUI = omui
        return maya, cmds, omui

    def test_import_export_and_scene_name_delegate_to_maya(self) -> None:
        host = MayaHost()
        maya, cmds, _omui = self._make_fake_maya(plugin_loaded=False)

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "prop.usdz"
            src.write_bytes(b"usdz")
            dest = Path(tmp) / "shot.usda"

            with patch.dict(
                sys.modules,
                {"maya": maya, "maya.cmds": cmds},
            ):
                self.assertEqual(host.get_current_scene_name(), "seq010_sh020")
                self.assertTrue(host.import_usd(str(src)))
                self.assertTrue(
                    host.export_usd(
                        str(dest),
                        options={"selected_only": True, "export_materials": False},
                    )
                )

        cmds.loadPlugin.assert_called_with("mayaUsdPlugin", quiet=True)
        cmds.mayaUSDImport.assert_called_once_with(file=str(src), readAnimData=True)
        cmds.mayaUSDExport.assert_called_once_with(
            file=str(dest),
            selection=True,
            shadingMode="none",
            exportUVs=True,
            defaultUSDFormat="usda",
        )

    def test_import_proxy_shape_and_parent_window(self) -> None:
        host = MayaHost()
        maya, cmds, omui = self._make_fake_maya(plugin_loaded=True)
        fake_shiboken = types.ModuleType("shiboken6")
        fake_parent = MagicMock()
        fake_shiboken.wrapInstance = MagicMock(return_value=fake_parent)

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "hero.usdz"
            src.write_bytes(b"usdz")

            with patch.dict(
                sys.modules,
                {
                    "maya": maya,
                    "maya.cmds": cmds,
                    "maya.OpenMayaUI": omui,
                    "shiboken6": fake_shiboken,
                },
            ):
                self.assertTrue(host.import_usd(str(src), options={"mode": "proxy_shape"}))
                resolved_parent = host.parent_window()

        cmds.loadPlugin.assert_not_called()
        cmds.createNode.assert_called_once_with("mayaUsdProxyShape", name="heroProxyShape")
        cmds.setAttr.assert_called_once_with(
            "propProxyShape.filePath", str(src), type="string"
        )
        self.assertIs(resolved_parent, fake_parent)


class TestUIDelegation(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls._app = QApplication.instance() or QApplication([])

    def test_overview_tab_delegates_import_to_injected_host(self) -> None:
        from ams_client.core.cache import LocalCacheManager
        from ams_client.ui.tabs.overview_tab import OverviewTab

        with tempfile.TemporaryDirectory() as tmp:
            host = MockDCCHost(name="Maya")
            tab = OverviewTab(
                api=MagicMock(),
                tasks=MagicMock(),
                cache=LocalCacheManager(tmp),
                config_provider=MagicMock(),
                host=host,
            )
            self.assertEqual(tab.btn_import_host.text(), "Import into Maya")
            self.assertTrue(tab.btn_import_host.isEnabled())

            messages: list[tuple[str, str]] = []
            tab.notify.connect(lambda msg, kind: messages.append((msg, kind)))

            fake_usdz = Path(tmp) / "hero.usdz"
            fake_usdz.write_bytes(b"usdz")
            tab._on_usdz_ready(fake_usdz, import_to_host=True)

            self.assertEqual(host.imported, [(str(fake_usdz), None)])
            self.assertEqual(messages[-1][1], "ok")
            tab.close()

    def test_publish_tab_disables_export_when_host_cannot_export(self) -> None:
        from ams_client.ui.tabs.publish_tab import PublishTab

        host = MockDCCHost(name="Standalone", can_export=False, is_dcc=False)
        tab = PublishTab(
            api=MagicMock(),
            tasks=MagicMock(),
            config_provider=MagicMock(),
            host=host,
        )
        self.assertFalse(tab.btn_host_export.isEnabled())
        tab.close()

    def test_publish_tab_delegates_export_to_injected_host(self) -> None:
        from ams_client.ui.tabs.publish_tab import PublishTab

        host = MockDCCHost(name="Blender", can_export=True, scene_name="shot_010")
        tab = PublishTab(
            api=MagicMock(),
            tasks=MagicMock(),
            config_provider=MagicMock(),
            host=host,
        )
        self.assertTrue(tab.btn_host_export.isEnabled())
        self.assertEqual(tab.btn_host_export.text(), "Export from Active Scene")

        tab.chk_selected.setChecked(True)
        tab._export_from_host()

        self.assertEqual(len(host.exported), 1)
        dest_path, opts = host.exported[0]
        self.assertTrue(dest_path.endswith("shot_010.usda"))
        self.assertTrue(opts["selected_only"])
        self.assertEqual(tab.txt_usd.text(), dest_path)
        tab.close()

    def test_main_window_injects_host_and_attaches_on_show(self) -> None:
        from ams_client.ui.main_window import AMSMainWindow

        host = MockDCCHost(name="Maya", is_dcc=True)
        with patch.object(AMSMainWindow, "refresh_catalog"):
            window = AMSMainWindow(host=host)
            self.assertIn("Maya", window.lbl_env.text())
            self.assertIs(window.overview_tab._host, host)
            self.assertIs(window.publish_tab._host, host)
            window.show()
            self._app.processEvents()
            self.assertEqual(host.attached_windows, [window])
            window.close()


class TestNoLeakedDCCImports(unittest.TestCase):
    def test_no_bpy_or_maya_imports_outside_hosts_and_launchers(self) -> None:
        ams_root = Path(__file__).resolve().parents[1]
        self.assertFalse(
            (ams_root / "blender").exists(),
            "Legacy ams_client/blender directory should live inside blender_addon/.",
        )
        allowed = {
            (ams_root / "hosts" / "blender.py").resolve(),
            (ams_root / "hosts" / "maya.py").resolve(),
            (ams_root / "hosts" / "factory.py").resolve(),
            (ams_root / "launch_maya.py").resolve(),
        }
        pattern = re.compile(r"^\s*(?:import|from)\s+(?:bpy|maya|unreal)\b", re.MULTILINE)
        violations: list[str] = []

        for py_file in ams_root.rglob("*.py"):
            resolved = py_file.resolve()
            if "tests" in py_file.parts or resolved in allowed:
                continue
            source = py_file.read_text(encoding="utf-8")
            if pattern.search(source):
                violations.append(str(py_file.relative_to(ams_root)))

        self.assertEqual(violations, [], f"Unexpected DCC imports found: {violations}")


if __name__ == "__main__":
    unittest.main()
