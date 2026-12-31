"""Small helpers shared by the command modules."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List

# Undo history lives inside the folder it describes, so --undo works from anywhere.
ORGANIZE_LOG = ".autotoolkit_organize.json"
RENAME_LOG = ".autotoolkit_rename.json"
LOG_NAMES = frozenset({ORGANIZE_LOG, RENAME_LOG})

# Files the operating system or a browser is using; moving them breaks things.
SYSTEM_FILES = frozenset({"desktop.ini", "thumbs.db", ".ds_store", ".localized"})
UNFINISHED_EXTENSIONS = (".crdownload", ".part", ".partial", ".download", ".tmp")

# Deleting or renaming inside these corrupts a repository.
REPOSITORY_FOLDERS = frozenset({".git", ".hg", ".svn"})


_collector = threading.local()


def warn(message: str) -> None:
    messages = getattr(_collector, "messages", None)
    if messages is None:
        print(message, file=sys.stderr)
    else:
        messages.append(message)


@contextmanager
def collect_warnings() -> Iterator[List[str]]:
    """Gather this thread's warnings in a list, for the app to show in its window."""
    _collector.messages = messages = []
    try:
        yield messages
    finally:
        _collector.messages = None


def warn_unreadable(error: OSError) -> None:
    """For os.walk(onerror=...), which otherwise skips such folders silently."""
    warn(f"Can't read '{error.filename}': {error.strerror}")


def is_off_limits(filename: str) -> bool:
    """True for our own logs, system files and downloads still in progress."""
    name = filename.lower()
    return (
        name in LOG_NAMES
        or name in SYSTEM_FILES
        or name.startswith((".autotoolkit_tmp_", "~$"))
        or name.endswith(UNFINISHED_EXTENSIONS)
    )


def require_directory(path: str) -> None:
    """Exit with a readable message if path is not an existing directory."""
    if not os.path.isdir(path):
        raise SystemExit(f"Not a directory: {path}")


def require_safe_directory(path: str, allow_home: bool = False) -> None:
    """Exit unless path is a folder that is reasonable to change in bulk."""
    require_directory(path)
    folder = Path(path).resolve()
    if folder == Path(folder.anchor):
        raise SystemExit(f"Refusing to change files in {folder}: it is the root of a drive.")

    if os.name == "nt":
        names = ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")
        system = [os.environ[name] for name in names if os.environ.get(name)]
    else:
        system = ["/bin", "/boot", "/dev", "/etc", "/lib", "/proc", "/sbin", "/sys", "/usr", "/System", "/Library", "/Applications"]
    for root in system:
        root_path = Path(root).resolve()
        if folder == root_path or root_path in folder.parents:
            raise SystemExit(f"Refusing to change files in {folder}: it belongs to the operating system.")

    if not allow_home and folder == Path.home().resolve():
        raise SystemExit(f"Refusing to change files in {folder}: pick a folder inside it, such as Desktop.")


@contextmanager
def atomic_path(path: str) -> Iterator[str]:
    """Yield a temporary path that replaces path only if the block succeeds.

    A crash or full disk then leaves the previous file (or nothing) behind,
    never half a file.
    """
    folder, name = os.path.split(os.path.abspath(path))
    handle, temporary = tempfile.mkstemp(prefix=".autotoolkit_tmp_", suffix=os.path.splitext(name)[1], dir=folder)
    os.close(handle)
    try:
        yield temporary
        if os.name != "nt":  # mkstemp files are private; use normal permissions
            umask = os.umask(0)
            os.umask(umask)
            os.chmod(temporary, 0o666 & ~umask)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise


def unused_path(path: str) -> str:
    """Return path, or 'name (2).ext' and so on if it's taken."""
    stem, extension = os.path.splitext(path)
    candidate, number = path, 2
    while os.path.lexists(candidate):
        candidate, number = f"{stem} ({number}){extension}", number + 1
    return candidate
