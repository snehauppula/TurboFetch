"""Tests for AppConfig."""

import pytest

from turbofetch.config import AppConfig


def test_default_config_values() -> None:
    config = AppConfig()
    assert config.connect_timeout == 10.0
    assert config.read_timeout == 30.0
    assert config.buffer_size == 8192
    assert config.request_timeout == (10.0, 30.0)


def test_invalid_buffer_size_raises() -> None:
    with pytest.raises(ValueError, match="buffer_size"):
        AppConfig(buffer_size=512)
