"""Thread-safe download progress tracking with interactive display."""

from __future__ import annotations

import threading
from enum import Enum

from tqdm import tqdm

from turbofetch.config import AppConfig
from turbofetch.downloader.chunk import Chunk


class ThreadStatus(str, Enum):
    """Lifecycle state of a download worker thread."""

    PENDING = "pending"
    ACTIVE = "downloading"
    COMPLETE = "done"
    SKIPPED = "skipped"


class ProgressTracker:
    """
    Thread-safe progress display with total and per-thread bars.

    Displays speed, ETA, downloaded megabytes, and per-thread status on
    the aggregate progress bar while workers run concurrently.
    """

    _TOTAL_BAR_FORMAT = (
        "{desc}: {percentage:3.0f}%|{bar}| "
        "{n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]"
    )

    def __init__(
        self,
        total_bytes: int | None,
        chunks: list[Chunk],
        config: AppConfig,
        *,
        description: str = "Total",
    ) -> None:
        self._lock = threading.Lock()
        self._downloaded = 0
        self._total_bytes = total_bytes or 0
        self._chunks = {chunk.index: chunk for chunk in chunks}
        self._thread_status: dict[int, ThreadStatus] = {
            chunk.index: ThreadStatus.PENDING for chunk in chunks
        }
        self._thread_downloaded: dict[int, int] = {chunk.index: 0 for chunk in chunks}

        tqdm.set_lock(threading.Lock())

        self._total_bar = tqdm(
            total=total_bytes,
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            desc=description,
            position=0,
            leave=True,
            mininterval=config.progress_min_interval,
            bar_format=self._TOTAL_BAR_FORMAT,
        )
        self._refresh_postfix()

        self._chunk_bars: dict[int, tqdm] = {}
        if config.enable_thread_progress and len(chunks) > 1:
            for chunk in chunks:
                self._chunk_bars[chunk.index] = tqdm(
                    total=chunk.size,
                    unit="B",
                    unit_scale=True,
                    unit_divisor=1024,
                    desc=f"Thread {chunk.index}",
                    position=chunk.index + 1,
                    leave=False,
                    mininterval=config.progress_min_interval,
                    bar_format=self._TOTAL_BAR_FORMAT,
                )

    def set_thread_status(self, chunk_index: int, status: ThreadStatus) -> None:
        """Update the lifecycle status for a worker thread."""
        with self._lock:
            self._thread_status[chunk_index] = status
            self._refresh_postfix()

    def set_initial(self, chunk_index: int, already_downloaded: int) -> None:
        """Pre-fill progress for resumed bytes without double-counting."""
        if already_downloaded <= 0:
            return

        with self._lock:
            self._downloaded += already_downloaded
            self._thread_downloaded[chunk_index] = (
                self._thread_downloaded.get(chunk_index, 0) + already_downloaded
            )
            self._total_bar.update(already_downloaded)
            if chunk_index in self._chunk_bars:
                self._chunk_bars[chunk_index].update(already_downloaded)
            if already_downloaded >= self._chunks[chunk_index].size:
                self._thread_status[chunk_index] = ThreadStatus.SKIPPED
            self._refresh_postfix()

    def report(self, chunk_index: int, bytes_delta: int) -> None:
        """Record newly downloaded bytes in a thread-safe manner."""
        if bytes_delta <= 0:
            return

        with self._lock:
            self._downloaded += bytes_delta
            self._thread_downloaded[chunk_index] = (
                self._thread_downloaded.get(chunk_index, 0) + bytes_delta
            )
            self._thread_status.setdefault(chunk_index, ThreadStatus.ACTIVE)
            if self._thread_status[chunk_index] == ThreadStatus.PENDING:
                self._thread_status[chunk_index] = ThreadStatus.ACTIVE

            self._total_bar.update(bytes_delta)
            if chunk_index in self._chunk_bars:
                self._chunk_bars[chunk_index].update(bytes_delta)
            self._refresh_postfix()

    def _refresh_postfix(self) -> None:
        """Update the total bar postfix with MB downloaded and thread status."""
        downloaded_mb = self._downloaded / (1024 * 1024)
        total_mb = self._total_bytes / (1024 * 1024)
        status_parts = [
            f"T{index}:{self._thread_status[index].value}"
            for index in sorted(self._thread_status)
        ]
        status_summary = " ".join(status_parts)
        self._total_bar.set_postfix_str(
            f"{downloaded_mb:.2f}/{total_mb:.2f} MB | {status_summary}",
            refresh=False,
        )

    def set_total(self, total_bytes: int) -> None:
        """Update the total size when it becomes known mid-download."""
        with self._lock:
            self._total_bytes = total_bytes
            self._total_bar.total = total_bytes
            self._total_bar.refresh()
            self._refresh_postfix()

    def close(self) -> None:
        with self._lock:
            self._total_bar.close()
            for bar in self._chunk_bars.values():
                bar.close()

    @property
    def downloaded_bytes(self) -> int:
        with self._lock:
            return self._downloaded

    def get_thread_status(self, chunk_index: int) -> ThreadStatus:
        with self._lock:
            return self._thread_status.get(chunk_index, ThreadStatus.PENDING)
