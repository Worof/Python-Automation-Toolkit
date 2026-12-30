import json
from types import SimpleNamespace

import pytest

from autotoolkit.cli import main
from autotoolkit.commands import api_client
from autotoolkit.commands.api_client import parse_data, parse_headers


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


def response(content_type, content):
    return SimpleNamespace(
        headers={"Content-Type": content_type}, content=content, text=content.decode("latin-1"), json=lambda: json.loads(content)
    )


@pytest.mark.parametrize(
    "content_type, content, extension",
    [("image/png", b"\x89PNG\r\n\x00\xff", ".png"), ("application/json", b"", ".txt"), ("text/plain", b"a\r\nb", ".txt")],
)
def test_api_saves_body_byte_for_byte(tmp_path, content_type, content, extension):
    saved = api_client.save_response(response(content_type, content), str(tmp_path / "r"))
    assert saved.endswith(extension)
    with open(saved, "rb") as f:
        assert f.read() == content


def test_api_keeps_arabic_readable_and_does_not_overwrite(tmp_path):
    reply = response("application/problem+json; charset=utf-8", '{"k": "قهوة"}'.encode())
    first = api_client.save_response(reply, str(tmp_path / "r"))
    second = api_client.save_response(reply, str(tmp_path / "r"))
    assert first != second
    with open(first, encoding="utf-8") as f:
        assert "قهوة" in f.read()


def test_api_uses_a_timeout(monkeypatch):
    seen = {}
    monkeypatch.setitem(api_client.METHODS, "get", lambda url, **kwargs: seen.update(kwargs))
    api_client.send_request("http://x")
    assert seen["timeout"] > 0


@pytest.mark.parametrize("args", [["notaurl"], ["http://x", "--header", "bad"], ["http://x", "--data", "{"]])
def test_api_bad_input_is_a_clean_error(args):
    with pytest.raises(SystemExit, match="Request failed"):
        main(["api"] + args)
