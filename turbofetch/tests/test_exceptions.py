"""Tests for exception hierarchy and helpers."""

import errno

import pytest

from turbofetch.utils.exceptions import (
    DiskFullError,
    DownloadError,
    FileWriteError,
    IncompleteDownloadError,
    PermissionDeniedError,
    ServerUnavailableError,
    is_transient_error,
    map_os_error,
)


def test_map_os_error_disk_full() -> None:
    exc = OSError(errno.ENOSPC, "No space left")
    mapped = map_os_error(exc, "/tmp/file.bin")
    assert isinstance(mapped, DiskFullError)


def test_map_os_error_permission_denied() -> None:
    exc = OSError(errno.EACCES, "Permission denied")
    mapped = map_os_error(exc, "/tmp/file.bin")
    assert isinstance(mapped, PermissionDeniedError)


def test_map_os_error_generic() -> None:
    exc = OSError(errno.EIO, "I/O error")
    mapped = map_os_error(exc, "/tmp/file.bin")
    assert isinstance(mapped, FileWriteError)


def test_is_transient_error() -> None:
    assert is_transient_error(ServerUnavailableError("503"))
    assert is_transient_error(DownloadError("stream"))
    assert not is_transient_error(IncompleteDownloadError("incomplete"))
    assert not is_transient_error(DiskFullError("full"))
