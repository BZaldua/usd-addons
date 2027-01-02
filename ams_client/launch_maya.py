"""Launch script for opening ``ams_client`` inside Autodesk Maya (2025+ / PySide6).

Run from Maya's Script Editor (Python tab) or a Shelf button:

    import sys
    sys.path.insert(0, r"C:/path/to/usd-addons")
    from ams_client.launch_maya import launch_in_maya
    launch_in_maya()

Requirements inside Maya's Python interpreter (mayapy):
    - PySide6 (bundled in Maya 2025+)
    - requests
    - mayaUsdPlugin (bundled with Maya USD extension)
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Keep a module-level reference so the window is not garbage-collected.
_qt_window = None


def _clear_window_ref(*_args) -> None:
    global _qt_window
    _qt_window = None


def launch_in_maya(api_base_url: str | None = None):
    """Open the USD AMS Client parented to Maya's main QWidget window."""
    global _qt_window

    from PySide6.QtCore import Qt

    from ams_client.hosts.maya import MayaHost
    from ams_client.ui.main_window import AMSMainWindow

    if _qt_window is not None:
        previous = _qt_window
        _qt_window = None
        try:
            previous.destroyed.disconnect()
        except (RuntimeError, TypeError):
            pass
        try:
            previous.close()
        except RuntimeError:
            pass

    host = MayaHost()
    # AMSMainWindow automatically resolves parent via host.parent_window()
    window = AMSMainWindow(api_base_url=api_base_url, host=host)
    window.setWindowFlags(window.windowFlags() | Qt.WindowType.Window)
    _qt_window = window
    window.destroyed.connect(_clear_window_ref)
    window.show()
    window.raise_()
    window.activateWindow()
    return window


if __name__ == "__main__":
    launch_in_maya()
