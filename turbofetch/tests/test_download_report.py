"""Tests for DownloadReport."""

from pathlib import Path

from turbofetch.downloader.download_report import DownloadReport


def test_download_report_text_format() -> None:
    report = DownloadReport.from_result(
        filename="test.bin",
        output_path=Path("downloads/test.bin"),
        file_size=1_048_576,
        time_taken_seconds=5.5,
        thread_count=4,
        total_retries=2,
        average_speed_bps=200_000,
        peak_speed_bps=400_000,
        used_multithreading=True,
        resumed=False,
    )
    text = report.format_text()
    assert "test.bin" in text
    assert "completed" in text
    assert "Total Retries : 2" in text
    assert "Thread Count  : 4" in text


def test_download_report_json_format() -> None:
    report = DownloadReport.from_result(
        filename="a.dat",
        output_path=Path("a.dat"),
        file_size=100,
        time_taken_seconds=1.0,
        thread_count=1,
        total_retries=0,
    )
    payload = report.format_json()
    assert '"filename": "a.dat"' in payload
    assert '"status": "completed"' in payload
