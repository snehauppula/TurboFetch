"""Shared byte-stream helpers for progress and metrics tracking."""

from __future__ import annotations

from collections.abc import Iterator

from turbofetch.downloader.metrics import MetricsCollector
from turbofetch.downloader.progress_tracker import ProgressTracker


def track_byte_stream(
    byte_stream: Iterator[bytes],
    *,
    chunk_index: int,
    progress: ProgressTracker | None = None,
    metrics: MetricsCollector | None = None,
) -> Iterator[bytes]:
    """
    Wrap a byte iterator to update progress and metrics as data arrives.

    Keeps stream-tracking logic in one place (DRY) for workers and
    single-thread download paths.
    """
    for data in byte_stream:
        if progress is not None:
            progress.report(chunk_index, len(data))
        if metrics is not None:
            metrics.record_bytes(len(data))
        yield data
