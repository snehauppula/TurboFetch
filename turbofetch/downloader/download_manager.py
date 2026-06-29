"""Download orchestration for single- and multi-threaded downloads."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from turbofetch.config import AppConfig
from turbofetch.downloader.chunk import Chunk
from turbofetch.downloader.download_report import DownloadReport
from turbofetch.downloader.download_worker import DownloadWorker
from turbofetch.downloader.metrics import MetricsCollector, PerformanceMetrics
from turbofetch.downloader.progress_tracker import ProgressTracker
from turbofetch.downloader.retry_counter import RetryCounter
from turbofetch.downloader.stream_pipeline import track_byte_stream
from turbofetch.network.http_client import FileMetadata, HTTPClient
from turbofetch.network.url_validator import URLValidator
from turbofetch.storage.download_validator import DownloadValidator
from turbofetch.storage.file_manager import FileManager
from turbofetch.storage.resume_manager import ResumeManager
from turbofetch.utils.exceptions import (
    DownloadCancelledError,
    TurboFetchError,
)
from turbofetch.utils.logger import Logger
from turbofetch.utils.retry import retry_with_backoff


@dataclass(frozen=True)
class DownloadResult:
    """Outcome of a successful download session."""

    url: str
    output_path: Path
    file_size: int
    content_type: str | None
    supports_ranges: bool
    used_multithreading: bool = False
    resumed: bool = False
    metrics: PerformanceMetrics | None = None
    report: DownloadReport | None = None


class DownloadManager:
    """
    Orchestrates the end-to-end download workflow.

    Selects single- or multi-thread strategy, coordinates workers,
    validates output, and produces a structured download report.
    """

    def __init__(
        self,
        config: AppConfig,
        url_validator: URLValidator | None = None,
        http_client: HTTPClient | None = None,
        file_manager: FileManager | None = None,
        logger: Logger | None = None,
        validator: DownloadValidator | None = None,
    ) -> None:
        self._config = config
        self._url_validator = url_validator or URLValidator()
        self._http_client = http_client or HTTPClient(config)
        self._file_manager = file_manager or FileManager(config)
        self._logger = logger or Logger()
        self._validator = validator or DownloadValidator()
        self._resume = ResumeManager()
        self._owns_http_client = http_client is None

    def download(self, url: str, output_path: Path | None = None) -> DownloadResult:
        """
        Download a file using the best available strategy.

        Raises:
            TurboFetchError: On validation, network, or storage failure.
            DownloadCancelledError: When interrupted by the user.
        """
        validated_url = self._url_validator.validate(url)
        session_start = time.monotonic()
        retry_counter = RetryCounter()
        self._logger.info("Starting download: %s", validated_url)

        try:
            metadata = self._http_client.fetch_metadata(validated_url)
            self._log_metadata(metadata)

            destination = self._file_manager.resolve_output_path(metadata, output_path)

            if self._should_use_multithreading(metadata):
                result = self._download_multithreaded(
                    metadata, destination, retry_counter
                )
            else:
                if self._config.num_threads > 1 and not metadata.supports_ranges:
                    self._logger.warning(
                        "Server does not support HTTP Range requests; "
                        "falling back to single-thread mode"
                    )
                result = self._download_single_threaded(
                    metadata, destination, retry_counter
                )

            elapsed = time.monotonic() - session_start
            report = self._build_report(result, metadata, elapsed, retry_counter.total)
            self._logger.info("Completion time: %.2fs", elapsed)
            self._log_metrics_summary(result.metrics)

            return DownloadResult(
                url=result.url,
                output_path=result.output_path,
                file_size=result.file_size,
                content_type=result.content_type,
                supports_ranges=result.supports_ranges,
                used_multithreading=result.used_multithreading,
                resumed=result.resumed,
                metrics=result.metrics,
                report=report,
            )
        except KeyboardInterrupt as exc:
            self._logger.warning("Download interrupted; partial files retained for resume")
            raise DownloadCancelledError("Download interrupted by user") from exc
        except TurboFetchError:
            raise
        except Exception as exc:
            self._logger.exception("Unexpected download failure")
            raise TurboFetchError(f"Download failed: {exc}") from exc
        finally:
            if self._owns_http_client:
                self._http_client.close()

    def _should_use_multithreading(self, metadata: FileMetadata) -> bool:
        return (
            self._config.num_threads > 1
            and metadata.supports_ranges
            and metadata.file_size > 0
        )

    def _download_multithreaded(
        self,
        metadata: FileMetadata,
        destination: Path,
        retry_counter: RetryCounter,
    ) -> DownloadResult:
        chunks = Chunk.split_file(metadata.file_size, self._config.num_threads)
        part_paths = [
            self._file_manager.part_file_path(destination, chunk.index)
            for chunk in chunks
        ]

        resumed_bytes = 0
        if self._config.resume:
            resumed_bytes = self._resume.count_resumed_bytes(chunks, part_paths)
            if resumed_bytes > 0:
                self._logger.info(
                    "Resuming download: %s bytes already fetched",
                    f"{resumed_bytes:,}",
                )

        self._logger.info(
            "Multi-threaded download: %s threads, %s chunks -> %s",
            self._config.num_threads,
            len(chunks),
            destination,
        )

        metrics = self._create_metrics_collector()
        progress = ProgressTracker(
            metadata.file_size,
            chunks,
            self._config,
            description=metadata.filename,
        )

        if resumed_bytes > 0:
            for chunk, part_path in zip(chunks, part_paths, strict=True):
                completed = self._resume.get_completed_bytes(part_path)
                if completed > 0:
                    progress.set_initial(chunk.index, min(completed, chunk.size))

        workers = [
            DownloadWorker(
                chunk=chunk,
                url=metadata.url,
                part_path=part_path,
                config=self._config,
                progress=progress,
                logger=self._logger,
                metrics=metrics,
                retry_counter=retry_counter,
            )
            for chunk, part_path in zip(chunks, part_paths, strict=True)
        ]

        executor = ThreadPoolExecutor(max_workers=self._config.num_threads)
        futures = [executor.submit(worker.run) for worker in workers]
        try:
            for future in as_completed(futures):
                future.result()
        except KeyboardInterrupt:
            for future in futures:
                future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
            progress.close()
            raise
        except Exception as exc:
            raise TurboFetchError(f"Multi-threaded download failed: {exc}") from exc
        finally:
            executor.shutdown(wait=True)
            progress.close()

        self._validator.validate_part_files(chunks, part_paths)

        merge_start = time.monotonic()
        self._logger.info("Merge started: combining %s part files", len(part_paths))
        self._file_manager.merge_part_files(destination, chunks, part_paths)
        self._logger.info("Merge finished in %.2fs", time.monotonic() - merge_start)

        if self._config.validate_size:
            self._validator.validate_file_size(destination, metadata.file_size)

        self._file_manager.delete_part_files(part_paths)
        performance = metrics.finish(metadata.file_size) if metrics is not None else None

        return DownloadResult(
            url=metadata.url,
            output_path=destination,
            file_size=metadata.file_size,
            content_type=metadata.content_type,
            supports_ranges=metadata.supports_ranges,
            used_multithreading=True,
            resumed=resumed_bytes > 0,
            metrics=performance,
        )

    def _download_single_threaded(
        self,
        metadata: FileMetadata,
        destination: Path,
        retry_counter: RetryCounter,
    ) -> DownloadResult:
        if metadata.file_size > 0 and metadata.supports_ranges:
            return self._download_single_with_resume(metadata, destination, retry_counter)

        if (
            self._config.resume
            and destination.exists()
            and destination.stat().st_size > 0
        ):
            self._logger.warning(
                "Resume unavailable without Range support; restarting download"
            )
            destination.unlink(missing_ok=True)

        self._logger.info(
            "Single-thread download: %s -> %s",
            metadata.filename,
            destination,
        )

        metrics = self._create_metrics_collector()
        chunk = (
            Chunk.create_full_file(metadata.file_size)
            if metadata.file_size > 0
            else Chunk(index=0, start=0, end=0)
        )
        progress = ProgressTracker(
            metadata.file_size if metadata.file_size > 0 else None,
            [chunk],
            self._config,
            description=metadata.filename,
        )

        def download_operation() -> int:
            byte_stream, stream_total = self._http_client.stream_download(metadata.url)
            if metadata.file_size <= 0 and stream_total is not None:
                progress.set_total(stream_total)

            tracked = track_byte_stream(
                byte_stream,
                chunk_index=0,
                progress=progress,
                metrics=metrics,
            )
            return self._file_manager.write_stream(destination, tracked)

        def on_retry(attempt: int, error: Exception, delay: float) -> None:
            retry_counter.record()
            self._logger.warning(
                "Single-thread retry %s/%s: %s (waiting %.1fs)",
                attempt,
                self._config.max_retries,
                error,
                delay,
            )

        try:
            retry_with_backoff(
                download_operation,
                max_retries=self._config.max_retries,
                backoff_seconds=self._config.retry_backoff_seconds,
                on_retry=on_retry,
            )
        finally:
            progress.close()

        bytes_written = destination.stat().st_size if destination.exists() else 0
        if self._config.validate_size and metadata.file_size > 0:
            self._validator.validate_file_size(destination, metadata.file_size)

        performance = metrics.finish(bytes_written) if metrics is not None else None

        return DownloadResult(
            url=metadata.url,
            output_path=destination,
            file_size=bytes_written if metadata.file_size < 0 else metadata.file_size,
            content_type=metadata.content_type,
            supports_ranges=metadata.supports_ranges,
            used_multithreading=False,
            resumed=False,
            metrics=performance,
        )

    def _download_single_with_resume(
        self,
        metadata: FileMetadata,
        destination: Path,
        retry_counter: RetryCounter,
    ) -> DownloadResult:
        chunk = Chunk.create_full_file(metadata.file_size)
        part_path = self._file_manager.part_file_path(destination, 0)
        plan = self._resume.plan_chunk_download(
            chunk, part_path, resume=self._config.resume
        )

        if plan.skip:
            self._file_manager.replace_file(part_path, destination)
            if self._config.validate_size:
                self._validator.validate_file_size(destination, metadata.file_size)
            self._logger.info("Download complete (resumed from existing part file)")
            return DownloadResult(
                url=metadata.url,
                output_path=destination,
                file_size=metadata.file_size,
                content_type=metadata.content_type,
                supports_ranges=metadata.supports_ranges,
                used_multithreading=False,
                resumed=True,
                metrics=None,
            )

        if plan.resumed_bytes > 0:
            self._logger.info(
                "Resuming single-thread download from byte %s",
                f"{plan.resumed_bytes:,}",
            )

        metrics = self._create_metrics_collector()
        progress = ProgressTracker(
            metadata.file_size,
            [chunk],
            self._config,
            description=metadata.filename,
        )
        if plan.resumed_bytes > 0:
            progress.set_initial(0, plan.resumed_bytes)

        def download_operation() -> int:
            byte_stream, expected_size = self._http_client.stream_range_download(
                metadata.url,
                plan.start,
                plan.end,
            )
            tracked = track_byte_stream(
                byte_stream,
                chunk_index=0,
                progress=progress,
                metrics=metrics,
            )
            return self._file_manager.write_stream(part_path, tracked, append=plan.append)

        def on_retry(attempt: int, error: Exception, delay: float) -> None:
            retry_counter.record()
            self._logger.warning(
                "Single-thread retry %s/%s: %s (waiting %.1fs)",
                attempt,
                self._config.max_retries,
                error,
                delay,
            )

        try:
            retry_with_backoff(
                download_operation,
                max_retries=self._config.max_retries,
                backoff_seconds=self._config.retry_backoff_seconds,
                on_retry=on_retry,
            )
        finally:
            progress.close()

        self._validator.validate_part_files([chunk], [part_path])
        self._file_manager.replace_file(part_path, destination)

        if self._config.validate_size:
            self._validator.validate_file_size(destination, metadata.file_size)

        performance = metrics.finish(metadata.file_size) if metrics is not None else None

        return DownloadResult(
            url=metadata.url,
            output_path=destination,
            file_size=metadata.file_size,
            content_type=metadata.content_type,
            supports_ranges=metadata.supports_ranges,
            used_multithreading=False,
            resumed=plan.resumed_bytes > 0,
            metrics=performance,
        )

    def _create_metrics_collector(self) -> MetricsCollector | None:
        if not self._config.enable_metrics:
            return None
        return MetricsCollector(
            self._config.num_threads,
            sample_interval=self._config.metrics_sample_interval,
        )

    def _build_report(
        self,
        result: DownloadResult,
        metadata: FileMetadata,
        elapsed: float,
        total_retries: int,
    ) -> DownloadReport:
        avg_speed = 0.0
        peak_speed = 0.0
        if result.metrics is not None:
            avg_speed = result.metrics.average_speed_bps
            peak_speed = result.metrics.peak_speed_bps
        elif elapsed > 0:
            avg_speed = result.file_size / elapsed

        thread_count = self._config.num_threads if result.used_multithreading else 1

        return DownloadReport.from_result(
            filename=metadata.filename,
            output_path=result.output_path,
            file_size=result.file_size,
            time_taken_seconds=elapsed,
            thread_count=thread_count,
            total_retries=total_retries,
            average_speed_bps=avg_speed,
            peak_speed_bps=peak_speed,
            used_multithreading=result.used_multithreading,
            resumed=result.resumed,
            status="completed",
        )

    def _log_metrics_summary(self, metrics: PerformanceMetrics | None) -> None:
        if metrics is None:
            return
        self._logger.info("Elapsed time: %.2fs", metrics.elapsed_seconds)
        self._logger.info(
            "Average speed: %s",
            MetricsCollector.format_speed(metrics.average_speed_bps),
        )
        self._logger.info(
            "Peak speed: %s",
            MetricsCollector.format_speed(metrics.peak_speed_bps),
        )
        self._logger.info(
            "Thread utilization: %.1f%%",
            metrics.thread_utilization * 100,
        )

    def _log_metadata(self, metadata: FileMetadata) -> None:
        self._logger.info("Resolved URL: %s", metadata.url)
        self._logger.info("Filename: %s", metadata.filename)
        self._logger.info("Content-Type: %s", metadata.content_type or "unknown")
        self._logger.info("File size: %s", self._format_size(metadata.file_size))
        self._logger.info("Range support: %s", metadata.supports_ranges)

    @staticmethod
    def _format_size(size: int) -> str:
        if size < 0:
            return "unknown"
        return f"{size:,} bytes"
