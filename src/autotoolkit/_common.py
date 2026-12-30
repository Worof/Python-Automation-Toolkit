"""Small helpers shared by the command modules."""

from __future__ import annotations

import json
import os
import sys
from typing import Optional

# Undo logs live inside the folder they describe, so --undo works from anywhere.
ORGANIZE_LOG = ".autotoolkit_organize.json"
RENAME_LOG = ".autotoolkit_rename.json"
LOG_NAMES = frozenset({ORGANIZE_LOG, RENAME_LOG})


def warn(message: str) -> None:
    print(message, file=sys.stderr)


def require_directory(path: str) -> None:
    """Exit with a readable message if path is not an existing directory."""
    if not os.path.isdir(path):
        raise SystemExit(f"Not a directory: {path}")


def write_log(path: str, record: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)


def read_log(path: str) -> Optional[dict]:
    """Return the undo record at path, or None if there isn't one."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        raise SystemExit(f"{path} is not a valid undo log.")
