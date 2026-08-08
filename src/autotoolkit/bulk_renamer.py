"""Pattern-based batch file renaming with dry-run and undo support."""

from __future__ import annotations

import argparse
import json
import os
import re
from typing import List, Optional, Tuple


def plan_renames(
    directory: str,
    pattern: Optional[str] = None,
    replacement: str = "",
    prefix: str = "",
    suffix: str = "",
    sequence_start: Optional[int] = None,
    sequence_digits: int = 3,
) -> List[Tuple[str, str]]:
    """Compute (old_name, new_name) pairs without touching the filesystem."""
    filenames = sorted(f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f)))
    plan = []
    counter = sequence_start if sequence_start is not None else None

    for filename in filenames:
        name, ext = os.path.splitext(filename)

        new_name = name
        if pattern is not None:
            new_name = re.sub(pattern, replacement, new_name)

        if counter is not None:
            new_name = f"{new_name}_{str(counter).zfill(sequence_digits)}"
            counter += 1

        new_name = f"{prefix}{new_name}{suffix}{ext}"

        if new_name != filename:
            plan.append((filename, new_name))

    return plan


def apply_renames(directory: str, plan: List[Tuple[str, str]], dry_run: bool = False, log_file: Optional[str] = None) -> List[Tuple[str, str]]:
    """Execute a rename plan. Returns the list of renames actually performed."""
    performed = []
    for old_name, new_name in plan:
        old_path = os.path.join(directory, old_name)
        new_path = os.path.join(directory, new_name)
        if os.path.exists(new_path):
            print(f"Skipping '{old_name}': target '{new_name}' already exists.")
            continue
        if dry_run:
            print(f"[DRY RUN] '{old_name}' -> '{new_name}'")
            continue
        os.rename(old_path, new_path)
        print(f"'{old_name}' -> '{new_name}'")
        performed.append((old_name, new_name))

    if log_file and performed:
        with open(log_file, "w") as f:
            json.dump({"directory": os.path.abspath(directory), "renames": performed}, f, indent=2)

    return performed


def undo_renames(log_file: str) -> None:
    if not os.path.exists(log_file):
        print(f"No log file found at {log_file}; nothing to undo.")
        return
    with open(log_file, "r") as f:
        record = json.load(f)

    directory = record["directory"]
    for old_name, new_name in reversed(record["renames"]):
        current_path = os.path.join(directory, new_name)
        original_path = os.path.join(directory, old_name)
        if os.path.exists(current_path):
            os.rename(current_path, original_path)
            print(f"Reverted '{new_name}' -> '{old_name}'")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Batch-rename files using a regex pattern, affixes, or sequencing.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory containing files to rename")
    parser.add_argument("--pattern", help="Regex to match within each filename (without extension)")
    parser.add_argument("--replace", default="", help="Replacement text for --pattern matches")
    parser.add_argument("--prefix", default="", help="Text to prepend to every filename")
    parser.add_argument("--suffix", default="", help="Text to append before the extension")
    parser.add_argument("--sequence-start", type=int, help="Append an incrementing number starting at this value")
    parser.add_argument("--sequence-digits", type=int, default=3, help="Zero-padding width for --sequence-start")
    parser.add_argument("--dry-run", action="store_true", help="Preview renames without applying them")
    parser.add_argument("--log-file", default="rename_log.json", help="Where to record renames for --undo")
    parser.add_argument("--undo", action="store_true", help="Undo the renames recorded in --log-file")
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    args = build_parser().parse_args(argv)

    if args.undo:
        undo_renames(args.log_file)
        return

    plan = plan_renames(
        args.directory,
        pattern=args.pattern,
        replacement=args.replace,
        prefix=args.prefix,
        suffix=args.suffix,
        sequence_start=args.sequence_start,
        sequence_digits=args.sequence_digits,
    )

    if not plan:
        print("No files match the given rename rules.")
        return

    apply_renames(args.directory, plan, dry_run=args.dry_run, log_file=None if args.dry_run else args.log_file)


if __name__ == "__main__":
    main()
