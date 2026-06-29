"""Comprehensive tests for the Chunk byte-range calculator."""

from __future__ import annotations

import pytest

from turbofetch.downloader.chunk import Chunk


def test_split_one_gb_into_four_equal_ranges() -> None:
    """Example from spec: 1 GB file split into four ~250 MB chunks."""
    one_gb = 1024 * 1024 * 1024
    chunks = Chunk.split_file(one_gb, 4)

    assert len(chunks) == 4
    assert chunks[0].start == 0
    assert chunks[-1].end == one_gb - 1
    assert sum(chunk.size for chunk in chunks) == one_gb


def test_split_covers_every_byte_without_gaps() -> None:
    chunks = Chunk.split_file(1000, 7)
    assert chunks[0].start == 0
    for left, right in zip(chunks, chunks[1:], strict=False):
        assert left.end + 1 == right.start
    assert chunks[-1].end == 999


def test_split_more_chunks_than_bytes() -> None:
    chunks = Chunk.split_file(3, 10)
    assert len(chunks) == 3
    assert sum(chunk.size for chunk in chunks) == 3


def test_create_full_file_span() -> None:
    chunk = Chunk.create_full_file(512)
    assert chunk.start == 0
    assert chunk.end == 511
    assert chunk.size == 512


@pytest.mark.parametrize("file_size,num_chunks", [(0, 4), (100, 0)])
def test_split_invalid_arguments(file_size: int, num_chunks: int) -> None:
    with pytest.raises(ValueError):
        Chunk.split_file(file_size, num_chunks)
