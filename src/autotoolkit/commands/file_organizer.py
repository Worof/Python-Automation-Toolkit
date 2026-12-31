"""Organize files in a directory into subfolders by type, name and age.

Work happens in two steps, plan_moves() then apply_moves(), so the CLI and
the desktop app can show exactly what will happen before anything moves.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
from dataclasses import dataclass
from typing import Callable, List, Optional

from .. import history
from .._common import (
    ORGANIZE_LOG,
    REPOSITORY_FOLDERS,
    is_off_limits,
    require_directory,
    require_safe_directory,
    warn,
)
from ..default_config import DEFAULT_EXTENSION_MAP, SENSITIVE_EXTENSIONS
from ..rules import Config, age_in_days, find_folder, parse_config, read_config_file

logger = logging.getLogger(__name__)

EXISTS = "exists"
SENSITIVE = "sensitive"


@dataclass
class PlannedMove:
    """One file and where it goes. If skip is set, it stays put for that reason."""

    filename: str
    folder: str
    skip: Optional[str] = None
    overwrite: bool = False

    @property
    def target(self) -> str:
        return f"{self.folder}/{self.filename}"


@dataclass
class UndoResult:
    reverted: int = 0
    failed: int = 0


def load_configuration(config_path: Optional[str]) -> Config:
    """Load a config from JSON, or fall back to the defaults.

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
    return filename.lower().endswith(tuple(SENSITIVE_EXTENSIONS))


def is_project(directory: str) -> bool:
    """True for the top folder of a coding project, whose files must stay together."""
    return any(os.path.exists(os.path.join(directory, name)) for name in REPOSITORY_FOLDERS)


def plan_moves(
    target_dir: str, config: Config, older_than_days: Optional[float] = None, log_file: Optional[str] = None
) -> List[PlannedMove]:
    """Work out where each file belongs, without changing anything."""
    rules = parse_config(config)
    log_path = os.path.abspath(log_file) if log_file else None
    plan = []
    for filename in sorted(os.listdir(target_dir)):
        path = os.path.join(target_dir, filename)
        if is_off_limits(filename) or os.path.abspath(path) == log_path or not os.path.isfile(path):
            continue
        try:
            if older_than_days is not None and age_in_days(path) <= older_than_days:
                continue
            folder = find_folder(rules, path)
        except OSError as e:  # deleted or locked since it was listed
            warn(f"Skipping '{filename}': {e}")
            continue
        if folder is None:
            continue
        move = PlannedMove(filename, folder.replace("\\", "/"))
        if is_sensitive_file(filename):
            move.skip = SENSITIVE
        elif os.path.lexists(os.path.join(target_dir, move.target)):
            move.skip = EXISTS
        plan.append(move)
    return plan


def apply_moves(target_dir: str, plan: List[PlannedMove], log_file: Optional[str] = None) -> List[dict]:
    """Carry out a plan. Returns {"src", "dst"} for every file actually moved.

    With log_file, the run is recorded before the first file moves and
    corrected afterwards, so even a power cut leaves something to undo.
    """
    target_dir = os.path.abspath(target_dir)
    wanted = [move for move in plan if move.skip is None]
    if not wanted:
        return []

    created = _missing_folders(target_dir, wanted)
    runs = history.load_runs(log_file) if log_file else []
    run = history.new_run(target_dir, [(move.filename, move.target) for move in wanted], created)
    if log_file:
        history.save_runs(log_file, runs + [run])

    done: List[PlannedMove] = []
    try:
        for move in wanted:
            src = os.path.join(target_dir, move.filename)
            dst = os.path.join(target_dir, *move.target.split("/"))
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if os.path.isdir(dst) or (os.path.lexists(dst) and not move.overwrite):
                    raise FileExistsError(f"'{move.target}' already exists")
                shutil.move(src, dst)
            except OSError as e:
                warn(f"Failed to move '{move.filename}': {e}")
                continue
            logger.info("Moved %r to %r", src, dst)
            done.append(move)
    finally:
        if log_file:
            run["changes"] = [(move.filename, move.target) for move in done]
            history.save_runs(log_file, runs + ([run] if done else []))

    return [
        {"src": os.path.join(target_dir, m.filename), "dst": os.path.join(target_dir, *m.target.split("/"))} for m in done
    ]


def _missing_folders(target_dir: str, moves: List[PlannedMove]) -> List[str]:
    """Folders the run will create, parents first, so undo can remove them."""
    missing = []
    for folder in sorted({move.folder for move in moves}):
        parts = folder.split("/")
        for depth in range(1, len(parts) + 1):
            path = "/".join(parts[:depth])
            if path not in missing and not os.path.lexists(os.path.join(target_dir, path)):
                missing.append(path)
    return missing


def organize(
    target_dir: str,
    extension_map: Config,
    dry_run: bool = False,
    interactive: bool = False,
    on_conflict: Optional[Callable[[str, str], str]] = None,
    on_sensitive: Optional[Callable[[str], bool]] = None,
    log_file: Optional[str] = None,
    older_than_days: Optional[float] = None,
) -> List[dict]:
    """Move files in target_dir into subfolders.

    Existing files are never overwritten unless interactive is set and
    on_conflict returns "overwrite". Sensitive files are left alone unless
    interactive is set and on_sensitive returns True.

    Returns {"src", "dst"} for every move performed (empty on a dry run).
    """
    plan = plan_moves(target_dir, extension_map, older_than_days, log_file)
    for move in plan:
        dst_path = os.path.join(target_dir, *move.target.split("/"))
        if move.skip == SENSITIVE and interactive and on_sensitive and on_sensitive(move.filename):
            move.skip = EXISTS if os.path.lexists(dst_path) else None
        if move.skip == EXISTS and interactive and on_conflict and not os.path.isdir(dst_path):
            if on_conflict(move.filename, dst_path) == "overwrite":
                move.skip, move.overwrite = None, True

        if move.skip == SENSITIVE:
            warn(f"Skipping '{move.filename}': looks sensitive (use --interactive to move it).")
        elif move.skip == EXISTS:
            warn(f"Skipping '{move.filename}': already exists in '{move.folder}/'.")
        elif dry_run:
            print(f"[DRY RUN] Would move '{move.filename}' -> '{move.folder}/'")

    return [] if dry_run else apply_moves(target_dir, plan, log_file)


def undo_last_operation(logfile: str, directory: Optional[str] = None) -> UndoResult:
    """Reverse the most recent run in logfile. Call again to go further back.

    directory is where the files are now; it defaults to where they were.
    """
    result = UndoResult()
    runs = history.load_runs(logfile)
    if not runs:
        print("Nothing to undo.")
        return result

    run = runs[-1]
    base = os.path.abspath(directory or run["directory"])
    remaining = []
    try:
        for before, after in reversed(run["changes"]):
            src = os.path.join(base, *before.split("/"))
            dst = os.path.join(base, *after.split("/"))
            if not os.path.lexists(dst):
                # Moved or deleted since, or an interrupted run never got to it.
                if not os.path.lexists(src):
                    warn(f"Can't restore '{before}': it is no longer in '{os.path.dirname(after)}/'.")
                continue
            try:
                if os.path.lexists(src):
                    raise FileExistsError(f"a newer '{before}' is in the way")
                shutil.move(dst, src)
            except OSError as e:
                warn(f"Failed to restore '{before}': {e}")
                remaining.insert(0, (before, after))
                result.failed += 1
                continue
            print(f"Restored '{before}'")
            result.reverted += 1
        for folder in reversed(run["created"]):
            try:
                os.rmdir(os.path.join(base, *folder.split("/")))  # only succeeds if empty
            except OSError:
                pass
    finally:
        # Files that couldn't go back stay in the history, so undo can be retried.
        if remaining:
            run["changes"] = remaining
        else:
            runs.pop()
        history.save_runs(logfile, runs)
    return result


def _prompt_conflict(filename: str, dst_path: str) -> str:
    action = input(f"'{dst_path}' already exists. (o)verwrite (can't be undone) or (s)kip? [o/s]: ")
    return "overwrite" if action.strip().lower() == "o" else "skip"


def _prompt_sensitive(filename: str) -> bool:
    return input(f"'{filename}' looks sensitive. Move it anyway? [y/N]: ").strip().lower() == "y"


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Organize files into folders by type, name and age.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to organize (default: cwd)")
    parser.add_argument("--config", type=str, help="Path to a JSON file with your own rules")
    parser.add_argument("--older-than", type=float, metavar="DAYS", help="Only move files not modified for this many days")
    parser.add_argument("--dry-run", action="store_true", help="Preview moves without changing anything")
    parser.add_argument("--interactive", action="store_true", help="Ask about existing and sensitive files instead of skipping them")
    parser.add_argument("--undo", action="store_true", help="Undo the last run in this directory")
    parser.add_argument("--steps", type=int, default=1, metavar="N", help="With --undo, how many runs to undo (default: 1)")
    parser.add_argument("--history", action="store_true", help="List the runs that can be undone")
    parser.add_argument("--log-file", help=f"Where to keep the undo history (default: {ORGANIZE_LOG} in the directory)")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    if args.steps < 1:
        raise SystemExit("--steps must be at least 1.")
    if args.older_than is not None and not args.older_than >= 0:
        raise SystemExit("--older-than must be 0 or more.")

    require_directory(args.directory)
    log_file = args.log_file or os.path.join(args.directory, ORGANIZE_LOG)

    if args.history:
        history.print_runs(log_file)
        return

    if args.undo:
        for _ in range(args.steps):
            result = undo_last_operation(log_file, None if args.log_file else args.directory)
            if result.failed:
                raise SystemExit(f"{result.failed} file(s) could not be restored. Fix that and run --undo again.")
            if not os.path.exists(log_file):
                break
        return

    require_safe_directory(args.directory)
    if is_project(args.directory):
        raise SystemExit(f"Refusing to organize {args.directory}: it is a coding project, and sorting its files would break it.")
    try:
        config = read_config_file(args.config) if args.config else DEFAULT_EXTENSION_MAP
    except (OSError, ValueError) as e:
        raise SystemExit(f"Can't use config {args.config}: {e}")

    moves = organize(
        args.directory,
        config,
        dry_run=args.dry_run,
        interactive=args.interactive,
        on_conflict=_prompt_conflict,
        on_sensitive=_prompt_sensitive,
        log_file=log_file,
        older_than_days=args.older_than,
    )
    if not args.dry_run:
        print(f"File organization complete. {len(moves)} file(s) moved.")


if __name__ == "__main__":
    main()
