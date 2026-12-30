"""A small CLI for sending ad-hoc HTTP requests and saving the response.

Security note: the original version parsed --data with eval(), which
executes arbitrary Python from user input. This version parses it as
JSON only.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
from datetime import datetime
from typing import Optional

import requests

DEFAULT_TIMEOUT = 30.0

METHODS = {
    "get": requests.get,
    "post": requests.post,
    "put": requests.put,
    "delete": requests.delete,
}


def parse_headers(header_args: Optional[list]) -> Optional[dict]:
    if not header_args:
        return None
    headers = {}
    for h in header_args:
        if ":" not in h:
            raise ValueError(f"Malformed header (expected 'Key: Value'): {h!r}")
        key, value = h.split(":", 1)
        headers[key.strip()] = value.strip()
    return headers


def parse_data(data_arg: Optional[str]) -> Optional[dict]:
    if not data_arg:
        return None
    try:
        return json.loads(data_arg)
    except json.JSONDecodeError as e:
        raise ValueError(f"--data must be valid JSON: {e}") from e


def send_request(url: str, method: str = "get", data: Optional[dict] = None, headers: Optional[dict] = None, timeout: float = DEFAULT_TIMEOUT):
    return METHODS[method](url, json=data, headers=headers, timeout=timeout)


def _unused_filename(prefix: str, extension: str) -> str:
    filename, n = prefix + extension, 1
    while os.path.exists(filename):
        filename, n = f"{prefix}_{n}{extension}", n + 1
    return filename


def save_response(response, filename_prefix: Optional[str] = None) -> str:
    """Save the body: JSON pretty-printed, anything else byte for byte."""
    prefix = filename_prefix or f"response_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    content_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()

    if content_type == "application/json" or content_type.endswith("+json"):
        try:
            body = response.json()
        except ValueError:
            pass  # labelled JSON but empty or malformed: save it as received
        else:
            filename = _unused_filename(prefix, ".json")
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(body, f, indent=2, ensure_ascii=False)
            return filename

    is_text = not content_type or content_type.startswith("text/") or "json" in content_type
    extension = ".txt" if is_text else mimetypes.guess_extension(content_type) or ".bin"
    filename = _unused_filename(prefix, extension)
    with open(filename, "wb") as f:
        f.write(response.content)
    return filename


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Send an HTTP request and save the response.")
    parser.add_argument("url", nargs="?", help="API endpoint URL")
    parser.add_argument("--method", default="get", choices=list(METHODS.keys()), help="HTTP method")
    parser.add_argument("--data", help="JSON request body, e.g. '{\"key\": \"value\"}'")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Seconds to wait for the server (default: 30)")
    parser.add_argument("--header", action="append", help="HTTP header 'Key: Value' (repeatable)")
    return parser


def main(argv=None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)

    if not args.url:
        args.url = input("Enter the API endpoint URL: ")
        args.method = input("Enter the HTTP method (get, post, put, delete): ").lower() or "get"
        data_input = input("Enter JSON data to send, or press enter to skip: ")
        args.data = data_input or None
        header_input = input("Enter headers as 'Key:Value' pairs separated by commas, or press enter to skip: ")
        args.header = header_input.split(",") if header_input else None

    if args.method not in METHODS:
        raise SystemExit(f"Unknown HTTP method '{args.method}'. Use one of: {', '.join(METHODS)}.")
    if args.timeout <= 0:
        raise SystemExit("--timeout must be above 0.")

    try:
        headers = parse_headers(args.header)
        data = parse_data(args.data)
        response = send_request(args.url, method=args.method, data=data, headers=headers, timeout=args.timeout)
    except (ValueError, requests.RequestException) as e:
        raise SystemExit(f"Request failed: {e}")
    print(f"Status Code: {response.status_code}")

    filename = save_response(response)
    print(f"Response saved to {filename}")


if __name__ == "__main__":
    main()
