"""Thread-safe retry counter for download reports."""

from __future__ import annotations

import threading


class RetryCounter:
    """Tracks the total number of retry attempts across all workers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._count = 0

    def record(self, attempts: int = 1) -> None:
        with self._lock:
            self._count += attempts

    @property
    def total(self) -> int:
        with self._lock:
            return self._count
