"""Tests for CLI argument parsing."""

from __future__ import annotations

from turbofetch.app import build_config, build_parser
from turbofetch.config import AppConfig


def test_build_parser_accepts_url_threads_output() -> None:
    parser = build_parser(AppConfig())
    args = parser.parse_args(
        [
            "--url",
            "https://example.com/file.zip",
            "--threads",
            "8",
            "--output",
            "./downloads/",
            "--no-resume",
            "--debug",
        ]
    )
    assert args.url == "https://example.com/file.zip"
    assert args.threads == 8
    assert str(args.output).replace("\\", "/").endswith("downloads")
    assert args.resume is False
    assert args.debug is True


def test_build_config_maps_resume_and_debug() -> None:
    defaults = AppConfig()
    parser = build_parser(defaults)
    args = parser.parse_args(
        ["--url", "https://example.com/a.bin", "--resume", "--debug"]
    )
    config = build_config(args, defaults)
    assert config.resume is True
    assert config.debug is True
    assert config.num_threads == defaults.num_threads
