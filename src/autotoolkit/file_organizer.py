"""Organize files in a directory into subfolders based on file type.

Rewritten from the original top-level script into testable functions:
all logic that used to run at import time now lives inside organize()
and main(), so the module can be safely imported by tests or other code.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional

from .default_config import DEFAULT_EXTENSION_MAP, SENSITIVE_EXTENSIONS

logger = logging.getLogger(__name__)


def load_configuration(config_path: Optional[str]) -> Dict[str, List[str]]:
    """Load a folder->extensions mapping from JSON, or fall back to defaults."""
    if not config_path or not os.path.exists(config_path):
        if config_path:
            logger.warning("Config file not found at %s; using built-in defaults.", config_path)
        return DEFAULT_EXTENSION_MAP
    try:
        with open(config_path, "r") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON in %s (%s); using built-in defaults.", config_path, e)
        return DEFAULT_EXTENSION_MAP


def is_sensitive_file(filename: str) -> bool:
    return any(filename.lower().endswith(ext) for ext in SENSITIVE_EXTENSIONS)


def check_disk_space(file_path: str, destination_dir: str) -> bool:
    _, _, free = shutil.disk_usage(destination_dir)
    return os.path.getsize(file_path) <= free


def organize(
    target_dir: str,
    extension_map: Dict[str, List[str]],
    dry_run: bool = False,
    interactive: bool = False,
    on_conflict: Optional[callable] = None,
) -> List[dict]:
    """Move files in target_dir into type-based subfolders.

    Returns a list of {"src": ..., "dst": ...} dicts describing every move
    actually performed (empty on a dry run), which is what undo() replays.
    """
    moves = []
    for filename in sorted(os.listdir(target_dir)):
        src_path = os.path.join(target_dir, filename)
        if not os.path.isfile(src_path):
            continue

        ext = os.path.splitext(filename)[1].lower()
        folder_name = next(
            (name for name, exts in extension_map.items() if ext in [e.lower() for e in exts]),
            None,
        )
        if folder_name is None:
            continue

        if is_sensitive_file(filename) and interactive:
            logger.info("Sensitive file skipped by policy: %s", filename)
            continue

        destination_folder = os.path.join(target_dir, folder_name)
        dst_path = os.path.join(destination_folder, filename)

        if os.path.exists(dst_path) and interactive:
            action = on_conflict(filename, dst_path) if on_conflict else "skip"
            if action == "skip":
                continue

        if dry_run:
            print(f"[DRY RUN] Would move '{filename}' -> '{folder_name}/'")
            continue

        os.makedirs(destination_folder, exist_ok=True)
        if not check_disk_space(src_path, destination_folder):
            logger.error("Not enough disk space to move '%s'.", filename)
            continue

        try:
            shutil.move(src_path, dst_path)
            logger.info("Moved from '%s' to '%s'", src_path, dst_path)
            moves.append({"src": src_path, "dst": dst_path})
        except (PermissionError, OSError) as e:
            logger.error("Failed to move '%s': %s", filename, e)

    return moves


def undo_last_operation(logfile: str) -> None:
    """Reverse the most recent set of moves recorded in logfile."""
    if not os.path.exists(logfile):
        print(f"No log file found at {logfile}; nothing to undo.")
        return

    move_operations = []
    with open(logfile, "r") as f:
        for line in reversed(f.readlines()):
            if "Moved from" in line:
                try:
                    parts = line.strip().split("'")
                    src, dst = parts[1], parts[3]
                    move_operations.append((dst, src))
                except IndexError:
                    continue

    for src, dst in move_operations:
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            print(f"Reverted '{src}' -> '{dst}'")
            logger.info("UNDO|%s|%s", src, dst)
        except (OSError, shutil.Error) as e:
            print(f"Failed to revert '{src}': {e}")
            logger.error("UNDO FAILED|%s|%s", src, dst)


def _prompt_conflict(filename: str, dst_path: str) -> str:
    action = input(f"'{dst_path}' already exists. (o)verwrite or (s)kip? [o/s]: ").lower()
    return "overwrite" if action == "o" else "skip"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Organize files into type-based folders.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to organize (default: cwd)")
    parser.add_argument("--config", type=str, help="Path to a JSON extension-mapping file")
    parser.add_argument("--dry-run", action="store_true", help="Preview moves without changing anything")
    parser.add_argument("--interactive", action="store_true", help="Prompt before overwriting existing files")
    parser.add_argument("--undo", action="store_true", help="Undo the last organize operation")
    parser.add_argument("--log-file", default="file_organizer.log", help="Where to write/read the move log")
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    args = build_parser().parse_args(argv)

    logging.basicConfig(
        filename=args.log_file,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s: %(message)s",
    )

    if args.undo:
        undo_last_operation(args.log_file)
        return

    extension_map = load_configuration(args.config)
    moves = organize(
        args.directory,
        extension_map,
        dry_run=args.dry_run,
        interactive=args.interactive,
        on_conflict=_prompt_conflict if args.interactive else None,
    )
    if not args.dry_run:
        print(f"File organization complete. {len(moves)} file(s) moved.")


if __name__ == "__main__":
    main()
