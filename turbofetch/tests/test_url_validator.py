"""Tests for URLValidator."""

import pytest

from turbofetch.network.url_validator import URLValidator
from turbofetch.utils.exceptions import InvalidURLError


@pytest.fixture
def validator() -> URLValidator:
    return URLValidator()


def test_valid_https_url(validator: URLValidator) -> None:
    url = validator.validate("  https://example.com/file.zip  ")
    assert url == "https://example.com/file.zip"


def test_empty_url_raises(validator: URLValidator) -> None:
    with pytest.raises(InvalidURLError, match="empty"):
        validator.validate("   ")


def test_invalid_scheme_raises(validator: URLValidator) -> None:
    with pytest.raises(InvalidURLError, match="http or https"):
        validator.validate("ftp://example.com/file.bin")
