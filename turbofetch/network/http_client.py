"""HTTP client for metadata probing and file downloads."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import unquote, urlparse

import requests
from requests.exceptions import RequestException

from turbofetch.config import AppConfig
from turbofetch.utils.exceptions import DownloadError, MetadataError, NetworkError, ServerUnavailableError


@dataclass(frozen=True)
class FileMetadata:
    """
    Metadata retrieved from a HEAD request.

    Attributes:
        url: Final URL after redirects.
        file_size: Total file size in bytes (-1 if unknown).
        filename: Suggested output filename.
        content_type: MIME type reported by the server.
        supports_ranges: Whether the server advertises byte-range support.
    """

    url: str
    file_size: int
    filename: str
    content_type: str | None
    supports_ranges: bool


class HTTPClient:
    """
    Handles HTTP HEAD and streaming GET requests.

    Responsible solely for network I/O; file persistence is delegated
    to the storage layer.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": config.user_agent})

    def close(self) -> None:
        """Release underlying HTTP session resources."""
        self._session.close()

    def fetch_metadata(self, url: str) -> FileMetadata:
        """
        Send a HEAD request and extract file metadata from response headers.

        Args:
            url: Validated download URL.

        Returns:
            Parsed FileMetadata instance.

        Raises:
            NetworkError: On HTTP or connection failure.
            MetadataError: When required headers cannot be parsed.
        """
        try:
            response = self._session.head(
                url,
                allow_redirects=True,
                timeout=self._config.request_timeout,
            )
            response.raise_for_status()
        except RequestException as exc:
            raise NetworkError(f"HEAD request failed for {url}: {exc}") from exc

        headers = response.headers
        file_size = self._parse_content_length(headers.get("Content-Length"))

        return FileMetadata(
            url=response.url,
            file_size=file_size,
            filename=self._extract_filename(headers, response.url),
            content_type=headers.get("Content-Type"),
            supports_ranges=self._supports_byte_ranges(headers),
        )

    def _get(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        allow_status: tuple[int, ...] = (200,),
    ) -> requests.Response:
        """Execute a streaming GET and map common HTTP failures."""
        try:
            response = self._session.get(
                url,
                headers=headers,
                stream=True,
                timeout=self._config.request_timeout,
            )
        except RequestException as exc:
            raise DownloadError(f"GET request failed for {url}: {exc}") from exc

        if response.status_code in (502, 503, 504):
            response.close()
            raise ServerUnavailableError(
                f"Server unavailable (HTTP {response.status_code}) for {url}"
            )

        if response.status_code not in allow_status:
            try:
                response.raise_for_status()
            except RequestException as exc:
                raise DownloadError(f"GET request failed for {url}: {exc}") from exc

        return response

    def _iter_response_bytes(
        self,
        response: requests.Response,
        *,
        context: str,
    ) -> Iterator[bytes]:
        """Yield response body chunks and translate stream errors."""
        try:
            for chunk in response.iter_content(chunk_size=self._config.buffer_size):
                if chunk:
                    yield chunk
        except RequestException as exc:
            raise DownloadError(f"Stream interrupted for {context}: {exc}") from exc
        finally:
            response.close()

    def stream_download(self, url: str) -> tuple[Iterator[bytes], int | None]:
        """
        Open a streaming GET connection for the full resource.

        Args:
            url: URL to download (typically the redirect-resolved URL).

        Returns:
            Tuple of (byte iterator, Content-Length or None).

        Raises:
            DownloadError: On HTTP or connection failure.
        """
        try:
            response = self._get(url, allow_status=(200,))
        except DownloadError:
            raise

        content_length = response.headers.get("Content-Length")
        total: int | None = None
        if content_length is not None:
            try:
                total = int(content_length)
            except ValueError as exc:
                response.close()
                raise MetadataError(f"Invalid Content-Length header: {content_length!r}") from exc

        return self._iter_response_bytes(response, context=url), total

    def stream_range_download(
        self,
        url: str,
        start: int,
        end: int,
    ) -> tuple[Iterator[bytes], int]:
        """
        Open a streaming GET connection for an inclusive byte range.

        Args:
            url: URL to download.
            start: Inclusive start byte offset.
            end: Inclusive end byte offset.

        Returns:
            Tuple of (byte iterator, expected range length in bytes).

        Raises:
            DownloadError: On HTTP or connection failure.
        """
        headers = {"Range": f"bytes={start}-{end}"}
        context = f"{url} [{start}-{end}]"
        response = self._get(url, headers=headers, allow_status=(200, 206))
        expected_size = end - start + 1
        return self._iter_response_bytes(response, context=context), expected_size

    @staticmethod
    def _parse_content_length(value: str | None) -> int:
        if value is None:
            return -1
        try:
            size = int(value)
        except ValueError as exc:
            raise MetadataError(f"Invalid Content-Length header: {value!r}") from exc
        if size < 0:
            raise MetadataError("Content-Length must be non-negative")
        return size

    @staticmethod
    def _supports_byte_ranges(headers: requests.structures.CaseInsensitiveDict) -> bool:
        accept_ranges = headers.get("Accept-Ranges", "").lower()
        if accept_ranges == "bytes":
            return True
        content_range = headers.get("Content-Range", "")
        return content_range.lower().startswith("bytes")

    @staticmethod
    def _extract_filename(headers: requests.structures.CaseInsensitiveDict, url: str) -> str:
        content_disposition = headers.get("Content-Disposition", "")
        if content_disposition:
            match = re.search(
                r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?',
                content_disposition,
                re.IGNORECASE,
            )
            if match:
                return unquote(match.group(1).strip())

        path = urlparse(url).path
        if path and "/" in path:
            name = unquote(path.rsplit("/", 1)[-1])
            if name:
                return name

        return "download.bin"
