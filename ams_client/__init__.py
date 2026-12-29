"""USD Asset Management System (AMS) PySide6 client for Blender and standalone use."""

__version__ = "1.0.0"

bl_info = {
    "name": "USD AMS Client",
    "author": "BZaldua",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "TopBar > Pipeline tools > USD AMS Client",
    "description": "Full-featured PySide6 client for the USD Asset Management API (usd-ams-api).",
    "category": "Pipeline",
}


def launch(api_base_url: str | None = None):
    """Open the USD AMS Client window standalone or inside Blender."""
    from .ui.main_window import AMSMainWindow

    window = AMSMainWindow(api_base_url=api_base_url)
    window.show()
    window.raise_()
    window.activateWindow()
    return window


def register() -> None:
    """Register the Blender add-on operator and TopBar menu entry."""
    from .blender.addon_operator import register as _register

    _register()


def unregister() -> None:
    """Unregister the Blender add-on operator and TopBar menu entry."""
    from .blender.addon_operator import unregister as _unregister

    _unregister()
