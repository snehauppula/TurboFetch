"""Tests for thread-safe ProgressTracker."""

import threading

from turbofetch.config import AppConfig
from turbofetch.downloader.chunk import Chunk
from turbofetch.downloader.progress_tracker import ProgressTracker, ThreadStatus


def test_concurrent_progress_updates() -> None:
    chunks = Chunk.split_file(1000, 5)
    config = AppConfig(enable_thread_progress=False)
    tracker = ProgressTracker(1000, chunks, config, description="test")
    try:

        def worker(chunk_index: int) -> None:
            for _ in range(10):
                tracker.report(chunk_index, 10)

        threads = [
            threading.Thread(target=worker, args=(chunk.index,))
            for chunk in chunks
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert tracker.downloaded_bytes == 500
    finally:
        tracker.close()


def test_set_initial_for_resume() -> None:
    chunks = [Chunk.create_full_file(100)]
    config = AppConfig(enable_thread_progress=False)
    tracker = ProgressTracker(100, chunks, config, description="test")
    try:
        tracker.set_initial(0, 40)
        tracker.report(0, 60)
        assert tracker.downloaded_bytes == 100
        assert tracker.get_thread_status(0) == ThreadStatus.ACTIVE
    finally:
        tracker.close()


def test_thread_status_updates() -> None:
    chunks = Chunk.split_file(100, 2)
    config = AppConfig(enable_thread_progress=False)
    tracker = ProgressTracker(100, chunks, config, description="test")
    try:
        tracker.set_thread_status(0, ThreadStatus.ACTIVE)
        tracker.report(0, 50)
        tracker.set_thread_status(0, ThreadStatus.COMPLETE)
        assert tracker.get_thread_status(0) == ThreadStatus.COMPLETE
    finally:
        tracker.close()
