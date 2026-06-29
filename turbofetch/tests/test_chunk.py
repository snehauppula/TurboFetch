"""Tests for Chunk model."""

import pytest

from turbofetch.downloader.chunk import Chunk


def test_full_file_chunk() -> None:
    chunk = Chunk.create_full_file(1024)
    assert chunk.index == 0
    assert chunk.start == 0
    assert chunk.end == 1023
    assert chunk.size == 1024


def test_split_file_into_four_chunks() -> None:
    chunks = Chunk.split_file(100, 4)
    assert len(chunks) == 4
    assert sum(chunk.size for chunk in chunks) == 100
    assert chunks[0].start == 0
    assert chunks[-1].end == 99


def test_create_full_file_invalid_size() -> None:
    with pytest.raises(ValueError):
        Chunk.create_full_file(0)
