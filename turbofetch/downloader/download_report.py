"""Final download report generation."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from turbofetch.downloader.metrics import MetricsCollector


@dataclass(frozen=True)
class DownloadReport:
    """
    Structured summary of a completed download session.

    Suitable for CLI output, logging, and portfolio demonstrations
    of observability in a backend system.
    """

    filename: str
    file_size: int
    output_path: Path
    time_taken_seconds: float
    average_speed_bps: float
    peak_speed_bps: float
    thread_count: int
    total_retries: int
    status: str
    used_multithreading: bool = False
    resumed: bool = False

    def format_text(self) -> str:
        """Return a human-readable report suitable for terminal output."""
        lines = [
            "",
            "=" * 52,
            "  TurboFetch Download Report",
            "=" * 52,
            f"  File Name     : {self.filename}",
            f"  Size          : {self.file_size:,} bytes ({self.file_size / (1024 * 1024):.2f} MiB)",
            f"  Output Path   : {self.output_path}",
            f"  Status        : {self.status}",
            f"  Time Taken    : {self.time_taken_seconds:.2f}s",
            f"  Average Speed : {MetricsCollector.format_speed(self.average_speed_bps)}",
            f"  Peak Speed    : {MetricsCollector.format_speed(self.peak_speed_bps)}",
            f"  Thread Count  : {self.thread_count}",
            f"  Total Retries : {self.total_retries}",
            f"  Mode          : {'multi-threaded' if self.used_multithreading else 'single-threaded'}",
            f"  Resumed       : {'yes' if self.resumed else 'no'}",
            "=" * 52,
        ]
        return "\n".join(lines)

    def format_json(self) -> str:
        """Return a JSON representation of the report."""
        payload = asdict(self)
        payload["output_path"] = str(self.output_path)
        return json.dumps(payload, indent=2)

    @classmethod
    def from_result(
        cls,
        *,
        filename: str,
        output_path: Path,
        file_size: int,
        time_taken_seconds: float,
        thread_count: int,
        total_retries: int,
        average_speed_bps: float = 0.0,
        peak_speed_bps: float = 0.0,
        used_multithreading: bool = False,
        resumed: bool = False,
        status: str = "completed",
    ) -> DownloadReport:
        """Build a report from session outcome fields."""
        return cls(
            filename=filename,
            file_size=file_size,
            output_path=output_path,
            time_taken_seconds=time_taken_seconds,
            average_speed_bps=average_speed_bps,
            peak_speed_bps=peak_speed_bps,
            thread_count=thread_count,
            total_retries=total_retries,
            status=status,
            used_multithreading=used_multithreading,
            resumed=resumed,
        )
