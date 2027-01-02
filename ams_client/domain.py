"""Typed domain models aligned with the usd-ams-api specification."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AssetItem:
    id: int
    name: str
    asset_type: str
    media: str | None = None
    created_at: str | None = None
    latest_master_version: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AssetItem":
        return cls(
            id=int(data.get("id", 0)),
            name=str(data.get("name", "")),
            asset_type=str(data.get("asset_type") or data.get("type") or "unknown"),
            media=data.get("media"),
            created_at=data.get("created_at"),
            latest_master_version=data.get("latest_master_version"),
            raw=dict(data),
        )


@dataclass
class ReviewEntry:
    status: str
    reviewer: str | None = None
    comment: str | None = None
    created_at: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReviewEntry":
        return cls(
            status=str(data.get("status", "Pending")),
            reviewer=data.get("reviewer"),
            comment=data.get("comment"),
            created_at=data.get("created_at"),
        )


@dataclass
class DependencyEntry:
    name: str
    storage_key: str = ""
    relative_path: str = ""
    sha256: str = ""
    size_bytes: int | None = None
    dependency_type: str = "external"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DependencyEntry":
        if isinstance(data, str):
            return cls(name=data, storage_key=data, relative_path=data)
        return cls(
            name=str(
                data.get("name")
                or data.get("filename")
                or data.get("relative_path")
                or data.get("storage_key")
                or ""
            ),
            storage_key=str(data.get("storage_key", "")),
            relative_path=str(data.get("relative_path", "")),
            sha256=str(data.get("sha256") or data.get("checksum") or ""),
            size_bytes=data.get("size_bytes"),
            dependency_type=str(
                data.get("dependency_type") or data.get("type") or "external"
            ),
        )


@dataclass
class VersionItem:
    version_number: int
    variant_name: str = "default"
    storage_key: str = ""
    proxy_storage_key: str | None = None
    has_proxy: bool = False
    usd_format: str = ""
    author: str = ""
    comment: str | None = None
    sha256: str = ""
    created_at: str | None = None
    reviews: list[ReviewEntry] = field(default_factory=list)
    dependencies: list[DependencyEntry] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def latest_review(self) -> ReviewEntry:
        if not self.reviews:
            return ReviewEntry(status="Pending")
        # Support both ascending (oldest first) and descending (newest first) API responses.
        if any(r.created_at for r in self.reviews):
            return max(
                enumerate(self.reviews),
                key=lambda pair: (pair[1].created_at or "", pair[0]),
            )[1]
        return self.reviews[-1]

    @property
    def is_review_finalized(self) -> bool:
        return self.latest_review.status.strip().lower() in ("approved", "rejected")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VersionItem":
        reviews_raw = data.get("reviews")
        reviews: list[ReviewEntry] = []
        if isinstance(reviews_raw, list):
            reviews = [ReviewEntry.from_dict(r) for r in reviews_raw if isinstance(r, dict)]
        elif isinstance(data.get("review"), dict):
            reviews = [ReviewEntry.from_dict(data["review"])]

        deps_raw = data.get("dependencies") or []
        deps = [DependencyEntry.from_dict(d) for d in deps_raw]

        proxy_key = data.get("proxy_storage_key") or data.get("proxy_key")
        has_proxy = bool(data.get("has_proxy") or proxy_key)

        return cls(
            version_number=int(data.get("version_number", 0)),
            variant_name=str(data.get("variant_name") or "default"),
            storage_key=str(data.get("storage_key", "")),
            proxy_storage_key=str(proxy_key) if proxy_key else None,
            has_proxy=has_proxy,
            usd_format=str(data.get("usd_format", "")),
            author=str(data.get("author", "")),
            comment=data.get("comment"),
            sha256=str(data.get("sha256") or data.get("checksum") or ""),
            created_at=data.get("created_at"),
            reviews=reviews,
            dependencies=deps,
            raw=dict(data),
        )


@dataclass
class ManifestFile:
    role: str
    path: str
    url: str
    sha256: str = ""
    size_bytes: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], default_role: str = "file") -> "ManifestFile":
        return cls(
            role=str(data.get("role") or default_role),
            path=str(
                data.get("path")
                or data.get("relative_path")
                or data.get("storage_key")
                or data.get("name")
                or ""
            ),
            url=str(data.get("url") or data.get("presigned_url") or ""),
            sha256=str(data.get("sha256") or data.get("checksum") or ""),
            size_bytes=data.get("size_bytes"),
        )


@dataclass
class ResolveManifest:
    asset_id: int | None
    asset_name: str
    master_version: int | None
    files: list[ManifestFile] = field(default_factory=list)
    variants_manifest: dict[str, Any] = field(default_factory=dict)
    preview_url: str | None = None
    expires_in_seconds: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ResolveManifest":
        files: list[ManifestFile] = []

        master = data.get("master")
        if isinstance(master, dict):
            files.append(ManifestFile.from_dict(master, default_role="master"))

        for entry in data.get("layers") or []:
            if isinstance(entry, dict):
                files.append(ManifestFile.from_dict(entry, default_role="layer"))

        for entry in data.get("proxies") or []:
            if isinstance(entry, dict):
                files.append(ManifestFile.from_dict(entry, default_role="proxy"))

        for entry in data.get("dependencies") or []:
            if isinstance(entry, dict):
                files.append(ManifestFile.from_dict(entry, default_role="dependency"))

        if not files and isinstance(data.get("files"), list):
            for entry in data["files"]:
                if isinstance(entry, dict):
                    files.append(ManifestFile.from_dict(entry))

        preview_url = None
        preview = data.get("preview")
        if isinstance(preview, dict):
            preview_url = preview.get("url") or preview.get("presigned_url")
            if preview_url:
                files.append(ManifestFile.from_dict(preview, default_role="preview"))
        elif isinstance(preview, str):
            preview_url = preview

        variants_raw = data.get("variants_manifest")
        variants_manifest = variants_raw if isinstance(variants_raw, dict) else {}

        return cls(
            asset_id=data.get("asset_id"),
            asset_name=str(data.get("asset_name") or data.get("asset") or ""),
            master_version=data.get("master_version") or data.get("version"),
            files=files,
            variants_manifest=variants_manifest,
            preview_url=preview_url,
            expires_in_seconds=data.get("expires_in_seconds"),
            raw=dict(data),
        )


@dataclass
class BrokenPath:
    source: str
    target: str
    reason: str
    arc_type: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrokenPath":
        return cls(
            source=str(data.get("source") or data.get("layer") or ""),
            target=str(data.get("target") or data.get("path") or ""),
            reason=str(data.get("reason") or data.get("status") or "unresolved_usd_path"),
            arc_type=str(data.get("arc_type") or data.get("arc") or ""),
        )


@dataclass
class DependencyGraph:
    asset_name: str
    scope: str
    layers: list[str] = field(default_factory=list)
    assets: list[str] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    broken_paths: list[BrokenPath] = field(default_factory=list)
    has_cycles: bool = False
    variant_context: dict[str, Any] = field(default_factory=dict)
    tree: dict[str, Any] | None = None
    downstream_impact: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DependencyGraph":
        broken = [
            BrokenPath.from_dict(b)
            for b in (data.get("broken_paths") or [])
            if isinstance(b, dict)
        ]
        layers_raw = data.get("layers") or []
        layers = [
            str(item.get("path") or item.get("name") or item)
            if isinstance(item, dict)
            else str(item)
            for item in layers_raw
        ]
        assets_raw = data.get("assets") or []
        assets = [
            str(item.get("path") or item.get("name") or item)
            if isinstance(item, dict)
            else str(item)
            for item in assets_raw
        ]
        scope_parts = []
        if data.get("department_name"):
            scope_parts.append(str(data["department_name"]))
        if data.get("version_number") is not None:
            scope_parts.append(f"v{int(data['version_number']):03d}")
        elif data.get("master_version") is not None:
            scope_parts.append(f"master v{int(data['master_version']):03d}")
        scope = " ".join(scope_parts) or "Latest master"

        return cls(
            asset_name=str(data.get("asset_name") or data.get("asset") or ""),
            scope=scope,
            layers=layers,
            assets=assets,
            edges=[e for e in (data.get("edges") or []) if isinstance(e, dict)],
            broken_paths=broken,
            has_cycles=bool(data.get("has_cycles", False)),
            variant_context=(
                data.get("variant_context")
                if isinstance(data.get("variant_context"), dict)
                else {}
            ),
            tree=data.get("tree") if isinstance(data.get("tree"), dict) else None,
            downstream_impact=(
                data.get("downstream_impact")
                if isinstance(data.get("downstream_impact"), dict)
                else {}
            ),
            raw=dict(data),
        )


@dataclass
class ImpactReport:
    asset_id: int | None
    asset_name: str
    affected_masters: list[dict[str, Any]] = field(default_factory=list)
    affected_assets: list[dict[str, Any]] = field(default_factory=list)
    affected_scenes: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ImpactReport":
        def _normalize(items: Any) -> list[dict[str, Any]]:
            result: list[dict[str, Any]] = []
            for item in items or []:
                if isinstance(item, dict):
                    result.append(item)
                else:
                    result.append({"name": str(item)})
            return result

        return cls(
            asset_id=data.get("asset_id"),
            asset_name=str(data.get("asset_name") or data.get("asset") or ""),
            affected_masters=_normalize(data.get("affected_masters")),
            affected_assets=_normalize(data.get("affected_assets")),
            affected_scenes=_normalize(data.get("affected_scenes")),
            raw=dict(data),
        )


@dataclass
class DiffResult:
    asset_id: int | None
    asset_name: str
    department_name: str | None
    v1: int
    v2: int
    summary: dict[str, Any] = field(default_factory=dict)
    meshes: list[dict[str, Any]] = field(default_factory=list)
    prim_tree: dict[str, Any] = field(default_factory=dict)
    materials: dict[str, Any] = field(default_factory=dict)
    side_by_side_image: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DiffResult":
        metrics = data.get("geometry") or data.get("summary") or {}
        meshes = data.get("meshes") or metrics.get("meshes") or []
        return cls(
            asset_id=data.get("asset_id"),
            asset_name=str(data.get("asset_name") or data.get("asset") or ""),
            department_name=data.get("department_name"),
            v1=int(data.get("v1", 0)),
            v2=int(data.get("v2", 0)),
            summary=metrics if isinstance(metrics, dict) else {},
            meshes=[m for m in meshes if isinstance(m, dict)],
            prim_tree=(
                data.get("prim_tree") if isinstance(data.get("prim_tree"), dict) else {}
            ),
            materials=(
                data.get("materials") if isinstance(data.get("materials"), dict) else {}
            ),
            side_by_side_image=(
                data.get("side_by_side_image")
                if isinstance(data.get("side_by_side_image"), dict)
                else {}
            ),
            raw=dict(data),
        )
