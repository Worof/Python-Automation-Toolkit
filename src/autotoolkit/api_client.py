"""A small CLI for sending ad-hoc HTTP requests and saving the response.

Security note: the original version parsed --data with eval(), which
executes arbitrary Python from user input. This version parses it as
JSON only.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from typing import Optional

import requests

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


def send_request(url: str, method: str = "get", data: Optional[dict] = None, headers: Optional[dict] = None):
    return METHODS[method](url, json=data, headers=headers)


def save_response(response, filename_prefix: Optional[str] = None) -> str:
    prefix = filename_prefix or f"response_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    if "application/json" in response.headers.get("Content-Type", ""):
        filename = prefix + ".json"
        with open(filename, "w") as f:
            json.dump(response.json(), f, indent=2)
    else:
        filename = prefix + ".txt"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(response.text)
    return filename


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Send an HTTP request and save the response.")
    parser.add_argument("url", nargs="?", help="API endpoint URL")
    parser.add_argument("--method", default="get", choices=list(METHODS.keys()), help="HTTP method")
    parser.add_argument("--data", help="JSON request body, e.g. '{\"key\": \"value\"}'")
    parser.add_argument("--header", action="append", help="HTTP header 'Key: Value' (repeatable)")
    return parser


def main(argv=None) -> None:
    args = build_parser().parse_args(argv)

    if not args.url:
        args.url = input("Enter the API endpoint URL: ")
        args.method = input("Enter the HTTP method (get, post, put, delete): ").lower() or "get"
        data_input = input("Enter JSON data to send, or press enter to skip: ")
        args.data = data_input or None
        header_input = input("Enter headers as 'Key:Value' pairs separated by commas, or press enter to skip: ")
        args.header = header_input.split(",") if header_input else None

    headers = parse_headers(args.header)
    data = parse_data(args.data)

    response = send_request(args.url, method=args.method, data=data, headers=headers)
    print(f"Status Code: {response.status_code}")

    filename = save_response(response)
    print(f"Response saved to {filename}")


if __name__ == "__main__":
    main()
