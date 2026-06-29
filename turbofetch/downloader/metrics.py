"""Download performance metrics collection."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class PerformanceMetrics:
    """Summary statistics for a completed download session."""

    elapsed_seconds: float
    average_speed_bps: float
    peak_speed_bps: float
    thread_utilization: float
    total_bytes: int


class MetricsCollector:
    """
    Thread-safe collector for speed and worker utilization metrics.

    Samples throughput periodically to compute average and peak speed,
    and tracks per-worker active time for thread utilization.
    """

    def __init__(self, num_threads: int, *, sample_interval: float = 0.5) -> None:
        self._num_threads = num_threads
        self._sample_interval = sample_interval
        self._lock = threading.Lock()
        self._start_time = time.monotonic()
        self._end_time: float | None = None
        self._total_bytes = 0
        self._last_sample_time = self._start_time
        self._last_sample_bytes = 0
        self._peak_speed = 0.0
        self._speed_sum = 0.0
        self._speed_samples = 0
        self._worker_starts: dict[int, float] = {}
        self._worker_ends: dict[int, float] = {}

    def record_bytes(self, byte_count: int) -> None:
        """Record newly downloaded bytes and update speed samples."""
        if byte_count <= 0:
            return

        with self._lock:
            self._total_bytes += byte_count
            now = time.monotonic()
            elapsed_since_sample = now - self._last_sample_time

            if elapsed_since_sample >= self._sample_interval:
                delta_bytes = self._total_bytes - self._last_sample_bytes
                speed = delta_bytes / elapsed_since_sample
                self._peak_speed = max(self._peak_speed, speed)
                self._speed_sum += speed
                self._speed_samples += 1
                self._last_sample_time = now
                self._last_sample_bytes = self._total_bytes

    def worker_started(self, chunk_index: int) -> None:
        with self._lock:
            self._worker_starts[chunk_index] = time.monotonic()

    def worker_finished(self, chunk_index: int) -> None:
        with self._lock:
            self._worker_ends[chunk_index] = time.monotonic()

    def finish(self, total_bytes: int) -> PerformanceMetrics:
        """Finalize metrics and return the session summary."""
        with self._lock:
            self._end_time = time.monotonic()
            elapsed = self._end_time - self._start_time

            if self._speed_samples == 0 and elapsed > 0:
                avg_speed = total_bytes / elapsed
                self._peak_speed = max(self._peak_speed, avg_speed)
            else:
                avg_speed = self._speed_sum / self._speed_samples if self._speed_samples else 0.0

            active_time = sum(
                self._worker_ends.get(index, self._end_time)
                - self._worker_starts.get(index, self._start_time)
                for index in self._worker_starts
            )
            capacity = elapsed * self._num_threads if elapsed > 0 else 1.0
            utilization = min(active_time / capacity, 1.0) if capacity > 0 else 0.0

            return PerformanceMetrics(
                elapsed_seconds=elapsed,
                average_speed_bps=avg_speed,
                peak_speed_bps=self._peak_speed,
                thread_utilization=utilization,
                total_bytes=total_bytes,
            )

    @staticmethod
    def format_speed(speed_bps: float) -> str:
        """Format bytes-per-second as a human-readable string."""
        if speed_bps >= 1024 * 1024:
            return f"{speed_bps / (1024 * 1024):.2f} MiB/s"
        if speed_bps >= 1024:
            return f"{speed_bps / 1024:.2f} KiB/s"
        return f"{speed_bps:.0f} B/s"
