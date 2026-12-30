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
from typing import Callable, Dict, List, Optional

from .._common import (
    LOG_NAMES,
    ORGANIZE_LOG,
    read_log,
    require_directory,
    warn,
    write_log,
)
from ..default_config import DEFAULT_EXTENSION_MAP, SENSITIVE_EXTENSIONS

logger = logging.getLogger(__name__)


def read_config_file(config_path: str) -> Dict[str, List[str]]:
    """Read a folder->extensions mapping, raising ValueError/OSError if unusable."""
    with open(config_path, "r", encoding="utf-8-sig") as f:
        config = json.load(f)
    if not isinstance(config, dict) or not all(
        isinstance(exts, list) and all(isinstance(e, str) for e in exts) for exts in config.values()
    ):
        raise ValueError('expected {"FolderName": [".ext1", ".ext2"], ...}')
    return config


def load_configuration(config_path: Optional[str]) -> Dict[str, List[str]]:
    """Load a folder->extensions mapping from JSON, or fall back to defaults.

    The CLI uses read_config_file() instead, so that a mistyped --config stops
    the run rather than sorting files by rules the user didn't ask for.
    """
    if not config_path:
        return DEFAULT_EXTENSION_MAP
    try:
        return read_config_file(config_path)
    except (OSError, ValueError) as e:
        logger.warning("Can't use config %s (%s); using built-in defaults.", config_path, e)
        return DEFAULT_EXTENSION_MAP


def is_sensitive_file(filename: str) -> bool:
    return any(filename.lower().endswith(ext) for ext in SENSITIVE_EXTENSIONS)


def check_disk_space(file_path: str, destination_dir: str) -> bool:
    """True if file_path fits. A move within one filesystem needs no extra space."""
    if os.stat(file_path).st_dev == os.stat(destination_dir).st_dev:
        return True
    return os.path.getsize(file_path) <= shutil.disk_usage(destination_dir).free


def organize(
    target_dir: str,
    extension_map: Dict[str, List[str]],
    dry_run: bool = False,
    interactive: bool = False,
    on_conflict: Optional[Callable[[str, str], str]] = None,
    on_sensitive: Optional[Callable[[str], bool]] = None,
    log_file: Optional[str] = None,
) -> List[dict]:
    """Move files in target_dir into type-based subfolders.

    Existing files are never overwritten unless interactive is set and
    on_conflict returns "overwrite". Sensitive files are left alone unless
    interactive is set and on_sensitive returns True.

    Returns a list of {"src": ..., "dst": ...} dicts describing every move
    actually performed (empty on a dry run). If log_file is given they are
    also saved there, which is what undo_last_operation() replays.
    """
    target_dir = os.path.abspath(target_dir)
    folder_by_ext: Dict[str, str] = {}
    for name, exts in extension_map.items():
        for e in exts:
            folder_by_ext.setdefault(e.lower(), name)

    moves: List[dict] = []
    try:
        for filename in sorted(os.listdir(target_dir)):
            src_path = os.path.join(target_dir, filename)
            if filename in LOG_NAMES or not os.path.isfile(src_path):
                continue
            if log_file and os.path.abspath(log_file) == src_path:
                continue

            folder_name = folder_by_ext.get(os.path.splitext(filename)[1].lower())
            if folder_name is None:
                continue

            if is_sensitive_file(filename) and not (interactive and on_sensitive and on_sensitive(filename)):
                warn(f"Skipping '{filename}': looks sensitive (use --interactive to move it).")
                continue

            destination_folder = os.path.join(target_dir, folder_name)
            dst_path = os.path.join(destination_folder, filename)

            if os.path.lexists(dst_path):
                action = on_conflict(filename, dst_path) if interactive and on_conflict else "skip"
                if action != "overwrite" or os.path.isdir(dst_path):
                    warn(f"Skipping '{filename}': already exists in '{folder_name}/'.")
                    continue

            if dry_run:
                print(f"[DRY RUN] Would move '{filename}' -> '{folder_name}/'")
                continue

            try:
                os.makedirs(destination_folder, exist_ok=True)
                if not check_disk_space(src_path, destination_folder):
                    warn(f"Not enough disk space to move '{filename}'.")
                    continue
                shutil.move(src_path, dst_path)
            except OSError as e:
                warn(f"Failed to move '{filename}': {e}")
                continue
            logger.info("Moved %r to %r", src_path, dst_path)
            moves.append({"src": src_path, "dst": dst_path})
    finally:
        # Saved even if the run is interrupted, so what did move can be undone.
        if log_file and moves:
            write_log(log_file, {"moves": moves})

    return moves


def undo_last_operation(logfile: str) -> None:
    """Reverse the most recent organize run, as recorded in logfile."""
    record = read_log(logfile)
    if record is None:
        print(f"No log file found at {logfile}; nothing to undo.")
        return
    if not isinstance(record, dict) or "moves" not in record:
        raise SystemExit(f"{logfile} is not an organize log.")

    remaining = []
    for move in reversed(record["moves"]):
        src, dst = move["src"], move["dst"]
        try:
            if os.path.lexists(src):
                raise FileExistsError(f"'{src}' already exists")
            os.makedirs(os.path.dirname(src), exist_ok=True)
            shutil.move(dst, src)
            print(f"Reverted '{dst}' -> '{src}'")
        except OSError as e:
            warn(f"Failed to revert '{dst}': {e}")
            remaining.insert(0, move)

    # Keep only what still needs reverting, so undo can be retried but not repeated.
    if remaining:
        write_log(logfile, {"moves": remaining})
    else:
        os.remove(logfile)


def _prompt_conflict(filename: str, dst_path: str) -> str:
    action = input(f"'{dst_path}' already exists. (o)verwrite (can't be undone) or (s)kip? [o/s]: ")
    return "overwrite" if action.strip().lower() == "o" else "skip"


def _prompt_sensitive(filename: str) -> bool:
    return input(f"'{filename}' looks sensitive. Move it anyway? [y/N]: ").strip().lower() == "y"


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Organize files into type-based folders.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to organize (default: cwd)")
    parser.add_argument("--config", type=str, help="Path to a JSON extension-mapping file")
    parser.add_argument("--dry-run", action="store_true", help="Preview moves without changing anything")
    parser.add_argument("--interactive", action="store_true", help="Ask about existing and sensitive files instead of skipping them")
    parser.add_argument("--undo", action="store_true", help="Undo the last organize operation")
    parser.add_argument("--log-file", help=f"Where to write/read the undo log (default: {ORGANIZE_LOG} in the directory)")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)

    require_directory(args.directory)
    log_file = args.log_file or os.path.join(args.directory, ORGANIZE_LOG)

    if args.undo:
        undo_last_operation(log_file)
        return

    try:
        extension_map = read_config_file(args.config) if args.config else DEFAULT_EXTENSION_MAP
    except (OSError, ValueError) as e:
        raise SystemExit(f"Can't use config {args.config}: {e}")

    moves = organize(
        args.directory,
        extension_map,
        dry_run=args.dry_run,
        interactive=args.interactive,
        on_conflict=_prompt_conflict,
        on_sensitive=_prompt_sensitive,
        log_file=log_file,
    )
    if not args.dry_run:
        print(f"File organization complete. {len(moves)} file(s) moved.")


if __name__ == "__main__":
    main()
