"""Pattern-based batch file renaming with dry-run and undo support."""

from __future__ import annotations

import argparse
import os
import re
from typing import Collection, List, Optional, Tuple

from .._common import (
    LOG_NAMES,
    RENAME_LOG,
    read_log,
    require_directory,
    warn,
    write_log,
)


def plan_renames(
    directory: str,
    pattern: Optional[str] = None,
    replacement: str = "",
    prefix: str = "",
    suffix: str = "",
    sequence_start: Optional[int] = None,
    sequence_digits: int = 3,
    exclude: Collection[str] = (),
) -> List[Tuple[str, str]]:
    """Compute (old_name, new_name) pairs without touching the filesystem."""
    filenames = sorted(
        f
        for f in os.listdir(directory)
        if f not in LOG_NAMES and f not in exclude and os.path.isfile(os.path.join(directory, f))
    )
    plan = []
    counter = sequence_start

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


def _is_valid_name(name: str) -> bool:
    forbidden = '<>:"/\\|?*' if os.name == "nt" else "/"
    return name not in ("", ".", "..") and not any(c in forbidden for c in name)


def _resolve_conflicts(directory: str, plan: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    """Drop renames that would clobber a file or produce an unusable name."""
    accepted = []
    targets = set()
    for old_name, new_name in plan:
        key = os.path.normcase(new_name)
        if not _is_valid_name(new_name):
            warn(f"Skipping '{old_name}': '{new_name}' is not a valid filename.")
        elif key in targets:
            warn(f"Skipping '{old_name}': another file is already being renamed to '{new_name}'.")
        else:
            targets.add(key)
            accepted.append((old_name, new_name))

    # A target that exists is fine if that file is itself moving out of the way.
    # Dropping one rename can block another, so repeat until nothing changes.
    while True:
        moving = {os.path.normcase(old_name) for old_name, _ in accepted}
        blocked = [
            (old_name, new_name)
            for old_name, new_name in accepted
            if os.path.normcase(new_name) not in moving
            and os.path.lexists(os.path.join(directory, new_name))
            and not _is_case_change(directory, old_name, new_name)
        ]
        if not blocked:
            return accepted
        for old_name, new_name in blocked:
            warn(f"Skipping '{old_name}': target '{new_name}' already exists.")
        accepted = [pair for pair in accepted if pair not in blocked]


def _is_case_change(directory: str, old_name: str, new_name: str) -> bool:
    """True for IMG.jpg -> img.jpg on a filesystem that ignores case."""
    if old_name.lower() != new_name.lower():
        return False
    try:
        return os.path.samefile(os.path.join(directory, old_name), os.path.join(directory, new_name))
    except OSError:
        return False


def apply_renames(
    directory: str, plan: List[Tuple[str, str]], dry_run: bool = False, log_file: Optional[str] = None
) -> List[Tuple[str, str]]:
    """Execute a rename plan. Returns the list of renames actually performed."""
    accepted = _resolve_conflicts(directory, plan)
    if dry_run:
        for old_name, new_name in accepted:
            print(f"[DRY RUN] '{old_name}' -> '{new_name}'")
        return []

    performed: List[Tuple[str, str]] = []
    # Maps each original name to the name the file has right now.
    current = {old_name: old_name for old_name, _ in accepted}
    pending = list(accepted)

    def path(name: str) -> str:
        return os.path.join(directory, name)

    try:
        while pending:
            waiting = []
            for old_name, new_name in pending:
                if os.path.lexists(path(new_name)) and not _is_case_change(directory, current[old_name], new_name):
                    waiting.append((old_name, new_name))
                    continue
                try:
                    os.rename(path(current[old_name]), path(new_name))
                except OSError as e:
                    warn(f"Failed to rename '{old_name}': {e}")
                    _unpark(directory, old_name, current)
                    continue
                current[old_name] = new_name
                print(f"'{old_name}' -> '{new_name}'")
                performed.append((old_name, new_name))

            if len(waiting) == len(pending):
                # Only cycles (a -> b, b -> a) are left, or a file whose slot never
                # freed up. Park the file in the way under a temporary name.
                old_name, new_name = waiting[0]
                holder = next((o for o, _ in waiting if os.path.normcase(current[o]) == os.path.normcase(new_name)), None)
                parked = f".autotoolkit_tmp_{os.getpid()}_{len(performed)}_{len(waiting)}"
                try:
                    if holder is None:
                        raise FileExistsError(f"target '{new_name}' already exists")
                    os.rename(path(current[holder]), path(parked))
                    current[holder] = parked
                except OSError as e:
                    warn(f"Skipping '{old_name}': {e}")
                    waiting.pop(0)
                    _unpark(directory, old_name, current)
            pending = waiting
    finally:
        for old_name, _ in pending:
            _unpark(directory, old_name, current)
        # Saved even if the run is interrupted, so what did change can be undone.
        if log_file and performed:
            write_log(log_file, {"directory": os.path.abspath(directory), "renames": performed})

    return performed


def _unpark(directory: str, old_name: str, current: dict) -> None:
    """Give a file left under a temporary name its original name back."""
    if not current[old_name].startswith(".autotoolkit_tmp_"):
        return
    original = os.path.join(directory, old_name)
    if os.path.lexists(original):
        warn(f"'{old_name}' could not be restored; it is now '{current[old_name]}'.")
        return
    os.rename(os.path.join(directory, current[old_name]), original)
    current[old_name] = old_name


def undo_renames(log_file: str) -> None:
    """Reverse the most recent rename run, as recorded in log_file."""
    record = read_log(log_file)
    if record is None:
        print(f"No log file found at {log_file}; nothing to undo.")
        return
    if not isinstance(record, dict) or "renames" not in record:
        raise SystemExit(f"{log_file} is not a rename log.")

    renames = [(old_name, new_name) for old_name, new_name in record["renames"]]
    reverted = apply_renames(record["directory"], [(new_name, old_name) for old_name, new_name in renames])

    # Keep only what still needs reverting, so undo can be retried but not repeated.
    remaining = [(old_name, new_name) for old_name, new_name in renames if (new_name, old_name) not in reverted]
    if remaining:
        write_log(log_file, {"directory": record["directory"], "renames": remaining})
    else:
        os.remove(log_file)


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Batch-rename files using a regex pattern, affixes, or sequencing.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory containing files to rename")
    parser.add_argument("--pattern", help="Regex to match within each filename (without extension)")
    parser.add_argument("--replace", default="", help="Replacement text for --pattern matches")
    parser.add_argument("--prefix", default="", help="Text to prepend to every filename")
    parser.add_argument("--suffix", default="", help="Text to append before the extension")
    parser.add_argument("--sequence-start", type=int, help="Append an incrementing number starting at this value")
    parser.add_argument("--sequence-digits", type=int, default=3, help="Zero-padding width for --sequence-start")
    parser.add_argument("--dry-run", action="store_true", help="Preview renames without applying them")
    parser.add_argument("--log-file", help=f"Where to record renames for --undo (default: {RENAME_LOG} in the directory)")
    parser.add_argument("--undo", action="store_true", help="Undo the last rename run in this directory")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)

    require_directory(args.directory)
    log_file = args.log_file or os.path.join(args.directory, RENAME_LOG)

    if args.undo:
        undo_renames(log_file)
        return

    log_in_directory = os.path.realpath(os.path.dirname(os.path.abspath(log_file))) == os.path.realpath(args.directory)
    try:
        plan = plan_renames(
            args.directory,
            pattern=args.pattern,
            replacement=args.replace,
            prefix=args.prefix,
            suffix=args.suffix,
            sequence_start=args.sequence_start,
            sequence_digits=args.sequence_digits,
            exclude=[os.path.basename(log_file)] if log_in_directory else [],
        )
    except (re.error, IndexError) as e:
        raise SystemExit(f"Invalid --pattern or --replace: {e}")

    if not plan:
        print("No files match the given rename rules.")
        return

    apply_renames(args.directory, plan, dry_run=args.dry_run, log_file=log_file)


if __name__ == "__main__":
    main()
