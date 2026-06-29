"""Tests for retry with backoff."""

from turbofetch.utils.exceptions import DownloadError
from turbofetch.utils.retry import retry_with_backoff


def test_retry_succeeds_on_transient_error() -> None:
    attempts = {"count": 0}
    retries: list[tuple[int, float]] = []

    def flaky() -> str:
        attempts["count"] += 1
        if attempts["count"] < 2:
            raise DownloadError("temporary network failure")
        return "ok"

    def on_retry(attempt: int, _error: Exception, delay: float) -> None:
        retries.append((attempt, delay))

    result = retry_with_backoff(
        flaky,
        max_retries=3,
        backoff_seconds=0.01,
        on_retry=on_retry,
    )
    assert result == "ok"
    assert len(retries) == 1


def test_retry_does_not_retry_storage_errors() -> None:
    from turbofetch.utils.exceptions import DiskFullError

    attempts = {"count": 0}

    def fail_disk() -> None:
        attempts["count"] += 1
        raise DiskFullError("no space")

    try:
        retry_with_backoff(fail_disk, max_retries=3, backoff_seconds=0.01)
    except DiskFullError:
        pass

    assert attempts["count"] == 1
