"""Tests for Logger with rotation support."""

from __future__ import annotations

import logging
from pathlib import Path

from turbofetch.config import AppConfig
from turbofetch.utils.logger import Logger


def test_logger_from_config_debug_mode() -> None:
    config = AppConfig(debug=True)
    logger = Logger.from_config(config)
    logger.debug("debug message")
    turbofetch_logger = logging.getLogger("turbofetch")
    assert turbofetch_logger.level == logging.DEBUG


def test_logger_writes_rotating_file(tmp_path: Path) -> None:
    log_path = tmp_path / "turbofetch.log"
    config = AppConfig(log_file=log_path, log_max_bytes=1024, log_backup_count=2)
    logger = Logger.from_config(config)
    logger.info("test log entry")

    assert log_path.exists()
    assert "test log entry" in log_path.read_text(encoding="utf-8")
