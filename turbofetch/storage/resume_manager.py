"""Resume support for partially downloaded chunk files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from turbofetch.downloader.chunk import Chunk


@dataclass(frozen=True)
class ChunkDownloadPlan:
    """
    Resolved byte range and write mode for one chunk.

    When ``skip`` is True the chunk is already complete and the worker
    should not open a network connection.
    """

    skip: bool
    start: int
    end: int
    append: bool
    resumed_bytes: int


class ResumeManager:
    """
    Inspects temporary part files and computes remaining byte ranges.

    Completed chunks are skipped; partially downloaded chunks resume
    from the next missing byte without restarting from scratch.
    """

    @staticmethod
    def get_completed_bytes(part_path: Path) -> int:
        """Return how many bytes are already stored in a part file."""
        if not part_path.exists():
            return 0
        return part_path.stat().st_size

    @staticmethod
    def is_chunk_complete(chunk: Chunk, part_path: Path) -> bool:
        """Return True when a part file fully covers its assigned range."""
        return ResumeManager.get_completed_bytes(part_path) >= chunk.size

    @staticmethod
    def remaining_range(chunk: Chunk, part_path: Path) -> tuple[int, int] | None:
        """
        Compute the inclusive byte range still needed for a chunk.

        Returns:
            ``(start, end)`` for the remaining bytes, or ``None`` if complete.
        """
        completed = ResumeManager.get_completed_bytes(part_path)
        if completed >= chunk.size:
            return None

        resume_start = chunk.start + completed
        return resume_start, chunk.end

    @staticmethod
    def count_resumed_bytes(chunks: list[Chunk], part_paths: list[Path]) -> int:
        """Sum bytes already present across all part files."""
        total = 0
        for chunk, part_path in zip(chunks, part_paths, strict=True):
            total += min(ResumeManager.get_completed_bytes(part_path), chunk.size)
        return total

    @classmethod
    def plan_chunk_download(
        cls,
        chunk: Chunk,
        part_path: Path,
        *,
        resume: bool,
    ) -> ChunkDownloadPlan:
        """
        Build a download plan for one chunk (shared by workers and manager).

        Centralises resume logic so workers and single-thread paths behave
        identically (DRY).
        """
        if resume:
            if cls.is_chunk_complete(chunk, part_path):
                return ChunkDownloadPlan(
                    skip=True,
                    start=chunk.start,
                    end=chunk.end,
                    append=False,
                    resumed_bytes=chunk.size,
                )

            completed = cls.get_completed_bytes(part_path)
            remaining = cls.remaining_range(chunk, part_path)
            if remaining is not None:
                start, end = remaining
                return ChunkDownloadPlan(
                    skip=False,
                    start=start,
                    end=end,
                    append=completed > 0,
                    resumed_bytes=completed,
                )

            return ChunkDownloadPlan(
                skip=False,
                start=chunk.start,
                end=chunk.end,
                append=False,
                resumed_bytes=0,
            )

        if part_path.exists():
            part_path.unlink(missing_ok=True)

        return ChunkDownloadPlan(
            skip=False,
            start=chunk.start,
            end=chunk.end,
            append=False,
            resumed_bytes=0,
        )
