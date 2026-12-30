"""Unit tests for AMSApiClient (all 15 endpoints), cache integrity, and UI construction."""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from ams_client.config import ClientConfig
from ams_client.core.api_client import AMSApiClient
from ams_client.core.cache import LocalCacheManager, compute_sha256
from ams_client.domain import AssetItem, DependencyGraph, DiffResult, ImpactReport, VersionItem
from ams_client.exceptions import (
    AMSConflictError,
    AMSIntegrityError,
    AMSNotFoundError,
    AMSValidationError,
)
from ams_client.ui.components.loader import LoadingOverlay


def _mock_response(
    status_code: int = 200,
    json_data=None,
    content: bytes = b"",
    headers: dict | None = None,
):
    resp = MagicMock()
    resp.status_code = status_code
    resp.reason = "OK" if status_code < 400 else "Error"
    resp.headers = headers or {}
    resp.content = content if content else (b"{}" if json_data is not None else b"")
    resp.text = resp.content.decode("utf-8", errors="ignore")
    if json_data is None:
        resp.json.side_effect = ValueError("No JSON")
    else:
        resp.json.return_value = json_data
    resp.iter_content.return_value = [content] if content else []
    return resp


class TestAMSApiClient(unittest.TestCase):
    def setUp(self) -> None:
        self.client = AMSApiClient("http://localhost:8000/api/v1")
        self.client._session = MagicMock()

    def test_list_assets_and_types(self) -> None:
        self.client._session.request.return_value = _mock_response(
            json_data={"assets": [{"id": 1, "name": "Robot", "asset_type": "Char"}]}
        )
        assets = self.client.list_assets()
        self.assertEqual(len(assets), 1)
        self.assertEqual(assets[0].name, "Robot")

        self.client._session.request.return_value = _mock_response(
            json_data={"types": ["Char", "Prop"]}
        )
        self.assertEqual(self.client.list_asset_types(), ["Char", "Prop"])

    def test_create_asset_conflict_409(self) -> None:
        self.client._session.request.return_value = _mock_response(
            status_code=409,
            json_data={"detail": "Asset type conflict"},
        )
        with self.assertRaises(AMSConflictError):
            self.client.create_asset("Robot", "Prop")

    def test_create_asset_success(self) -> None:
        self.client._session.request.return_value = _mock_response(
            status_code=201,
            json_data={"id": 42, "name": "Crate", "asset_type": "Prop"},
        )
        created = self.client.create_asset("Crate", "Prop")
        self.assertEqual(created.id, 42)
        self.assertEqual(created.asset_type, "Prop")

    def test_departments_and_versions(self) -> None:
        self.client._session.request.return_value = _mock_response(
            json_data={"departments": ["model", "rig"]}
        )
        self.assertEqual(self.client.list_departments(1), ["model", "rig"])

        self.client._session.request.return_value = _mock_response(
            json_data={
                "versions": [
                    {
                        "version_number": 2,
                        "usd_format": "usda",
                        "author": "alice",
                        "reviews": [{"status": "Approved", "reviewer": "bob"}],
                        "dependencies": [{"name": "albedo.png"}],
                    }
                ]
            }
        )
        versions = self.client.list_versions(1, "model", variant_name="damaged")
        self.assertEqual(versions[0].version_number, 2)
        self.assertEqual(versions[0].latest_review.status, "Approved")
        self.assertEqual(len(versions[0].dependencies), 1)
        self.assertEqual(
            self.client._session.request.call_args.kwargs["params"],
            {"variant_name": "damaged"},
        )

    def test_publish_and_attach_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            usd = Path(tmp) / "model.usda"
            usd.write_text("#usda 1.0\n", encoding="utf-8")
            tex = Path(tmp) / "albedo.png"
            tex.write_bytes(b"PNGDATA")

            self.client._session.request.return_value = _mock_response(
                status_code=201,
                json_data={"version_number": 1},
            )
            res = self.client.publish_version(
                1,
                "model",
                usd,
                author="alice",
                comment="init",
                variant_name="damaged",
                generate_proxy=True,
                dependency_paths=[tex],
                dependency_relative_paths=["textures/albedo.png"],
            )
            self.assertEqual(res["version_number"], 1)
            call_kwargs = self.client._session.request.call_args.kwargs
            self.assertEqual(call_kwargs["data"]["dependency_paths"], ["textures/albedo.png"])
            self.assertEqual(call_kwargs["data"]["variant_name"], "damaged")
            self.assertEqual(call_kwargs["data"]["generate_proxy"], "true")
            self.assertEqual(call_kwargs["files"][1][0], "dependencies")

            self.client._session.request.return_value = _mock_response(
                status_code=201,
                json_data={"name": "albedo.png"},
            )
            dep_res = self.client.attach_dependency(
                1,
                "model",
                1,
                tex,
                variant_name="damaged",
                relative_path="./textures/albedo.png",
            )
            self.assertEqual(dep_res["name"], "albedo.png")
            self.assertEqual(
                self.client._session.request.call_args.kwargs["data"]["variant_name"],
                "damaged",
            )

    def test_publish_validation_error_422(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            usd = Path(tmp) / "bad.usda"
            usd.write_text("bad", encoding="utf-8")
            self.client._session.request.return_value = _mock_response(
                status_code=422,
                json_data={"detail": [{"loc": ["file"], "msg": "Missing defaultPrim"}]},
            )
            with self.assertRaises(AMSValidationError) as ctx:
                self.client.publish_version(1, "model", usd, author="alice")
            self.assertIn("Missing defaultPrim", str(ctx.exception))

    def test_submit_review(self) -> None:
        self.client._session.request.return_value = _mock_response(
            json_data={"status": "Approved"}
        )
        res = self.client.submit_review(
            1,
            "model",
            2,
            status="Approved",
            reviewer="lead",
            comment="LGTM",
            variant_name="damaged",
        )
        self.assertEqual(res["status"], "Approved")
        call_kwargs = self.client._session.request.call_args.kwargs
        self.assertEqual(call_kwargs["params"], {"variant_name": "damaged"})
        self.assertEqual(
            call_kwargs["data"],
            {"reviewer": "lead", "review_status": "Approved", "comment": "LGTM"},
        )
        self.assertIsNone(call_kwargs["json"])

    def test_resolve_manifest_and_usdz_and_preview(self) -> None:
        self.client._session.request.return_value = _mock_response(
            json_data={
                "asset_id": 1,
                "asset_name": "Robot",
                "master_version": 3,
                "master": {"path": "robot_master.usda", "url": "http://x/m", "sha256": "abc"},
                "layers": [],
                "proxies": [{"path": "model_proxy.usdc", "url": "http://x/p", "sha256": "def"}],
                "dependencies": [],
                "variants_manifest": {
                    "geo": {"default": {"version_number": 1}, "damaged": {"version_number": 2}},
                    "extentsHint": [[-1, 0, -1], [1, 2, 1]],
                },
            }
        )
        manifest = self.client.get_resolve_manifest(1)
        self.assertEqual(manifest.master_version, 3)
        self.assertEqual(len(manifest.files), 2)
        self.assertEqual(manifest.files[1].role, "proxy")
        self.assertIn("geo", manifest.variants_manifest)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "robot.usdz"
            self.client._session.get.return_value = _mock_response(
                content=b"PK\x03\x04MOCKUSDZ",
                headers={"Content-Length": "12"},
            )
            saved = self.client.download_resolved_usdz(1, out)
            self.assertEqual(saved.read_bytes(), b"PK\x03\x04MOCKUSDZ")

        self.client._session.get.return_value = _mock_response(content=b"GIF89a")
        self.assertEqual(self.client.download_preview_gif(1), b"GIF89a")

    def test_dependency_graph_and_impact(self) -> None:
        self.client._session.request.return_value = _mock_response(
            json_data={
                "asset_name": "Robot",
                "has_cycles": True,
                "layers": ["a.usda"],
                "assets": ["t.png"],
                "edges": [{"source": "a.usda", "target": "t.png", "status": "resolved"}],
                "broken_paths": [
                    {
                        "source": "a.usda",
                        "target": "m.png",
                        "reason": "missing_in_storage",
                    }
                ],
                "variant_context": {"geo": "damaged", "shading": "night"},
                "tree": {"path": "a.usda", "children": []},
            }
        )
        graph = self.client.get_dependency_graph(
            1, department_name="model", version_number=2, include_tree=True
        )
        self.assertIsInstance(graph, DependencyGraph)
        self.assertTrue(graph.has_cycles)
        self.assertEqual(graph.variant_context["geo"], "damaged")
        self.assertEqual(graph.broken_paths[0].reason, "missing_in_storage")

        self.client._session.request.return_value = _mock_response(
            json_data={
                "asset_id": 1,
                "asset_name": "Robot",
                "affected_masters": [{"name": "m1", "version_number": 1}],
                "affected_assets": [{"name": "EnvA", "asset_type": "Env"}],
                "affected_scenes": [{"name": "SH010", "asset_type": "shot"}],
            }
        )
        impact = self.client.get_impact(1)
        self.assertIsInstance(impact, ImpactReport)
        self.assertEqual(len(impact.affected_scenes), 1)

    def test_diff_and_diff_image(self) -> None:
        self.client._session.request.return_value = _mock_response(
            json_data={
                "asset_id": 1,
                "asset_name": "Robot",
                "v1": 1,
                "v2": 2,
                "geometry": {"vertex_delta": 12, "polygon_delta": 6},
                "meshes": [],
                "prim_tree": {"added": ["/A"], "removed": [], "type_changed": []},
                "materials": {"added": [], "removed": [], "binding_changes": []},
                "side_by_side_image": {"available": True, "source": "cached"},
            }
        )
        diff = self.client.get_diff(
            1,
            1,
            2,
            department_name="model",
            variants="geo:damaged,shading:night",
            include_image=True,
        )
        self.assertIsInstance(diff, DiffResult)
        self.assertEqual(diff.summary["vertex_delta"], 12)
        self.assertEqual(
            self.client._session.request.call_args.kwargs["params"]["variants"],
            "geo:damaged,shading:night",
        )

        self.client._session.get.return_value = _mock_response(status_code=404)
        with self.assertRaises(AMSNotFoundError):
            self.client.download_diff_image(1, 1, 2, variants="geo:damaged")
        self.assertEqual(
            self.client._session.get.call_args.kwargs["params"]["variants"],
            "geo:damaged",
        )


class TestCacheAndConfig(unittest.TestCase):
    def test_sha256_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.bin"
            payload = b"openusd-ams-test"
            path.write_bytes(payload)
            expected = hashlib.sha256(payload).hexdigest()
            self.assertEqual(compute_sha256(path), expected)
            self.assertTrue(LocalCacheManager.verify_sha256(path, expected))
            with self.assertRaises(AMSIntegrityError):
                LocalCacheManager.verify_sha256(path, "0" * 64)

    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = ClientConfig(api_base_url="http://127.0.0.1:9000/api", author="benat")
            cfg.save(cfg_path)
            loaded = ClientConfig.load(cfg_path)
            self.assertEqual(loaded.normalized_base_url(), "http://127.0.0.1:9000/api/v1")
            self.assertEqual(loaded.author, "benat")

    def test_asset_item_alias(self) -> None:
        item = AssetItem.from_dict({"id": 7, "name": "Ship", "type": "Vehicle"})
        self.assertEqual(item.asset_type, "Vehicle")

    def test_latest_review_and_finalized_order_independent(self) -> None:
        # Ascending (backend order: Pending first, Approved second)
        v_asc = VersionItem.from_dict(
            {
                "version_number": 1,
                "reviews": [
                    {"status": "Pending", "created_at": "2026-12-28T16:39:26Z"},
                    {"status": "Approved", "created_at": "2026-12-28T16:43:00Z"},
                ],
            }
        )
        self.assertEqual(v_asc.latest_review.status, "Approved")
        self.assertTrue(v_asc.is_review_finalized)

        # Descending (newest first)
        v_desc = VersionItem.from_dict(
            {
                "version_number": 2,
                "reviews": [
                    {"status": "Rejected", "created_at": "2026-12-28T16:50:00Z"},
                    {"status": "Pending", "created_at": "2026-12-28T16:39:00Z"},
                ],
            }
        )
        self.assertEqual(v_desc.latest_review.status, "Rejected")
        self.assertTrue(v_desc.is_review_finalized)

        # In progress is NOT finalized
        v_open = VersionItem.from_dict(
            {
                "version_number": 3,
                "reviews": [
                    {"status": "Pending", "created_at": "2026-12-28T16:00:00Z"},
                    {"status": "In progress", "created_at": "2026-12-28T16:10:00Z"},
                ],
            }
        )
        self.assertEqual(v_open.latest_review.status, "In progress")
        self.assertFalse(v_open.is_review_finalized)


class TestLoaderOverlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_ref_counted_loader_visibility(self) -> None:
        from PySide6.QtWidgets import QWidget

        host = QWidget()
        host.resize(400, 300)
        overlay = LoadingOverlay(host)
        self.assertTrue(overlay.isHidden())
        overlay.show_loading("Req 1")
        overlay.show_loading("Req 2")
        self.assertFalse(overlay.isHidden())
        overlay.hide_loading()
        self.assertFalse(overlay.isHidden())
        overlay.hide_loading()
        self.assertTrue(overlay.isHidden())


if __name__ == "__main__":
    unittest.main()
