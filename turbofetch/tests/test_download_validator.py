"""Tests for DownloadValidator."""

from pathlib import Path

import pytest

from turbofetch.downloader.chunk import Chunk
from turbofetch.storage.download_validator import DownloadValidator
from turbofetch.utils.exceptions import IncompleteDownloadError


def test_validate_file_size_success(tmp_path: Path) -> None:
    target = tmp_path / "file.bin"
    target.write_bytes(b"x" * 100)
    DownloadValidator.validate_file_size(target, 100)


def test_validate_file_size_detects_incomplete(tmp_path: Path) -> None:
    target = tmp_path / "file.bin"
    target.write_bytes(b"x" * 50)

    with pytest.raises(IncompleteDownloadError, match="50 bytes missing"):
        DownloadValidator.validate_file_size(target, 100)


def test_validate_part_files(tmp_path: Path) -> None:
    chunks = Chunk.split_file(20, 2)
    paths = [tmp_path / f"p{chunk.index}" for chunk in chunks]
    paths[0].write_bytes(b"a" * 10)
    paths[1].write_bytes(b"b" * 5)

    with pytest.raises(IncompleteDownloadError, match="Incomplete chunk 1"):
        DownloadValidator.validate_part_files(chunks, paths)
