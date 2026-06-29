"""URL validation."""

from urllib.parse import urlparse

from turbofetch.utils.exceptions import InvalidURLError


class URLValidator:
    """Validates and normalizes download URLs."""

    _ALLOWED_SCHEMES = frozenset({"http", "https"})

    def validate(self, url: str) -> str:
        """
        Validate a download URL.

        Args:
            url: Raw URL string from user input.

        Returns:
            Normalized URL string.

        Raises:
            InvalidURLError: If the URL is empty or malformed.
        """
        if not url or not url.strip():
            raise InvalidURLError("URL must not be empty")

        normalized = url.strip()
        parsed = urlparse(normalized)

        if parsed.scheme not in self._ALLOWED_SCHEMES:
            raise InvalidURLError("URL must use http or https scheme")

        if not parsed.netloc:
            raise InvalidURLError("URL must include a valid host")

        return normalized
