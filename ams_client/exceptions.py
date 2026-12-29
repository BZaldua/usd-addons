"""Domain exceptions for the USD AMS client."""

from __future__ import annotations

from typing import Any


class AMSError(Exception):
    """Base error raised by the AMS client."""


class AMSNetworkError(AMSError):
    """Raised when the API server cannot be reached or times out."""


class AMSApiError(AMSError):
    """Raised when the API returns a non-success HTTP status code."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        payload: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class AMSConflictError(AMSApiError):
    """Raised on HTTP 409 conflicts (e.g., creating an asset with conflicting type)."""


class AMSNotFoundError(AMSApiError):
    """Raised on HTTP 404 responses (e.g., missing asset, preview, or diff image)."""


class AMSValidationError(AMSApiError):
    """Raised on HTTP 400/422 validation failures (e.g., USD sanity check errors)."""


class AMSIntegrityError(AMSError):
    """Raised when a downloaded file fails SHA-256 verification."""
