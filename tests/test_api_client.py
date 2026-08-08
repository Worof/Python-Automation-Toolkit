import pytest

from autotoolkit.api_client import parse_data, parse_headers


def test_parse_headers_splits_key_value():
    headers = parse_headers(["Authorization: Bearer abc", "X-Custom: 1"])
    assert headers == {"Authorization": "Bearer abc", "X-Custom": "1"}


def test_parse_headers_none_when_empty():
    assert parse_headers(None) is None
    assert parse_headers([]) is None


def test_parse_headers_rejects_malformed_entry():
    with pytest.raises(ValueError):
        parse_headers(["not-a-header"])


def test_parse_data_accepts_valid_json():
    assert parse_data('{"key": "value"}') == {"key": "value"}


def test_parse_data_rejects_invalid_json():
    # Critically, this must NOT execute arbitrary code (old version used eval()).
    with pytest.raises(ValueError):
        parse_data("__import__('os').system('echo pwned')")
