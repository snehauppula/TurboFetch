"""Downloader sub-package."""

from turbofetch.downloader.chunk import Chunk
from turbofetch.downloader.download_manager import DownloadManager, DownloadResult
from turbofetch.downloader.download_worker import DownloadWorker
from turbofetch.downloader.metrics import MetricsCollector, PerformanceMetrics
from turbofetch.downloader.progress_tracker import ProgressTracker, ThreadStatus

__all__ = [
    "Chunk",
    "DownloadManager",
    "DownloadResult",
    "DownloadWorker",
    "MetricsCollector",
    "PerformanceMetrics",
    "ProgressTracker",
]
