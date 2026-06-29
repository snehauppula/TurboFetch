"""Retry helpers with exponential backoff."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

from turbofetch.utils.exceptions import is_transient_error

T = TypeVar("T")


def retry_with_backoff(
    operation: Callable[[], T],
    *,
    max_retries: int,
    backoff_seconds: float,
    on_retry: Callable[[int, Exception, float], None] | None = None,
) -> T:
    """
    Execute an operation with per-attempt retries and exponential backoff.

    Only transient network errors are retried; storage and validation
    failures propagate immediately.
    """
    attempt = 0
    last_error: Exception | None = None

    while attempt <= max_retries:
        try:
            return operation()
        except Exception as exc:
            last_error = exc
            if not is_transient_error(exc) or attempt >= max_retries:
                break

            delay = backoff_seconds * (2**attempt)
            if on_retry is not None:
                on_retry(attempt + 1, exc, delay)
            time.sleep(delay)
            attempt += 1

    assert last_error is not None
    raise last_error
