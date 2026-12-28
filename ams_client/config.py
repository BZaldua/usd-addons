"""Persistent client configuration stored as JSON in the user's config directory."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .constants import (
    DEFAULT_API_BASE_URL,
    DEFAULT_AUTHOR,
    DEFAULT_CACHE_DIR,
    DEFAULT_REQUEST_TIMEOUT,
    DEFAULT_TRANSFER_TIMEOUT,
)


def _default_config_path() -> Path:
    base = Path.home() / ".usd_ams_client"
    return base / "config.json"


@dataclass
class ClientConfig:
    """User-editable runtime preferences for the USD AMS client."""

    api_base_url: str = DEFAULT_API_BASE_URL
    author: str = DEFAULT_AUTHOR
    cache_dir: str = str(Path.home() / DEFAULT_CACHE_DIR)
    request_timeout: int = DEFAULT_REQUEST_TIMEOUT
    transfer_timeout: int = DEFAULT_TRANSFER_TIMEOUT
    auto_verify_sha256: bool = True

    def normalized_base_url(self) -> str:
        url = self.api_base_url.strip().rstrip("/")
        if not url.endswith("/api/v1"):
            if url.endswith("/api"):
                url = f"{url}/v1"
        return url

    @classmethod
    def load(cls, path: Path | None = None) -> "ClientConfig":
        config_path = path or _default_config_path()
        if not config_path.exists():
            return cls(
                author=os.environ.get("USERNAME")
                or os.environ.get("USER")
                or DEFAULT_AUTHOR
            )
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        known_fields = set(cls.__dataclass_fields__.keys())
        filtered = {k: v for k, v in raw.items() if k in known_fields}
        return cls(**filtered)

    def save(self, path: Path | None = None) -> Path:
        config_path = path or _default_config_path()
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(
            json.dumps(asdict(self), indent=2),
            encoding="utf-8",
        )
        return config_path
