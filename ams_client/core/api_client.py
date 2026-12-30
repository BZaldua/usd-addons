"""Pure-Python REST client implementing every endpoint in ams-api-spec.md."""

from __future__ import annotations

import mimetypes
from contextlib import ExitStack
from pathlib import Path
from typing import Any, Callable

import requests

from ..constants import DEFAULT_REQUEST_TIMEOUT, DEFAULT_TRANSFER_TIMEOUT
from ..domain import (
    AssetItem,
    DependencyGraph,
    DiffResult,
    ImpactReport,
    ResolveManifest,
    VersionItem,
)
from ..exceptions import (
    AMSApiError,
    AMSConflictError,
    AMSNetworkError,
    AMSNotFoundError,
    AMSValidationError,
)
from .cache import LocalCacheManager

ProgressCallback = Callable[[int, int], None]


class AMSApiClient:
    """Thread-safe HTTP client for the USD Asset Management API (/api/v1)."""

    def __init__(
        self,
        base_url: str,
        timeout: int = DEFAULT_REQUEST_TIMEOUT,
        transfer_timeout: int = DEFAULT_TRANSFER_TIMEOUT,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.timeout = timeout
        self.transfer_timeout = transfer_timeout
        self._session = requests.Session()
        self._session.headers.update({"Accept": "application/json"})

    def set_base_url(self, base_url: str) -> None:
        self.base_url = base_url.strip().rstrip("/")

    def close(self) -> None:
        self._session.close()

    # ------------------------------------------------------------------
    # Internal HTTP helpers
    # ------------------------------------------------------------------

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    @staticmethod
    def _extract_error_message(response: requests.Response) -> tuple[str, Any]:
        payload: Any = None
        try:
            payload = response.json()
        except ValueError:
            text = (response.text or "").strip()
            return (text or f"HTTP {response.status_code} {response.reason}"), None

        if isinstance(payload, dict):
            detail = payload.get("detail") or payload.get("message") or payload.get("error")
            if isinstance(detail, list):
                parts = []
                for item in detail:
                    if isinstance(item, dict):
                        loc = ".".join(str(x) for x in item.get("loc", []))
                        msg = item.get("msg") or str(item)
                        parts.append(f"{loc}: {msg}" if loc else msg)
                    else:
                        parts.append(str(item))
                return "; ".join(parts), payload
            if detail:
                return str(detail), payload
        return f"HTTP {response.status_code} {response.reason}", payload

    def _raise_for_status(self, response: requests.Response) -> None:
        if 200 <= response.status_code < 300:
            return
        message, payload = self._extract_error_message(response)
        code = response.status_code
        if code == 409:
            raise AMSConflictError(message, status_code=code, payload=payload)
        if code == 404:
            raise AMSNotFoundError(message, status_code=code, payload=payload)
        if code in (400, 422):
            raise AMSValidationError(message, status_code=code, payload=payload)
        raise AMSApiError(message, status_code=code, payload=payload)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: Any = None,
        timeout: int | None = None,
    ) -> Any:
        url = self._url(path)
        try:
            response = self._session.request(
                method=method,
                url=url,
                params=params,
                json=json_body,
                data=data,
                files=files,
                timeout=timeout or self.timeout,
            )
        except requests.exceptions.RequestException as exc:
            raise AMSNetworkError(f"Cannot reach AMS API at {url}: {exc}") from exc

        self._raise_for_status(response)
        if not response.content:
            return {}
        try:
            return response.json()
        except ValueError as exc:
            raise AMSApiError(
                f"Invalid JSON received from {url}",
                status_code=response.status_code,
            ) from exc

    def _download_bytes(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        accept: str = "*/*",
        progress_cb: ProgressCallback | None = None,
    ) -> bytes:
        url = self._url(path)
        try:
            response = self._session.get(
                url,
                params=params,
                headers={"Accept": accept},
                stream=True,
                timeout=self.transfer_timeout,
            )
        except requests.exceptions.RequestException as exc:
            raise AMSNetworkError(f"Download failed for {url}: {exc}") from exc

        self._raise_for_status(response)
        total = int(response.headers.get("Content-Length") or 0)
        received = 0
        chunks: list[bytes] = []
        for chunk in response.iter_content(chunk_size=65536):
            if not chunk:
                continue
            chunks.append(chunk)
            received += len(chunk)
            if progress_cb:
                progress_cb(received, total)
        return b"".join(chunks)

    # ------------------------------------------------------------------
    # Assets (3 endpoints)
    # ------------------------------------------------------------------

    def list_assets(self) -> list[AssetItem]:
        """GET /api/v1/assets"""
        payload = self._request_json("GET", "/assets")
        raw_list = payload.get("assets", []) if isinstance(payload, dict) else payload
        if not isinstance(raw_list, list):
            return []
        return [AssetItem.from_dict(item) for item in raw_list if isinstance(item, dict)]

    def create_asset(self, name: str, asset_type: str) -> AssetItem:
        """POST /api/v1/assets (raises AMSConflictError on HTTP 409)."""
        payload = self._request_json(
            "POST",
            "/assets",
            json_body={"name": name.strip(), "asset_type": asset_type.strip()},
        )
        if isinstance(payload, dict) and "asset" in payload and isinstance(payload["asset"], dict):
            return AssetItem.from_dict(payload["asset"])
        return AssetItem.from_dict(payload if isinstance(payload, dict) else {"name": name, "asset_type": asset_type})

    def list_asset_types(self) -> list[str]:
        """GET /api/v1/assets/types"""
        payload = self._request_json("GET", "/assets/types")
        if isinstance(payload, dict):
            raw = payload.get("types") or payload.get("asset_types") or []
        else:
            raw = payload
        if not isinstance(raw, list):
            return []
        return [str(item) for item in raw]

    # ------------------------------------------------------------------
    # Departments & Versions (2 endpoints)
    # ------------------------------------------------------------------

    def list_departments(self, asset_id: int) -> list[str]:
        """GET /api/v1/assets/{asset_id}/departments"""
        payload = self._request_json("GET", f"/assets/{asset_id}/departments")
        raw = payload.get("departments", []) if isinstance(payload, dict) else payload
        if not isinstance(raw, list):
            return []
        result: list[str] = []
        for item in raw:
            if isinstance(item, dict):
                result.append(str(item.get("name") or item.get("department_name") or ""))
            else:
                result.append(str(item))
        return [d for d in result if d]

    def list_versions(
        self,
        asset_id: int,
        department_name: str,
        *,
        variant_name: str | None = None,
    ) -> list[VersionItem]:
        """GET /api/v1/assets/{asset_id}/departments/{department_name}/versions"""
        params: dict[str, Any] | None = None
        if variant_name and variant_name.strip():
            params = {"variant_name": variant_name.strip()}
        payload = self._request_json(
            "GET",
            f"/assets/{asset_id}/departments/{department_name}/versions",
            params=params,
        )
        raw = payload.get("versions", []) if isinstance(payload, dict) else payload
        if not isinstance(raw, list):
            return []
        return [VersionItem.from_dict(item) for item in raw if isinstance(item, dict)]

    # ------------------------------------------------------------------
    # Publish, Dependencies & Dailies Review (3 endpoints)
    # ------------------------------------------------------------------

    def publish_version(
        self,
        asset_id: int,
        department_name: str,
        usd_file_path: str | Path,
        *,
        author: str,
        comment: str | None = None,
        variant_name: str = "default",
        generate_proxy: bool = True,
        dependency_paths: list[str | Path] | None = None,
        dependency_relative_paths: list[str] | None = None,
    ) -> dict[str, Any]:
        """POST /api/v1/assets/{asset_id}/departments/{department_name}/publish"""
        usd_path = Path(usd_file_path)
        if not usd_path.is_file():
            raise AMSValidationError(f"USD file does not exist: {usd_path}")

        form_data: dict[str, Any] = {
            "author": author.strip(),
            "variant_name": (variant_name or "default").strip() or "default",
            "generate_proxy": str(bool(generate_proxy)).lower(),
        }
        if comment and comment.strip():
            form_data["comment"] = comment.strip()

        deps = list(dependency_paths or [])
        if dependency_relative_paths is not None and len(dependency_relative_paths) != len(deps):
            raise AMSValidationError(
                "dependency_relative_paths must have the same length as dependency_paths."
            )

        rel_paths: list[str] = []
        with ExitStack() as stack:
            usd_handle = stack.enter_context(usd_path.open("rb"))
            mime = mimetypes.guess_type(usd_path.name)[0] or "application/octet-stream"
            files: list[tuple[str, tuple[str, Any, str]]] = [
                ("file", (usd_path.name, usd_handle, mime))
            ]
            for idx, dep in enumerate(deps):
                dep_path = Path(dep)
                if not dep_path.is_file():
                    raise AMSValidationError(f"Dependency file does not exist: {dep_path}")
                dep_handle = stack.enter_context(dep_path.open("rb"))
                dep_mime = mimetypes.guess_type(dep_path.name)[0] or "application/octet-stream"
                files.append(("dependencies", (dep_path.name, dep_handle, dep_mime)))

                if dependency_relative_paths is not None:
                    rel = dependency_relative_paths[idx].strip().replace("\\", "/")
                    while rel.startswith("./"):
                        rel = rel[2:]
                else:
                    try:
                        rel = dep_path.resolve().relative_to(usd_path.resolve().parent).as_posix()
                    except ValueError:
                        rel = dep_path.name
                rel_paths.append(rel or dep_path.name)

            if rel_paths:
                form_data["dependency_paths"] = rel_paths

            return self._request_json(
                "POST",
                f"/assets/{asset_id}/departments/{department_name}/publish",
                data=form_data,
                files=files,
                timeout=self.transfer_timeout,
            )

    def attach_dependency(
        self,
        asset_id: int,
        department_name: str,
        version_number: int,
        file_path: str | Path,
        *,
        variant_name: str = "default",
        relative_path: str | None = None,
    ) -> dict[str, Any]:
        """POST /api/v1/assets/{asset_id}/departments/{department_name}/versions/{version_number}/dependencies"""
        dep_path = Path(file_path)
        if not dep_path.is_file():
            raise AMSValidationError(f"Dependency file does not exist: {dep_path}")

        form_data: dict[str, Any] = {
            "variant_name": (variant_name or "default").strip() or "default",
        }
        if relative_path and relative_path.strip():
            form_data["relative_path"] = relative_path.strip()

        mime = mimetypes.guess_type(dep_path.name)[0] or "application/octet-stream"
        with dep_path.open("rb") as handle:
            files = {"file": (dep_path.name, handle, mime)}
            return self._request_json(
                "POST",
                (
                    f"/assets/{asset_id}/departments/{department_name}"
                    f"/versions/{version_number}/dependencies"
                ),
                data=form_data or None,
                files=files,
                timeout=self.transfer_timeout,
            )

    def submit_review(
        self,
        asset_id: int,
        department_name: str,
        version_number: int,
        *,
        status: str,
        reviewer: str,
        comment: str | None = None,
        variant_name: str = "default",
    ) -> dict[str, Any]:
        """PUT /api/v1/assets/{asset_id}/departments/{department_name}/versions/{version_number}/review"""
        form_data: dict[str, Any] = {
            "reviewer": reviewer.strip(),
            "review_status": status,
        }
        if comment and comment.strip():
            form_data["comment"] = comment.strip()
        params = {"variant_name": (variant_name or "default").strip() or "default"}
        return self._request_json(
            "PUT",
            (
                f"/assets/{asset_id}/departments/{department_name}"
                f"/versions/{version_number}/review"
            ),
            params=params,
            data=form_data,
        )

    # ------------------------------------------------------------------
    # Resolve & Preview (3 endpoints)
    # ------------------------------------------------------------------

    def download_resolved_usdz(
        self,
        asset_id: int,
        destination: Path,
        *,
        progress_cb: ProgressCallback | None = None,
    ) -> Path:
        """GET /api/v1/assets/{asset_id}/resolve"""
        content = self._download_bytes(
            f"/assets/{asset_id}/resolve",
            accept="model/vnd.usdz+zip, application/octet-stream",
            progress_cb=progress_cb,
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        return destination

    def get_resolve_manifest(self, asset_id: int) -> ResolveManifest:
        """GET /api/v1/assets/{asset_id}/resolve/manifest"""
        payload = self._request_json("GET", f"/assets/{asset_id}/resolve/manifest")
        return ResolveManifest.from_dict(payload if isinstance(payload, dict) else {})

    def download_preview_gif(
        self,
        asset_id: int,
        *,
        progress_cb: ProgressCallback | None = None,
    ) -> bytes:
        """GET /api/v1/assets/{asset_id}/preview"""
        return self._download_bytes(
            f"/assets/{asset_id}/preview",
            accept="image/gif, application/octet-stream",
            progress_cb=progress_cb,
        )

    def download_url_to_file(
        self,
        url: str,
        destination: Path,
        *,
        expected_sha256: str = "",
        verify_sha256: bool = True,
        progress_cb: ProgressCallback | None = None,
    ) -> Path:
        """Download a pre-signed manifest URL directly and optionally check SHA-256."""
        try:
            response = self._session.get(url, stream=True, timeout=self.transfer_timeout)
        except requests.exceptions.RequestException as exc:
            raise AMSNetworkError(f"Failed to download manifest file: {exc}") from exc
        self._raise_for_status(response)

        destination.parent.mkdir(parents=True, exist_ok=True)
        total = int(response.headers.get("Content-Length") or 0)
        received = 0
        with destination.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                handle.write(chunk)
                received += len(chunk)
                if progress_cb:
                    progress_cb(received, total)

        if verify_sha256 and expected_sha256:
            LocalCacheManager.verify_sha256(destination, expected_sha256)
        return destination

    # ------------------------------------------------------------------
    # Dependency Graph & Impact Analysis (2 endpoints)
    # ------------------------------------------------------------------

    def get_dependency_graph(
        self,
        asset_id: int,
        *,
        department_name: str | None = None,
        version_number: int | None = None,
        include_tree: bool = True,
    ) -> DependencyGraph:
        """GET /api/v1/assets/{asset_id}/dependencies/graph"""
        params: dict[str, Any] = {"include_tree": str(include_tree).lower()}
        if department_name and version_number is not None:
            params["department_name"] = department_name
            params["version_number"] = int(version_number)
        payload = self._request_json(
            "GET",
            f"/assets/{asset_id}/dependencies/graph",
            params=params,
        )
        return DependencyGraph.from_dict(payload if isinstance(payload, dict) else {})

    def get_impact(self, asset_id: int) -> ImpactReport:
        """GET /api/v1/assets/{asset_id}/impact"""
        payload = self._request_json("GET", f"/assets/{asset_id}/impact")
        return ImpactReport.from_dict(payload if isinstance(payload, dict) else {})

    # ------------------------------------------------------------------
    # Version Diff & Side-by-Side Comparison (2 endpoints)
    # ------------------------------------------------------------------

    def get_diff(
        self,
        asset_id: int,
        v1: int,
        v2: int,
        *,
        department_name: str | None = None,
        variants: str | None = None,
        include_tree: bool = True,
        include_image: bool = True,
    ) -> DiffResult:
        """GET /api/v1/assets/{asset_id}/diff"""
        params: dict[str, Any] = {
            "v1": int(v1),
            "v2": int(v2),
            "include_tree": str(include_tree).lower(),
            "include_image": str(include_image).lower(),
        }
        if department_name:
            params["department_name"] = department_name
        if variants and variants.strip():
            params["variants"] = variants.strip()
        payload = self._request_json(
            "GET",
            f"/assets/{asset_id}/diff",
            params=params,
        )
        return DiffResult.from_dict(payload if isinstance(payload, dict) else {})

    def download_diff_image(
        self,
        asset_id: int,
        v1: int,
        v2: int,
        *,
        department_name: str | None = None,
        variants: str | None = None,
        progress_cb: ProgressCallback | None = None,
    ) -> bytes:
        """GET /api/v1/assets/{asset_id}/diff/image"""
        params: dict[str, Any] = {"v1": int(v1), "v2": int(v2)}
        if department_name:
            params["department_name"] = department_name
        if variants and variants.strip():
            params["variants"] = variants.strip()
        return self._download_bytes(
            f"/assets/{asset_id}/diff/image",
            params=params,
            accept="image/png, application/octet-stream",
            progress_cb=progress_cb,
        )
