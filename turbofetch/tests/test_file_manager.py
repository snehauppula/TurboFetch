"""Tests for FileManager."""

from pathlib import Path

from turbofetch.config import AppConfig
from turbofetch.network.http_client import FileMetadata
from turbofetch.storage.download_validator import DownloadValidator
from turbofetch.storage.file_manager import FileManager


def test_resolve_output_path_with_explicit_file(tmp_path: Path) -> None:
    config = AppConfig(output_directory=tmp_path)
    manager = FileManager(config)
    metadata = FileMetadata(
        url="https://example.com/a.bin",
        file_size=100,
        filename="a.bin",
        content_type="application/octet-stream",
        supports_ranges=True,
    )

    path = manager.resolve_output_path(metadata, tmp_path / "custom.bin")
    assert path == tmp_path / "custom.bin"


def test_write_stream_and_verify(tmp_path: Path) -> None:
    config = AppConfig(output_directory=tmp_path)
    manager = FileManager(config)
    destination = tmp_path / "out.bin"

    def data():
        yield b"hello"
        yield b" world"

    written = manager.write_stream(destination, data())
    assert written == 11
    DownloadValidator.validate_file_size(destination, 11)
