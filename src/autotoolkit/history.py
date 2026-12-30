"""Undo history: the last runs of a command, stored as JSON in the folder.

Each run is {"directory": ..., "time": ..., "changes": [[from, to], ...],
"created": [...]}. Paths are relative to the folder, so undo still works
after the folder itself has been moved or renamed.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import List, Sequence, Tuple

from ._common import atomic_path

MAX_RUNS = 50


def load_runs(path: str) -> List[dict]:
    """Return the recorded runs, oldest first. Exits if the file is damaged."""
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            record = json.load(f)
        if "renames" in record:  # single-run log written by 1.0.0
            record = {"runs": [{"directory": record["directory"], "time": "", "changes": record["renames"]}]}
        runs = record["runs"]
        for run in runs:
            run.setdefault("created", [])
            run["changes"] = [(str(before), str(after)) for before, after in run["changes"]]
            run["directory"], run["time"]  # KeyError if missing
            paths = [path for change in run["changes"] for path in change] + run["created"]
            if not all(_stays_inside(path) for path in paths):
                raise ValueError("path outside the folder")
        return runs
    except (ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit(f"The undo history in {path} is damaged. Move that file away to continue without it.")


def _stays_inside(path: str) -> bool:
    """A history file can arrive with a downloaded folder, so don't trust its paths."""
    parts = path.replace("\\", "/").split("/")
    return not any(part in ("", ".", "..") or (os.name == "nt" and ":" in part) for part in parts)


def save_runs(path: str, runs: List[dict]) -> None:
    """Replace the history in one step. An empty history removes the file."""
    if not runs:
        if os.path.exists(path):
            os.remove(path)
        return
    with atomic_path(path) as temporary:
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump({"version": 2, "runs": runs[-MAX_RUNS:]}, f, indent=1)
    if os.path.basename(path).startswith("."):
        _hide_on_windows(path)


def new_run(directory: str, changes: Sequence[Tuple[str, str]], created: Sequence[str] = ()) -> dict:
    return {
        "directory": os.path.abspath(directory),
        "time": datetime.now().isoformat(sep=" ", timespec="seconds"),
        "changes": list(changes),
        "created": list(created),
    }


def print_runs(path: str) -> None:
    runs = load_runs(path)
    if not runs:
        print("No runs to undo.")
        return
    print("Most recent first:")
    for number, run in enumerate(reversed(runs), start=1):
        print(f"  {number:>2}. {run['time'] or 'unknown time'}  {len(run['changes'])} file(s)")


def _hide_on_windows(path: str) -> None:
    # A leading dot doesn't hide files on Windows, and this one may sit on the Desktop.
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x2)
