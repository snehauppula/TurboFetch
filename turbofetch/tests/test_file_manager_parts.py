"""Tests for FileManager part file helpers."""

from pathlib import Path

from turbofetch.config import AppConfig
from turbofetch.downloader.chunk import Chunk
from turbofetch.storage.file_manager import FileManager


def test_part_file_path() -> None:
    path = FileManager.part_file_path(Path("downloads/file.dat"), 2)
    assert path == Path("downloads/file.dat.part2")


def test_merge_and_delete_part_files(tmp_path: Path) -> None:
    config = AppConfig(output_directory=tmp_path)
    manager = FileManager(config)
    destination = tmp_path / "output.bin"
    chunks = Chunk.split_file(20, 2)

    part_paths = [manager.part_file_path(destination, chunk.index) for chunk in chunks]
    part_paths[0].write_bytes(b"a" * 10)
    part_paths[1].write_bytes(b"b" * 10)

    manager.merge_part_files(destination, chunks, part_paths)
    assert destination.read_bytes() == b"a" * 10 + b"b" * 10

    manager.delete_part_files(part_paths)
    assert all(not path.exists() for path in part_paths)
