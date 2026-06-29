"""Tests for FileManager merge operations (chunk merger)."""

from __future__ import annotations

from pathlib import Path

import pytest

from turbofetch.config import AppConfig
from turbofetch.downloader.chunk import Chunk
from turbofetch.storage.file_manager import FileManager
from turbofetch.utils.exceptions import IncompleteDownloadError


@pytest.fixture
def manager(tmp_path: Path) -> FileManager:
    return FileManager(AppConfig(output_directory=tmp_path))


def test_merge_four_parts_in_order(manager: FileManager, tmp_path: Path) -> None:
    """Chunk calculator output merged sequentially produces the original content."""
    file_size = 100
    chunks = Chunk.split_file(file_size, 4)
    destination = tmp_path / "merged.bin"
    part_paths = [manager.part_file_path(destination, chunk.index) for chunk in chunks]

    payload = b""
    for index, part_path in enumerate(part_paths):
        part_data = bytes([index + 65] * chunks[index].size)
        part_path.write_bytes(part_data)
        payload += part_data

    manager.merge_part_files(destination, chunks, part_paths)
    assert destination.read_bytes() == payload
    assert destination.stat().st_size == file_size


def test_merge_missing_part_raises(manager: FileManager, tmp_path: Path) -> None:
    chunks = Chunk.split_file(20, 2)
    destination = tmp_path / "out.bin"
    part_paths = [manager.part_file_path(destination, chunk.index) for chunk in chunks]
    part_paths[0].write_bytes(b"a" * 10)

    with pytest.raises(IncompleteDownloadError, match="Missing part file"):
        manager.merge_part_files(destination, chunks, part_paths)


def test_merge_wrong_part_size_raises(manager: FileManager, tmp_path: Path) -> None:
    chunks = Chunk.split_file(20, 2)
    destination = tmp_path / "out.bin"
    part_paths = [manager.part_file_path(destination, chunk.index) for chunk in chunks]
    part_paths[0].write_bytes(b"a" * 10)
    part_paths[1].write_bytes(b"b" * 5)

    with pytest.raises(IncompleteDownloadError, match="Part 1 size mismatch"):
        manager.merge_part_files(destination, chunks, part_paths)


def test_delete_part_files_removes_all(manager: FileManager, tmp_path: Path) -> None:
    paths = [tmp_path / f"file.part{index}" for index in range(3)]
    for path in paths:
        path.write_bytes(b"x")

    manager.delete_part_files(paths)
    assert all(not path.exists() for path in paths)
