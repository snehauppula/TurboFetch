"""Tests for ResumeManager."""

from pathlib import Path

from turbofetch.downloader.chunk import Chunk
from turbofetch.storage.resume_manager import ResumeManager


def test_remaining_range_for_partial_part(tmp_path: Path) -> None:
    chunk = Chunk(index=0, start=0, end=99)
    part_path = tmp_path / "file.part0"
    part_path.write_bytes(b"x" * 40)

    resume = ResumeManager()
    assert resume.get_completed_bytes(part_path) == 40
    assert resume.remaining_range(chunk, part_path) == (40, 99)
    assert not resume.is_chunk_complete(chunk, part_path)


def test_complete_chunk_detected(tmp_path: Path) -> None:
    chunk = Chunk(index=0, start=0, end=99)
    part_path = tmp_path / "file.part0"
    part_path.write_bytes(b"x" * 100)

    resume = ResumeManager()
    assert resume.is_chunk_complete(chunk, part_path)
    assert resume.remaining_range(chunk, part_path) is None


def test_count_resumed_bytes(tmp_path: Path) -> None:
    chunks = Chunk.split_file(200, 2)
    paths = [tmp_path / f"file.part{chunk.index}" for chunk in chunks]
    paths[0].write_bytes(b"a" * 100)
    paths[1].write_bytes(b"b" * 50)

    assert ResumeManager.count_resumed_bytes(chunks, paths) == 150
