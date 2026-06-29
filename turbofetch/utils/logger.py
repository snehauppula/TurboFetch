"""Logging utilities with rotation and DEBUG support."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TextIO

from turbofetch.config import AppConfig


class Logger:
    """
    Centralized logger wrapper for TurboFetch.

    Supports console output, optional rotating log files, and DEBUG mode.
    """

    _LOGGER_NAME = "turbofetch"
    _FORMATTER = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    def __init__(
        self,
        level: int = logging.INFO,
        log_file: str | Path | None = None,
        stream: TextIO = sys.stderr,
        *,
        max_bytes: int = 5 * 1024 * 1024,
        backup_count: int = 3,
    ) -> None:
        self._logger = logging.getLogger(self._LOGGER_NAME)
        self._logger.handlers.clear()
        self._logger.setLevel(level)
        self._logger.propagate = False

        console_handler = logging.StreamHandler(stream)
        console_handler.setFormatter(self._FORMATTER)
        console_handler.setLevel(level)
        self._logger.addHandler(console_handler)

        if log_file is not None:
            file_handler = RotatingFileHandler(
                log_file,
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8",
            )
            file_handler.setFormatter(self._FORMATTER)
            file_handler.setLevel(level)
            self._logger.addHandler(file_handler)

    @classmethod
    def from_config(cls, config: AppConfig, *, stream: TextIO = sys.stderr) -> Logger:
        """Create a logger configured from ``AppConfig``."""
        level = logging.DEBUG if config.debug else logging.INFO
        log_file = str(config.log_file) if config.log_file else None
        return cls(
            level=level,
            log_file=log_file,
            stream=stream,
            max_bytes=config.log_max_bytes,
            backup_count=config.log_backup_count,
        )

    def debug(self, message: str, *args: object) -> None:
        self._logger.debug(message, *args)

    def info(self, message: str, *args: object) -> None:
        self._logger.info(message, *args)

    def warning(self, message: str, *args: object) -> None:
        self._logger.warning(message, *args)

    def error(self, message: str, *args: object) -> None:
        self._logger.error(message, *args)

    def exception(self, message: str, *args: object) -> None:
        self._logger.exception(message, *args)
