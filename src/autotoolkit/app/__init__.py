"""Desktop app: every autotoolkit command in one window.

    window.py   the frame around everything: sidebar, language, background work
    pages/      one page per tool, each a thin layer over autotoolkit.commands
    texts.py    English and Arabic wording
    icons.py    icons, drawn in code
    system.py   Desktop location, language, opening folders
    selftest.py runs the real window through real work, used on the finished .exe
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Open the desktop app.")
    parser.add_argument("folder", nargs="?", help="Folder to open straight away")
    parser.add_argument("--language", choices=("ar", "en"), help="Default: your computer's language")
    # Used by the computer's scheduler and by the uninstaller, not by people.
    parser.add_argument("--tidy", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--older-than", type=int, default=7, help=argparse.SUPPRESS)
    parser.add_argument("--stop-auto-tidy", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--self-test", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)

    # A windowed .exe has no console, and libraries that print would crash.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    if args.tidy or args.stop_auto_tidy:  # no window needed
        from ..commands import auto_tidy

        if args.stop_auto_tidy:
            auto_tidy.stop_all()
        elif args.folder:
            auto_tidy.tidy_now(args.folder, args.older_than, args.language or "en")
        return

    try:
        import tkinter as tk

        from .window import App
    except ModuleNotFoundError as e:
        if e.name in ("tkinter", "_tkinter"):
            raise SystemExit("The app needs Tk. On Debian or Ubuntu, install it with: sudo apt install python3-tk")
        raise SystemExit(f"The app is missing '{e.name}'. Install what it needs with: pip install customtkinter Pillow Send2Trash")

    from .system import default_language

    if args.self_test:
        from .selftest import run

        run()
        return
    try:
        app = App(args.language or default_language(), args.folder)
    except tk.TclError as e:
        raise SystemExit(f"Can't open a window: {e}")
    app.mainloop()
