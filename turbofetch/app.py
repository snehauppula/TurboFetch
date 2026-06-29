#!/usr/bin/env python3
"""TurboFetch CLI application entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from turbofetch.config import AppConfig
from turbofetch.downloader.download_manager import DownloadManager
from turbofetch.utils.exceptions import (
    DiskFullError,
    DownloadCancelledError,
    PermissionDeniedError,
    ServerUnavailableError,
    TurboFetchError,
)
from turbofetch.utils.logger import Logger


def build_parser(defaults: AppConfig) -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="turbofetch",
        description="TurboFetch – production-ready multi-threaded file downloader",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog="Example: python app.py --url https://example.com/file.zip --threads 4 --output ./downloads/",
    )
    parser.add_argument("--url", required=True, help="HTTP or HTTPS URL of the file to download")
    parser.add_argument("-o", "--output", type=Path, help="Output file path or directory")
    parser.add_argument(
        "-d",
        "--output-dir",
        type=Path,
        default=defaults.output_directory,
        help="Default output directory when --output is omitted",
    )
    parser.add_argument(
        "-t",
        "--threads",
        type=int,
        default=defaults.num_threads,
        help="Number of parallel download threads (use 1 for single connection)",
    )
    parser.add_argument(
        "--resume",
        action=argparse.BooleanOptionalAction,
        default=defaults.resume,
        help="Resume partial downloads from existing .part files",
    )
    parser.add_argument("--connect-timeout", type=float, default=defaults.connect_timeout)
    parser.add_argument("--read-timeout", type=float, default=defaults.read_timeout)
    parser.add_argument("--buffer-size", type=int, default=defaults.buffer_size)
    parser.add_argument("--retries", type=int, default=defaults.max_retries)
    parser.add_argument("--retry-backoff", type=float, default=defaults.retry_backoff_seconds)
    parser.add_argument("--no-thread-progress", action="store_true")
    parser.add_argument("--debug", action="store_true", help="Enable DEBUG logging")
    parser.add_argument("--log-file", type=Path, help="Write rotating logs to this file")
    parser.add_argument("--report-json", type=Path, help="Save download report as JSON")
    return parser


def build_config(args: argparse.Namespace, defaults: AppConfig) -> AppConfig:
    """Construct ``AppConfig`` from parsed CLI arguments."""
    return AppConfig(
        connect_timeout=args.connect_timeout,
        read_timeout=args.read_timeout,
        buffer_size=args.buffer_size,
        output_directory=args.output_dir,
        num_threads=args.threads,
        max_retries=args.retries,
        retry_backoff_seconds=args.retry_backoff,
        resume=args.resume,
        enable_thread_progress=not args.no_thread_progress,
        debug=args.debug,
        log_file=args.log_file,
        log_max_bytes=defaults.log_max_bytes,
        log_backup_count=defaults.log_backup_count,
    )


def exit_code_for_error(exc: TurboFetchError) -> int:
    """Map exception types to meaningful process exit codes."""
    if isinstance(exc, DownloadCancelledError):
        return 130
    if isinstance(exc, DiskFullError):
        return 2
    if isinstance(exc, PermissionDeniedError):
        return 3
    if isinstance(exc, ServerUnavailableError):
        return 4
    return 1


def main(argv: list[str] | None = None) -> int:
    """Run the TurboFetch CLI."""
    defaults = AppConfig()
    parser = build_parser(defaults)
    args = parser.parse_args(argv)

    config = build_config(args, defaults)
    logger = Logger.from_config(config)
    manager = DownloadManager(config=config, logger=logger)

    try:
        result = manager.download(args.url, args.output)
    except TurboFetchError as exc:
        logger.error("%s", exc)
        return exit_code_for_error(exc)

    if result.report is not None:
        print(result.report.format_text())
        if args.report_json is not None:
            args.report_json.write_text(result.report.format_json(), encoding="utf-8")
            print(f"Report saved to {args.report_json}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
