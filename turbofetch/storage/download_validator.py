"""Download integrity validation."""

from __future__ import annotations

from pathlib import Path

from turbofetch.downloader.chunk import Chunk
from turbofetch.utils.exceptions import IncompleteDownloadError


class DownloadValidator:
    """
    Validates downloaded files and part files for completeness.

    Acts as a checksum surrogate when the server only provides
    Content-Length: size mismatch reliably detects incomplete downloads.
    """

    @staticmethod
    def validate_file_size(destination: Path, expected_size: int) -> None:
        """
        Verify the final file matches the expected byte count.

        Raises:
            IncompleteDownloadError: When the file is missing or wrong size.
        """
        if expected_size < 0:
            return

        if not destination.exists():
            raise IncompleteDownloadError(f"Output file not found: {destination}")

        actual_size = destination.stat().st_size
        if actual_size != expected_size:
            raise IncompleteDownloadError(
                f"Incomplete download for {destination}: "
                f"expected {expected_size:,} bytes, got {actual_size:,} bytes "
                f"({expected_size - actual_size:,} bytes missing)"
            )

    @staticmethod
    def validate_part_files(chunks: list[Chunk], part_paths: list[Path]) -> None:
        """
        Verify every part file exists and matches its chunk size.

        Raises:
            IncompleteDownloadError: When any part is missing or incomplete.
        """
        for chunk, part_path in zip(chunks, part_paths, strict=True):
            if not part_path.exists():
                raise IncompleteDownloadError(
                    f"Missing part file for chunk {chunk.index}: {part_path}"
                )

            part_size = part_path.stat().st_size
            if part_size != chunk.size:
                raise IncompleteDownloadError(
                    f"Incomplete chunk {chunk.index}: "
                    f"expected {chunk.size:,} bytes, got {part_size:,} bytes"
                )
