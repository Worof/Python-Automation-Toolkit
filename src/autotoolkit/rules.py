"""Rules that decide which folder a file belongs in.

A config maps each folder to either a list of extensions, or an object:

    {
      "Archive/Screenshots": {
        "extensions": [".png"],
        "name_contains": ["screenshot"],
        "older_than_days": 7
      },
      "Images": [".png", ".jpg"]
    }

Every condition in an object must hold. The first folder that matches wins.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple, Union

Config = Dict[str, Union[List[str], dict]]


@dataclass(frozen=True)
class Rule:
    folder: str
    extensions: Tuple[str, ...] = ()
    name_contains: Tuple[str, ...] = ()
    older_than_days: Optional[float] = None

    def matches(self, filename: str, age_days: float) -> bool:
        name = filename.lower()
        if self.extensions and os.path.splitext(name)[1] not in self.extensions:
            return False
        if self.name_contains and not any(text in name for text in self.name_contains):
            return False
        return self.older_than_days is None or age_days > self.older_than_days


def parse_config(config: Config) -> List[Rule]:
    """Validate a config and return its rules. Raises ValueError if unusable."""
    if not isinstance(config, dict):
        raise ValueError('expected {"FolderName": [".ext1", ".ext2"], ...}')
    return [_parse_rule(folder, value) for folder, value in config.items()]


def _parse_rule(folder: str, value: Union[List[str], dict]) -> Rule:
    _check_folder(folder)
    if not isinstance(value, dict):
        value = {"extensions": value}
    unknown = set(value) - {"extensions", "name_contains", "older_than_days"}
    if unknown:
        raise ValueError(f"'{folder}' has unknown settings: {', '.join(sorted(unknown))}")

    extensions = _texts(folder, "extensions", value.get("extensions", []))
    names = _texts(folder, "name_contains", value.get("name_contains", []))
    days = value.get("older_than_days")
    if days is not None and (isinstance(days, bool) or not isinstance(days, (int, float)) or days < 0):
        raise ValueError(f"'{folder}': older_than_days must be a number, 0 or more")
    if not extensions and not names and days is None:
        raise ValueError(f"'{folder}' has no conditions, so it would match every file")
    return Rule(folder, tuple(e if e.startswith(".") else f".{e}" for e in extensions), names, days)


def _texts(folder: str, key: str, value: object) -> Tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(text, str) and text.strip() for text in value):
        raise ValueError(f"'{folder}': {key} must be a list of text values")
    return tuple(text.strip().lower() for text in value)


def _check_folder(folder: str) -> None:
    """Folders must stay inside the directory being organized."""
    parts = re.split(r"[/\\]", folder)
    if any(part.strip() in ("", ".", "..") for part in parts) or re.search(r'[<>:"|?*]', folder):
        raise ValueError(f"'{folder}' is not a valid folder name")


def find_folder(rules: Sequence[Rule], path: str) -> Optional[str]:
    """Return the folder of the first rule that matches the file, if any."""
    filename = os.path.basename(path)
    age = age_in_days(path)
    return next((rule.folder for rule in rules if rule.matches(filename, age)), None)


def age_in_days(path: str) -> float:
    """Days since the file was last modified."""
    return (time.time() - os.stat(path).st_mtime) / 86400


def read_config_file(config_path: str) -> Config:
    """Read and validate a JSON config, raising ValueError/OSError if unusable."""
    with open(config_path, "r", encoding="utf-8-sig") as f:
        config = json.load(f)
    parse_config(config)
    return config
