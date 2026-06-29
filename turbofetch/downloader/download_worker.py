"""Worker that downloads a single byte-range chunk."""

from __future__ import annotations

from pathlib import Path

from turbofetch.config import AppConfig
from turbofetch.downloader.chunk import Chunk
from turbofetch.downloader.metrics import MetricsCollector
from turbofetch.downloader.progress_tracker import ProgressTracker, ThreadStatus
from turbofetch.downloader.retry_counter import RetryCounter
from turbofetch.downloader.stream_pipeline import track_byte_stream
from turbofetch.network.http_client import HTTPClient
from turbofetch.storage.file_manager import FileManager
from turbofetch.storage.resume_manager import ResumeManager
from turbofetch.utils.exceptions import DownloadError, IncompleteDownloadError
from turbofetch.utils.logger import Logger
from turbofetch.utils.retry import retry_with_backoff


class DownloadWorker:
    """
    Downloads one assigned chunk independently via HTTP Range requests.

    Each worker owns its own HTTPClient session for thread safety,
    supports resume via append writes, and retries only transient failures.
    """

    def __init__(
        self,
        *,
        chunk: Chunk,
        url: str,
        part_path: Path,
        config: AppConfig,
        progress: ProgressTracker,
        logger: Logger,
        metrics: MetricsCollector | None = None,
        retry_counter: RetryCounter | None = None,
    ) -> None:
        self._chunk = chunk
        self._url = url
        self._part_path = part_path
        self._config = config
        self._progress = progress
        self._logger = logger
        self._metrics = metrics
        self._retry_counter = retry_counter
        self._resume = ResumeManager()

    def run(self) -> None:
        """Download the assigned chunk with resume and per-chunk retry."""
        plan = self._resume.plan_chunk_download(
            self._chunk,
            self._part_path,
            resume=self._config.resume,
        )

        if plan.skip:
            self._progress.set_thread_status(self._chunk.index, ThreadStatus.SKIPPED)
            self._logger.info(
                "Chunk %s finished (already complete, skipped)",
                self._chunk.index,
            )
            return

        if plan.resumed_bytes > 0:
            self._progress.set_initial(self._chunk.index, plan.resumed_bytes)

        self._progress.set_thread_status(self._chunk.index, ThreadStatus.ACTIVE)
        self._logger.info(
            "Chunk %s started: bytes %s-%s -> %s%s",
            self._chunk.index,
            plan.start,
            plan.end,
            self._part_path,
            " (resuming)" if plan.append else "",
        )

        if self._metrics is not None:
            self._metrics.worker_started(self._chunk.index)

        retries_used = 0

        def on_retry(attempt: int, error: Exception, delay: float) -> None:
            nonlocal retries_used
            retries_used += 1
            if self._retry_counter is not None:
                self._retry_counter.record()
            self._logger.warning(
                "Chunk %s retry %s/%s after error: %s (waiting %.1fs)",
                self._chunk.index,
                attempt,
                self._config.max_retries,
                error,
                delay,
            )

        def download_chunk() -> int:
            http_client = HTTPClient(self._config)
            file_manager = FileManager(self._config)
            try:
                byte_stream, expected_size = http_client.stream_range_download(
                    self._url,
                    plan.start,
                    plan.end,
                )
                tracked = track_byte_stream(
                    byte_stream,
                    chunk_index=self._chunk.index,
                    progress=self._progress,
                    metrics=self._metrics,
                )
                bytes_written = file_manager.write_stream(
                    self._part_path,
                    tracked,
                    append=plan.append,
                )
                if bytes_written != expected_size:
                    raise DownloadError(
                        f"Chunk {self._chunk.index} wrote {bytes_written} bytes, "
                        f"expected {expected_size}"
                    )
                return bytes_written
            finally:
                http_client.close()

        try:
            retry_with_backoff(
                download_chunk,
                max_retries=self._config.max_retries,
                backoff_seconds=self._config.retry_backoff_seconds,
                on_retry=on_retry,
            )
        except Exception as exc:
            self._logger.error(
                "Chunk %s failed after %s attempt(s): %s",
                self._chunk.index,
                self._config.max_retries + 1,
                exc,
            )
            raise DownloadError(
                f"Chunk {self._chunk.index} failed after "
                f"{self._config.max_retries + 1} attempt(s): {exc}"
            ) from exc
        finally:
            if self._metrics is not None:
                self._metrics.worker_finished(self._chunk.index)

        part_size = self._part_path.stat().st_size
        if part_size != self._chunk.size:
            raise IncompleteDownloadError(
                f"Chunk {self._chunk.index} size mismatch: "
                f"expected {self._chunk.size}, got {part_size}"
            )

        self._progress.set_thread_status(self._chunk.index, ThreadStatus.COMPLETE)
        self._logger.info(
            "Chunk %s finished: %s bytes saved (%s retries)",
            self._chunk.index,
            f"{part_size:,}",
            retries_used,
        )
