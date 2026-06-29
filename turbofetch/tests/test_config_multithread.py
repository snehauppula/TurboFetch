"""Tests for multi-threading configuration."""

import pytest

from turbofetch.config import AppConfig


def test_num_threads_default() -> None:
    config = AppConfig()
    assert config.num_threads == 4


def test_invalid_num_threads_raises() -> None:
    with pytest.raises(ValueError, match="num_threads"):
        AppConfig(num_threads=0)
