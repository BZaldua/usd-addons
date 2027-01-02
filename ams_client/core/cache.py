"""Local disk cache with SHA-256 integrity verification."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ..exceptions import AMSIntegrityError


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute the lowercase hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


class LocalCacheManager:
    """Manages deterministic local cache paths for resolved USDZ, previews, and diffs."""

    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir).expanduser()

    def ensure_dir(self, *parts: str) -> Path:
        target = self.root_dir.joinpath(*parts)
        target.mkdir(parents=True, exist_ok=True)
        return target

    def usdz_path(self, asset_id: int, asset_name: str) -> Path:
        safe_name = self._sanitize(asset_name)
        return self.ensure_dir("usdz", f"{asset_id}_{safe_name}") / f"{safe_name}_master.usdz"

    def preview_path(self, asset_id: int, asset_name: str) -> Path:
        safe_name = self._sanitize(asset_name)
        return self.ensure_dir("previews") / f"{asset_id}_{safe_name}_preview.gif"

    def diff_image_path(
        self,
        asset_id: int,
        v1: int,
        v2: int,
        department_name: str | None = None,
        variants: str | None = None,
    ) -> Path:
        scope = self._sanitize(department_name) if department_name else "master"
        var_suffix = f"_{self._sanitize(variants)}" if variants and variants.strip() else ""
        return (
            self.ensure_dir("diffs")
            / f"asset_{asset_id}_{scope}{var_suffix}_v{v1:03d}_vs_v{v2:03d}.png"
        )

    def write_bytes(self, destination: Path, content: bytes) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        return destination

    @staticmethod
    def verify_sha256(file_path: Path, expected_sha256: str) -> bool:
        """Raise AMSIntegrityError if expected digest is provided and mismatches."""
        if not expected_sha256:
            return True
        actual = compute_sha256(file_path)
        if actual.lower() != expected_sha256.strip().lower():
            raise AMSIntegrityError(
                f"SHA-256 mismatch for '{file_path.name}': "
                f"expected {expected_sha256[:12]}..., got {actual[:12]}..."
            )
        return True

    @staticmethod
    def _sanitize(name: str) -> str:
        cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in name)
        return cleaned.strip("_") or "asset"
