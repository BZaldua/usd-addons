"""Abstract Strategy/Adapter contract for DCC host integrations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget


class DCCHostError(RuntimeError):
    """Raised when a DCC host USD operation fails."""


class BaseDCCHost(ABC):
    """Abstract interface decoupling ``ams_client`` from specific DCC APIs.

    Concrete implementations encapsulate host-specific modules (such as ``bpy``
    or ``maya``) so the PySide6 UI and REST core remain completely host-agnostic.
    """

    @property
    @abstractmethod
    def host_name(self) -> str:
        """Human-readable name of the active host (e.g. ``"Blender"``)."""

    @property
    @abstractmethod
    def can_export(self) -> bool:
        """Whether the host supports exporting the active scene to USD."""

    @property
    @abstractmethod
    def can_import(self) -> bool:
        """Whether the host supports importing or opening a USD/USDZ file."""

    @property
    def is_dcc(self) -> bool:
        """Return True when running embedded inside a DCC application."""
        return True

    @property
    def status_label(self) -> str:
        """Short label displayed in the main toolbar connection indicator."""
        return f"{self.host_name} Connected" if self.is_dcc else "Standalone Mode"

    @property
    def import_button_label(self) -> str:
        """Label for the primary resolve/import action button."""
        return f"Import into {self.host_name}"

    @property
    def import_tooltip(self) -> str:
        """Tooltip for the primary resolve/import action button."""
        if self.can_import:
            return f"Resolve the master USDZ and import it into {self.host_name}."
        return f"Import is not available in {self.host_name} mode."

    @property
    def export_button_label(self) -> str:
        """Label for the active-scene export button in the Publish tab."""
        return "Export from Active Scene"

    @property
    def export_tooltip(self) -> str:
        """Tooltip for the active-scene export button in the Publish tab."""
        if self.can_export:
            return f"Export the active {self.host_name} scene or selection to USD."
        return "Available when launched inside a supported DCC host (Blender / Maya)."

    @abstractmethod
    def import_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Import or open a USD/USDZ file in the host environment.

        Returns True on success, False if the operation was cancelled or unsupported.
        Raises ``DCCHostError`` on fatal host or I/O failures.
        """

    @abstractmethod
    def export_usd(self, filepath: str, options: dict[str, Any] | None = None) -> bool:
        """Export the active host scene (or selection) to a USD file.

        Returns True on success, False if unsupported or cancelled.
        Raises ``DCCHostError`` on fatal host or I/O failures.
        """

    @abstractmethod
    def get_current_scene_name(self) -> str:
        """Return the active scene/level stem name, or an empty string if none."""

    @abstractmethod
    def parent_window(self) -> QWidget | None:
        """Return a QWidget parent for embedding the client window, or None."""

    def attach_window(self, window: QWidget) -> None:
        """Optional post-show hook for native host window parenting."""
        return None
