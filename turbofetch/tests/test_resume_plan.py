"""Tests for ResumeManager.plan_chunk_download."""

from pathlib import Path

from turbofetch.downloader.chunk import Chunk
from turbofetch.storage.resume_manager import ResumeManager


def test_plan_skips_complete_chunk(tmp_path: Path) -> None:
    chunk = Chunk(index=0, start=0, end=99)
    part_path = tmp_path / "f.part0"
    part_path.write_bytes(b"x" * 100)

    plan = ResumeManager.plan_chunk_download(chunk, part_path, resume=True)
    assert plan.skip is True
    assert plan.resumed_bytes == 100


def test_plan_resume_partial_chunk(tmp_path: Path) -> None:
    chunk = Chunk(index=0, start=0, end=99)
    part_path = tmp_path / "f.part0"
    part_path.write_bytes(b"x" * 40)

    plan = ResumeManager.plan_chunk_download(chunk, part_path, resume=True)
    assert plan.skip is False
    assert plan.start == 40
    assert plan.end == 99
    assert plan.append is True
