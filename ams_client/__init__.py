"""USD Asset Management System (AMS) host-agnostic PySide6 client."""

__version__ = "1.0.0"


def launch(api_base_url: str | None = None, host=None):
    """Open the USD AMS Client window standalone or inside a supported DCC host."""
    from .ui.main_window import AMSMainWindow

    window = AMSMainWindow(api_base_url=api_base_url, host=host)
    window.show()
    window.raise_()
    window.activateWindow()
    return window
