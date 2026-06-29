"""Tests for HTTPClient with mocked network responses."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from turbofetch.config import AppConfig
from turbofetch.network.http_client import HTTPClient
from turbofetch.utils.exceptions import DownloadError, MetadataError, NetworkError


@pytest.fixture
def config() -> AppConfig:
    return AppConfig(buffer_size=1024)


@pytest.fixture
def client(config: AppConfig) -> HTTPClient:
    http_client = HTTPClient(config)
    yield http_client
    http_client.close()


def _mock_response(
    *,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
    url: str = "https://example.com/file.bin",
    content: bytes = b"",
) -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.headers = headers or {}
    response.url = url
    response.iter_content = MagicMock(return_value=[content] if content else [])
    response.close = MagicMock()
    response.raise_for_status = MagicMock()
    return response


@patch("turbofetch.network.http_client.requests.Session")
def test_fetch_metadata_success(mock_session_cls: MagicMock, config: AppConfig) -> None:
    session = mock_session_cls.return_value
    session.head.return_value = _mock_response(
        headers={
            "Content-Length": "1024",
            "Content-Type": "application/octet-stream",
            "Accept-Ranges": "bytes",
        },
        url="https://example.com/archive.zip",
    )

    http_client = HTTPClient(config)
    metadata = http_client.fetch_metadata("https://example.com/archive.zip")
    http_client.close()

    assert metadata.file_size == 1024
    assert metadata.filename == "archive.zip"
    assert metadata.supports_ranges is True
    assert metadata.content_type == "application/octet-stream"


@patch("turbofetch.network.http_client.requests.Session")
def test_fetch_metadata_network_error(mock_session_cls: MagicMock, config: AppConfig) -> None:
    session = mock_session_cls.return_value
    session.head.side_effect = requests.ConnectionError("timeout")

    http_client = HTTPClient(config)
    with pytest.raises(NetworkError, match="HEAD request failed"):
        http_client.fetch_metadata("https://example.com/file.bin")
    http_client.close()


def test_parse_content_length_invalid() -> None:
    with pytest.raises(MetadataError, match="Invalid Content-Length"):
        HTTPClient._parse_content_length("not-a-number")


def test_parse_content_length_missing_returns_negative_one() -> None:
    assert HTTPClient._parse_content_length(None) == -1


@patch("turbofetch.network.http_client.requests.Session")
def test_stream_range_download(mock_session_cls: MagicMock, config: AppConfig) -> None:
    session = mock_session_cls.return_value
    session.get.return_value = _mock_response(status_code=206, content=b"range-data")

    http_client = HTTPClient(config)
    stream, expected = http_client.stream_range_download("https://example.com/f", 0, 9)
    data = b"".join(stream)
    http_client.close()

    assert expected == 10
    assert data == b"range-data"
    session.get.assert_called_once()
    call_kwargs = session.get.call_args.kwargs
    assert call_kwargs["headers"]["Range"] == "bytes=0-9"


@patch("turbofetch.network.http_client.requests.Session")
def test_stream_download_failure(mock_session_cls: MagicMock, config: AppConfig) -> None:
    session = mock_session_cls.return_value
    session.get.side_effect = requests.HTTPError("404")

    http_client = HTTPClient(config)
    with pytest.raises(DownloadError, match="GET request failed"):
        http_client.stream_download("https://example.com/missing.bin")
    http_client.close()


def test_extract_filename_from_content_disposition() -> None:
    headers = requests.structures.CaseInsensitiveDict(
        {"Content-Disposition": 'attachment; filename="report.pdf"'}
    )
    assert HTTPClient._extract_filename(headers, "https://example.com/x") == "report.pdf"
