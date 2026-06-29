"""Custom exception hierarchy for TurboFetch."""

from __future__ import annotations

import errno

from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import RequestException, Timeout


class TurboFetchError(Exception):
    """Base exception for all TurboFetch errors."""


# --- Validation ---


class InvalidURLError(TurboFetchError):
    """Raised when a URL fails validation."""


class MetadataError(TurboFetchError):
    """Raised when server metadata cannot be parsed or is insufficient."""


class IncompleteDownloadError(TurboFetchError):
    """Raised when a download or part file is incomplete or corrupt."""


# --- Network ---


class NetworkError(TurboFetchError):
    """Base class for HTTP and connectivity failures."""


class ServerUnavailableError(NetworkError):
    """Raised when the server is temporarily unavailable (5xx)."""


class DownloadError(NetworkError):
    """Raised when a download stream fails or is interrupted."""


# --- Storage ---


class StorageError(TurboFetchError):
    """Base class for file-system errors during download."""


class FileWriteError(StorageError):
    """Raised when writing to disk fails for a generic reason."""


class DiskFullError(StorageError):
    """Raised when the disk has no space left (ENOSPC)."""


class PermissionDeniedError(StorageError):
    """Raised when the process lacks permission to write a file."""


# --- Session control ---


class DownloadCancelledError(TurboFetchError):
    """Raised when a download is interrupted by the user."""


def is_transient_error(exc: BaseException) -> bool:
    """
    Return True if an operation should be retried.

    Transient failures include network timeouts, connection resets,
    and temporary server unavailability.
    """
    if isinstance(exc, (ServerUnavailableError, Timeout, RequestsConnectionError)):
        return True
    if isinstance(exc, DownloadError):
        return True
    if isinstance(exc, RequestException):
        return True
    if isinstance(exc, NetworkError):
        return True
    if isinstance(exc, OSError) and exc.errno in {
        errno.ENOSPC,
        errno.EACCES,
        errno.EPERM,
    }:
        return False
    return False


def map_os_error(exc: OSError, path: str) -> StorageError:
    """Map ``OSError`` errno values to specific storage exceptions."""
    if exc.errno in (errno.ENOSPC, errno.EDQUOT):
        return DiskFullError(f"Disk full while writing {path}: {exc}")
    if exc.errno in (errno.EACCES, errno.EPERM):
        return PermissionDeniedError(f"Permission denied for {path}: {exc}")
    return FileWriteError(f"Failed to write {path}: {exc}")
