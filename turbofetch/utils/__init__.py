"""Utility sub-package."""

from turbofetch.utils.exceptions import (
    DiskFullError,
    DownloadCancelledError,
    DownloadError,
    FileWriteError,
    IncompleteDownloadError,
    InvalidURLError,
    MetadataError,
    NetworkError,
    PermissionDeniedError,
    ServerUnavailableError,
    StorageError,
    TurboFetchError,
    is_transient_error,
    map_os_error,
)
from turbofetch.utils.logger import Logger

__all__ = [
    "DiskFullError",
    "DownloadCancelledError",
    "DownloadError",
    "FileWriteError",
    "IncompleteDownloadError",
    "InvalidURLError",
    "Logger",
    "MetadataError",
    "NetworkError",
    "PermissionDeniedError",
    "ServerUnavailableError",
    "StorageError",
    "TurboFetchError",
    "is_transient_error",
    "map_os_error",
]
