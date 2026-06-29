"""Tests for MetricsCollector."""

from turbofetch.downloader.metrics import MetricsCollector


def test_metrics_collector_basic() -> None:
    collector = MetricsCollector(num_threads=4, sample_interval=0.01)
    collector.worker_started(0)
    collector.record_bytes(1024)
    collector.record_bytes(1024)
    collector.worker_finished(0)

    metrics = collector.finish(2048)
    assert metrics.total_bytes == 2048
    assert metrics.elapsed_seconds >= 0
    assert metrics.average_speed_bps >= 0
    assert 0 <= metrics.thread_utilization <= 1.0


def test_format_speed() -> None:
    assert "MiB/s" in MetricsCollector.format_speed(2 * 1024 * 1024)
    assert "KiB/s" in MetricsCollector.format_speed(2048)
