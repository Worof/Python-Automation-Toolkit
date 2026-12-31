"""Copy new and changed files to a backup folder, such as one on a USB drive.

Nothing is ever deleted. When a file has changed, the older backup is kept in
"Previous versions", so a file that got damaged can't wipe out its good copy.
"""

from __future__ import annotations

import argparse
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from .._common import atomic_path, is_off_limits, require_directory, warn, warn_unreadable
from .disk_usage import human_readable

PREVIOUS = "Previous versions"


@dataclass
class BackupPlan:
    source: str
    target: str
    new: List[str] = field(default_factory=list)
    changed: List[str] = field(default_factory=list)
    unchanged: int = 0
    size: int = 0


def plan_backup(source: str, destination: str) -> BackupPlan:
    """Compare the two folders without copying anything."""
    source, destination = os.path.realpath(source), os.path.realpath(destination)
    name = os.path.basename(source) or "Drive"
    target = os.path.join(destination, name)
    if _contains(source, target) or _contains(target, source):
        raise ValueError("choose a backup folder outside the folder you're backing up")

    plan = BackupPlan(source, target)
    for folder, subfolders, filenames in os.walk(source, onerror=warn_unreadable):
        subfolders.sort()
        for filename in sorted(filenames):
            path = os.path.join(folder, filename)
            if is_off_limits(filename) or os.path.islink(path):
                continue
            relative = os.path.relpath(path, source)
            copy = os.path.join(target, relative)
            try:
                info = os.stat(path)
                old = os.stat(copy) if os.path.lexists(copy) else None
            except OSError as e:
                warn(f"Skipping '{relative}': {e}")
                continue
            # USB drives often round times to 2 seconds, and shift by exactly 1 hour with daylight saving.
            if old and old.st_size == info.st_size and _same_time(old.st_mtime, info.st_mtime):
                plan.unchanged += 1
                continue
            (plan.changed if old else plan.new).append(relative)
            plan.size += info.st_size
    return plan


def _same_time(first: float, second: float) -> bool:
    difference = abs(first - second)
    return difference <= 2 or abs(difference - 3600) <= 2


def _contains(parent: str, child: str) -> bool:
    parent, child = os.path.normcase(parent), os.path.normcase(child)
    try:
        return os.path.commonpath([parent, child]) == parent
    except ValueError:  # different drives
        return False


def run_backup(plan: BackupPlan) -> List[str]:
    """Carry out a plan. Returns the files copied."""
    os.makedirs(plan.target, exist_ok=True)
    free = shutil.disk_usage(plan.target).free
    if plan.size > free:
        raise OSError(f"not enough space: {human_readable(plan.size)} needed, {human_readable(free)} free")

    previous = os.path.join(plan.target, PREVIOUS, datetime.now().strftime("%Y-%m-%d %H.%M.%S"))
    changed = set(plan.changed)
    copied = []
    for relative in plan.new + plan.changed:
        source, copy = os.path.join(plan.source, relative), os.path.join(plan.target, relative)
        try:
            os.makedirs(os.path.dirname(copy), exist_ok=True)
            with atomic_path(copy) as temporary:
                shutil.copy2(source, temporary)
                if relative in changed:
                    old = os.path.join(previous, relative)
                    os.makedirs(os.path.dirname(old), exist_ok=True)
                    os.replace(copy, old)
        except OSError as e:
            warn(f"Failed to back up '{relative}': {e}")
            continue
        copied.append(relative)
    return copied


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Copy new and changed files to a backup folder.")
    parser.add_argument("source", help="Folder to back up")
    parser.add_argument("destination", help="Where to keep the backup, such as a USB drive")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be copied")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    require_directory(args.source)
    require_directory(args.destination)
    try:
        plan = plan_backup(args.source, args.destination)
    except ValueError as e:
        raise SystemExit(f"Can't back up: {e}")
    print(f"{len(plan.new)} new, {len(plan.changed)} changed, {plan.unchanged} already backed up ({human_readable(plan.size)}).")
    if args.dry_run:
        for relative in plan.new + plan.changed:
            print(f"[DRY RUN] Would copy: {relative}")
        return
    copied = run_backup(plan)
    print(f"Copied {len(copied)} file(s) to {plan.target}")


if __name__ == "__main__":
    main()
