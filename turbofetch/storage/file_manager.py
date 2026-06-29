"""File system operations for downloaded content."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from turbofetch.config import AppConfig
from turbofetch.downloader.chunk import Chunk
from turbofetch.network.http_client import FileMetadata
from turbofetch.utils.exceptions import IncompleteDownloadError, map_os_error


class FileManager:
    """
    Manages output path resolution and streaming writes to disk.

    Keeps file I/O concerns isolated from networking and orchestration.
    All reads and writes use buffered streaming — files are never fully
    loaded into memory.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def resolve_output_path(
        self,
        metadata: FileMetadata,
        output_path: Path | None = None,
    ) -> Path:
        """Determine the final on-disk path for a download."""
        if output_path is None:
            return self._config.output_directory / metadata.filename

        output_path = Path(output_path)
        if output_path.is_dir() or str(output_path).endswith(("/", "\\")):
            return output_path / metadata.filename
        return output_path

    def write_stream(
        self,
        destination: Path,
        data_stream: Iterator[bytes],
        *,
        append: bool = False,
    ) -> int:
        """Write a byte stream to disk using buffered I/O."""
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise map_os_error(exc, str(destination.parent)) from exc

        bytes_written = 0
        mode = "ab" if append else "wb"

        try:
            with destination.open(mode) as file_handle:
                for chunk in data_stream:
                    file_handle.write(chunk)
                    bytes_written += len(chunk)
        except OSError as exc:
            raise map_os_error(exc, str(destination)) from exc

        return bytes_written

    @staticmethod
    def part_file_path(destination: Path, chunk_index: int) -> Path:
        """Return the temporary part file path for a chunk (e.g. file.dat.part0)."""
        return Path(f"{destination}.part{chunk_index}")

    def merge_part_files(
        self,
        destination: Path,
        chunks: list[Chunk],
        part_paths: list[Path],
    ) -> None:
        """Merge ordered part files into the final output file."""
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise map_os_error(exc, str(destination.parent)) from exc

        merge_buffer = max(self._config.merge_buffer_size, self._config.buffer_size)

        try:
            with destination.open("wb") as output_file:
                for chunk, part_path in zip(chunks, part_paths, strict=True):
                    if not part_path.exists():
                        raise IncompleteDownloadError(
                            f"Missing part file for chunk {chunk.index}: {part_path}"
                        )

                    part_size = part_path.stat().st_size
                    if part_size != chunk.size:
                        raise IncompleteDownloadError(
                            f"Part {chunk.index} size mismatch: "
                            f"expected {chunk.size:,}, got {part_size:,}"
                        )

                    with part_path.open("rb") as part_file:
                        while True:
                            data = part_file.read(merge_buffer)
                            if not data:
                                break
                            output_file.write(data)
        except OSError as exc:
            raise map_os_error(exc, str(destination)) from exc

    @staticmethod
    def delete_part_files(part_paths: list[Path]) -> None:
        """Remove temporary part files after a successful merge."""
        for part_path in part_paths:
            if not part_path.exists():
                continue
            try:
                part_path.unlink()
            except OSError as exc:
                raise map_os_error(exc, str(part_path)) from exc

    @staticmethod
    def replace_file(source: Path, destination: Path) -> None:
        """Atomically replace destination with source where supported."""
        try:
            source.replace(destination)
        except OSError as exc:
            raise map_os_error(exc, str(destination)) from exc
