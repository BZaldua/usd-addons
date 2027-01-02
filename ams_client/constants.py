"""Shared constants aligned with the usd-ams-api specification and studio standards."""

DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1"
DEFAULT_REQUEST_TIMEOUT = 30
DEFAULT_TRANSFER_TIMEOUT = 180
DEFAULT_CACHE_DIR = ".ams-cache"
DEFAULT_AUTHOR = "artist"

ELEMENTS_PER_PAGE = 12
GRID_COLUMNS = 4

DEFAULT_DEPARTMENTS = ("model", "rig", "cfx", "lookdev", "anim")
DEPARTMENT_VARIANT_SETS = {"model": "geo", "lookdev": "shading"}
DEFAULT_VARIANT_NAME = "default"
PROXY_ENABLED = True
PROXY_DECIMATE_RATIO = 0.15
DEFAULT_ASSET_TYPES = ("char", "prop", "env", "vehicle", "fx", "set", "scene", "shot")
SCENE_ASSET_TYPES = frozenset({"set", "scene", "shot", "sequence", "environment"})
USD_EXTENSIONS = (".usd", ".usda", ".usdc")

REVIEW_STATUSES = ("In progress", "Approved", "Rejected")

STUDIO_UP_AXIS = "Y"
STUDIO_METERS_PER_UNIT = 1.0

STATUS_COLORS = {
    "approved": "#2ecc71",
    "pending": "#f1c40f",
    "in progress": "#3498db",
    "rejected": "#e74c3c",
    "dismissed": "#95a5a6",
    "cached": "#2ecc71",
    "preview_frames": "#3498db",
    "rendered": "#9b59b6",
    "unavailable": "#7f8c8d",
    "added": "#2ecc71",
    "removed": "#e74c3c",
    "type_changed": "#f39c12",
    "modified": "#3498db",
    "unchanged": "#7f8c8d",
    "resolved": "#2ecc71",
    "cycle": "#e67e22",
    "unresolved_usd_path": "#e74c3c",
    "missing_in_storage": "#c0392b",
    "non_portable_path": "#f39c12",
}

TOAST_STYLES = {
    "info": {"bg": "#1e6bb8", "text": "#ffffff"},
    "ok": {"bg": "#2e7d32", "text": "#ffffff"},
    "warn": {"bg": "#d99b00", "text": "#1b1b1b"},
    "err": {"bg": "#c62828", "text": "#ffffff"},
}
