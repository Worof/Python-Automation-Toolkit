"""What the app needs to know about the computer it runs on."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# Windows folder IDs. The Desktop is often inside OneDrive, so ~/Desktop can be wrong.
WINDOWS_FOLDERS = {
    "Desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    "Downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
}


def known_folder(name: str) -> str:
    """Return the user's real Desktop or Downloads folder."""
    if os.name == "nt":
        try:
            return _windows_folder(WINDOWS_FOLDERS[name])
        except OSError:
            pass
    return str(Path.home() / name)


def _windows_folder(folder_id: str) -> str:
    import ctypes
    import uuid

    path = ctypes.c_wchar_p()
    guid = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(folder_id).bytes_le)
    result = ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(path))
    try:
        if result != 0 or not path.value:
            raise OSError(f"folder lookup failed ({result})")
        return path.value
    finally:
        ctypes.windll.ole32.CoTaskMemFree(path)


def default_language() -> str:
    """Arabic if that's the computer's language, otherwise English."""
    if os.name == "nt":
        import ctypes

        return "ar" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x01 else "en"
    return "ar" if os.environ.get("LANG", "").startswith("ar") else "en"


def open_folder(path: str) -> None:
    """Show a folder in the computer's file manager."""
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])


def unused_path(path: str) -> str:
    """Return path, or 'name (2).ext' and so on if it's taken."""
    stem, extension = os.path.splitext(path)
    candidate, number = path, 2
    while os.path.lexists(candidate):
        candidate, number = f"{stem} ({number}){extension}", number + 1
    return candidate
