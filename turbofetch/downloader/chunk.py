"""Byte-range chunk model for parallel downloads."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    """
    Represents a contiguous byte range within a file.

    Used by ``Chunk.split_file`` to divide work across worker threads.
    """

    index: int
    start: int
    end: int

    @property
    def size(self) -> int:
        """Return the number of bytes in this chunk."""
        return self.end - self.start + 1

    @classmethod
    def create_full_file(cls, file_size: int) -> Chunk:
        """
        Create a single chunk spanning the entire file.

        Args:
            file_size: Total file size in bytes.

        Returns:
            One Chunk covering bytes [0, file_size - 1].

        Raises:
            ValueError: If file_size is not positive.
        """
        if file_size <= 0:
            raise ValueError("file_size must be positive to create a full-file chunk")

        return cls(index=0, start=0, end=file_size - 1)

    @classmethod
    def split_file(cls, file_size: int, num_chunks: int) -> list[Chunk]:
        """
        Split a file into equal byte-range chunks for parallel workers.

        Args:
            file_size: Total file size in bytes.
            num_chunks: Desired number of chunks.

        Returns:
            Ordered list of Chunk instances covering the full file.
        """
        if file_size <= 0:
            raise ValueError("file_size must be positive")
        if num_chunks <= 0:
            raise ValueError("num_chunks must be positive")

        effective = min(num_chunks, file_size)
        base_size = file_size // effective
        remainder = file_size % effective

        chunks: list[Chunk] = []
        cursor = 0

        for index in range(effective):
            extra = 1 if index < remainder else 0
            chunk_size = base_size + extra
            start = cursor
            end = cursor + chunk_size - 1
            chunks.append(cls(index=index, start=start, end=end))
            cursor = end + 1

        return chunks
