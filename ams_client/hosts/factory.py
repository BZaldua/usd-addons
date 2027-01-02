"""Runtime DCC host detection and dependency injection factory."""

from __future__ import annotations

from .base import BaseDCCHost
from .blender import BlenderHost
from .maya import MayaHost
from .standalone import StandaloneHost


def detect_host(override: BaseDCCHost | None = None) -> BaseDCCHost:
    """Detect the active DCC host at runtime or return an injected override.

    Probing order:
    1. Explicit ``override`` (used by launchers and unit tests).
    2. Blender (``import bpy``).
    3. Autodesk Maya (``import maya.cmds``).
    4. ``StandaloneHost`` fallback.
    """
    if override is not None:
        return override

    try:
        import bpy  # type: ignore  # noqa: F401

        return BlenderHost()
    except ImportError:
        pass

    try:
        import maya.cmds  # type: ignore  # noqa: F401

        return MayaHost()
    except ImportError:
        pass

    return StandaloneHost()
