"""Application-wide configuration."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    """
    Immutable runtime configuration for TurboFetch.

    All tunable values live here so behaviour can be changed in one place
    without modifying downloader, network, or storage modules.
    """

    # --- Network ---
    connect_timeout: float = 10.0
    read_timeout: float = 30.0
    user_agent: str = "TurboFetch/1.0.0"

    # --- I/O ---
    buffer_size: int = 8192
    merge_buffer_size: int = 1024 * 1024
    output_directory: Path = field(default_factory=lambda: Path("."))

    # --- Concurrency ---
    num_threads: int = 4

    # --- Retry ---
    max_retries: int = 3
    retry_backoff_seconds: float = 1.0

    # --- Resume ---
    resume: bool = True

    # --- Validation ---
    validate_size: bool = True

    # --- Progress & metrics ---
    enable_thread_progress: bool = True
    enable_metrics: bool = True
    progress_min_interval: float = 0.1
    metrics_sample_interval: float = 0.5

    # --- Logging ---
    log_file: Path | None = None
    log_max_bytes: int = 5 * 1024 * 1024
    log_backup_count: int = 3
    debug: bool = False

    def __post_init__(self) -> None:
        if self.connect_timeout <= 0:
            raise ValueError("connect_timeout must be positive")
        if self.read_timeout <= 0:
            raise ValueError("read_timeout must be positive")
        if self.buffer_size < 1024:
            raise ValueError("buffer_size must be at least 1024 bytes")
        if self.merge_buffer_size < 1024:
            raise ValueError("merge_buffer_size must be at least 1024 bytes")
        if self.num_threads < 1:
            raise ValueError("num_threads must be at least 1")
        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        if self.retry_backoff_seconds < 0:
            raise ValueError("retry_backoff_seconds must be non-negative")
        if self.progress_min_interval <= 0:
            raise ValueError("progress_min_interval must be positive")
        if self.metrics_sample_interval <= 0:
            raise ValueError("metrics_sample_interval must be positive")
        if self.log_max_bytes < 1024:
            raise ValueError("log_max_bytes must be at least 1024 bytes")
        if self.log_backup_count < 0:
            raise ValueError("log_backup_count must be non-negative")

        object.__setattr__(self, "output_directory", Path(self.output_directory))
        if self.log_file is not None:
            object.__setattr__(self, "log_file", Path(self.log_file))

    @property
    def request_timeout(self) -> tuple[float, float]:
        """Return (connect_timeout, read_timeout) tuple for HTTP requests."""
        return (self.connect_timeout, self.read_timeout)
