"""Desktop app for the file organizer: preview, organize, undo.

It is a thin window over commands.file_organizer, which does all the work.
Slow steps run on a second thread so the window never freezes.
"""

from __future__ import annotations

import argparse
import os
import queue
import sys
import tempfile
import threading
from pathlib import Path
from typing import Callable, List, Optional

from . import history
from ._common import ORGANIZE_LOG, require_safe_directory
from .app_texts import ARABIC_FOLDERS, TEXTS
from .commands.file_organizer import EXISTS, PlannedMove, apply_moves, plan_moves, undo_last_operation
from .default_config import DEFAULT_EXTENSION_MAP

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


def config_for(language: str) -> dict:
    if language != "ar":
        return dict(DEFAULT_EXTENSION_MAP)
    return {ARABIC_FOLDERS[name]: extensions for name, extensions in DEFAULT_EXTENSION_MAP.items()}


class App:
    def __init__(self, root, language: str = "en", folder: Optional[str] = None) -> None:
        import tkinter as tk
        from tkinter import font, ttk

        self.ttk, self.root = ttk, root
        self.title_font = font.nametofont("TkDefaultFont").copy()
        self.title_font.configure(size=16, weight="bold")
        self.language = language
        self.folder: Optional[str] = None
        self.plan: List[PlannedMove] = []
        self.busy = False
        self.results: queue.Queue = queue.Queue()
        self.message = ("start", {})

        self.use_age = tk.BooleanVar(root, False)
        self.days = tk.StringVar(root, "30")
        root.minsize(680, 480)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.build()
        if folder:
            self.open_folder(folder)

    def text(self, key: str, **values) -> str:
        return TEXTS[self.language][key].format(**values)

    # Layout

    def build(self) -> None:
        """Create every widget. Called again to switch language and direction."""
        ttk = self.ttk
        for child in self.root.winfo_children():
            child.destroy()
        arabic = self.language == "ar"
        start, end = ("right", "left") if arabic else ("left", "right")
        anchor = "e" if arabic else "w"
        self.root.title(self.text("title"))

        page = ttk.Frame(self.root, padding=16)
        page.pack(fill="both", expand=True)

        top = ttk.Frame(page)
        top.pack(fill="x")
        ttk.Label(top, text=self.text("title"), font=self.title_font).pack(side=start)
        self.switch_button = ttk.Button(top, text=self.text("switch"), command=self.switch_language)
        self.switch_button.pack(side=end)
        ttk.Label(page, text=self.text("subtitle"), anchor=anchor).pack(fill="x", pady=(4, 12))

        folders = ttk.Frame(page)
        folders.pack(fill="x")
        self.folder_buttons = [
            ttk.Button(folders, text=self.text("desktop"), command=lambda: self.open_folder(known_folder("Desktop"))),
            ttk.Button(folders, text=self.text("downloads"), command=lambda: self.open_folder(known_folder("Downloads"))),
            ttk.Button(folders, text=self.text("choose"), command=self.choose_folder),
        ]
        for button in self.folder_buttons:
            button.pack(side=start, padx=(0, 8) if start == "left" else (8, 0))
        self.folder_label = ttk.Label(page, text=self.folder or "", anchor=anchor)
        self.folder_label.pack(fill="x", pady=(8, 0))

        age = ttk.Frame(page)
        age.pack(fill="x", pady=8)
        self.age_check = ttk.Checkbutton(age, text=self.text("older"), variable=self.use_age, command=self.refresh)
        self.age_check.pack(side=start)
        self.days_box = ttk.Spinbox(age, from_=1, to=3650, width=6, textvariable=self.days, command=self.days_changed)
        self.days_box.pack(side=start, padx=6)
        self.days_box.bind("<Return>", self.days_changed)
        self.days_box.bind("<FocusOut>", self.days_changed)
        ttk.Label(age, text=self.text("days")).pack(side=start)

        # Packed from the bottom so they stay visible when the window is small.
        actions = ttk.Frame(page)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        self.organize_button = ttk.Button(actions, text=self.text("organize"), command=self.organize)
        self.organize_button.pack(side=start)
        self.undo_button = ttk.Button(actions, text=self.text("undo"), command=self.undo)
        self.undo_button.pack(side=start, padx=8)
        self.status = ttk.Label(page, anchor=anchor, justify=start, wraplength=640)
        self.status.pack(side="bottom", fill="x", pady=(8, 0))

        table = ttk.Frame(page)
        table.pack(fill="both", expand=True)
        columns = ("goes_to", "file") if arabic else ("file", "goes_to")
        self.table = ttk.Treeview(table, columns=columns, show="headings", height=8)
        for column in columns:
            self.table.heading(column, text=self.text(column), anchor=anchor)
            self.table.column(column, anchor=anchor, width=320)
        self.table.tag_configure("skipped", foreground="#767676")
        scrollbar = ttk.Scrollbar(table, command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=end, fill="y")
        self.table.pack(side=start, fill="both", expand=True)
        self.show()

    def show(self) -> None:
        """Bring the table, message and buttons in line with the current state."""
        self.table.delete(*self.table.get_children())
        for move in self.plan:
            if move.skip is None:
                note = move.folder
            else:
                note = self.text("exists", folder=move.folder) if move.skip == EXISTS else self.text("sensitive")
            self.table.insert("", "end", values=self._row(move.filename, note), tags=("skipped",) if move.skip else ())

        key, values = self.message
        self.status.configure(text=self.text("working") if self.busy else self.text(key, **values))
        self.folder_label.configure(text=self.folder or "")

        runs = self._runs()
        undo_text = self.text("undo")
        if runs:
            undo_text = self.text("undo_run", time=runs[-1]["time"][:16], count=len(runs[-1]["changes"]))
        self.undo_button.configure(text=undo_text)

        self._enable(self.undo_button, bool(runs))
        self._enable(self.organize_button, any(move.skip is None for move in self.plan))
        for widget in (*self.folder_buttons, self.switch_button, self.age_check, self.days_box):
            self._enable(widget, True)

    def _row(self, filename: str, note: str) -> tuple:
        return (note, filename) if self.language == "ar" else (filename, note)

    def _enable(self, widget, enabled: bool) -> None:
        widget.state(["!disabled" if enabled and not self.busy else "disabled"])

    def _runs(self) -> List[dict]:
        if not self.folder:
            return []
        try:
            return history.load_runs(self.log_file)
        except (SystemExit, OSError):
            return []

    @property
    def log_file(self) -> str:
        return os.path.join(self.folder or "", ORGANIZE_LOG)

    # Actions

    def switch_language(self) -> None:
        self.language = "en" if self.language == "ar" else "ar"
        self.build()
        if self.message[0] in ("preview", "nothing"):
            self.refresh()  # folder names depend on the language

    def choose_folder(self) -> None:
        from tkinter import filedialog

        folder = filedialog.askdirectory(parent=self.root, mustexist=True)
        if folder:
            self.open_folder(folder)

    def open_folder(self, folder: str) -> None:
        self.plan = []
        try:
            require_safe_directory(folder)
        except SystemExit:
            self.folder = None
            self.message = ("unsafe", {})
            self.show()
            return
        self.folder = os.path.normpath(folder)
        self.refresh()

    def days_changed(self, _event=None) -> None:
        if self.use_age.get():
            self.refresh()

    def minimum_age(self) -> Optional[int]:
        """Raises ValueError if the box doesn't hold a usable number."""
        if not self.use_age.get():
            return None
        days = int(self.days.get())
        if days < 0:
            raise ValueError("days can't be negative")
        return days

    def refresh(self, message: Optional[tuple] = None) -> None:
        """Preview the current folder. message replaces the usual summary."""
        if not self.folder or self.busy:
            return
        try:
            days = self.minimum_age()
        except ValueError:
            self.plan = []
            self.message = ("bad_days", {})
            self.show()
            return
        folder, config, log_file = self.folder, config_for(self.language), self.log_file

        def finished(plan: List[PlannedMove]) -> None:
            self.plan = plan
            ready = sum(move.skip is None for move in plan)
            summary = ("preview", {"count": ready, "skipped": len(plan) - ready}) if plan else ("nothing", {})
            self.message = message or summary

        self.run(lambda: plan_moves(folder, config, days, log_file), finished)

    def organize(self) -> None:
        folder, plan, log_file = self.folder, self.plan, self.log_file
        wanted = sum(move.skip is None for move in plan)

        def finished(moves: List[dict]) -> None:
            failed = wanted - len(moves)
            self.refresh(("partly" if failed else "done", {"count": len(moves), "failed": failed}))

        self.run(lambda: apply_moves(folder, plan, log_file), finished)

    def undo(self) -> None:
        folder, log_file = self.folder, self.log_file

        def finished(result) -> None:
            self.refresh(("undo_failed" if result.failed else "undone", {"count": result.reverted, "failed": result.failed}))

        self.run(lambda: undo_last_operation(log_file, folder), finished)

    # Background work

    def run(self, work: Callable, finished: Callable) -> None:
        self.busy = True
        self.show()

        def worker() -> None:
            try:
                self.results.put((finished, work(), None))
            except (Exception, SystemExit) as e:  # shown in the window instead
                self.results.put((finished, None, e))

        threading.Thread(target=worker).start()
        self.root.after(20, self._check_results)

    def _check_results(self) -> None:
        try:
            finished, result, error = self.results.get_nowait()
        except queue.Empty:
            self.root.after(50, self._check_results)
            return
        self.busy = False
        if error is None:
            finished(result)
        else:
            self.plan = []
            self.message = ("error", {"error": error})
        self.show()

    def close(self) -> None:
        if not self.busy:  # never quit halfway through moving files
            self.root.destroy()


def self_test() -> None:
    """Organize and undo a temporary folder through the real window."""
    import time
    import tkinter as tk

    def wait(app: App) -> None:
        deadline = time.monotonic() + 30
        while app.busy:
            if time.monotonic() > deadline:
                raise SystemExit("self-test timed out")
            app.root.update()
            time.sleep(0.01)

    def expect(condition: bool, step: str) -> None:
        if not condition:
            raise SystemExit(f"self-test failed: {step}")

    for language, documents in (("en", "Documents"), ("ar", "مستندات")):
        with tempfile.TemporaryDirectory() as folder:
            note = Path(folder, "note.txt")
            note.write_text("test", encoding="utf-8")
            root = tk.Tk()
            app = App(root, language, folder)
            wait(app)
            app.organize_button.invoke()
            wait(app)
            expect(Path(folder, documents, "note.txt").exists() and not note.exists(), f"organize ({language})")
            app.undo_button.invoke()
            wait(app)
            expect(note.exists() and os.listdir(folder) == ["note.txt"], f"undo ({language})")
            root.destroy()
    if os.name == "nt":
        expect(os.path.isdir(known_folder("Desktop")), "find the Desktop")


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Open the desktop app.")
    parser.add_argument("folder", nargs="?", help="Folder to open straight away")
    parser.add_argument("--language", choices=sorted(TEXTS), help="Default: your computer's language")
    parser.add_argument("--self-test", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    try:
        import tkinter as tk
    except ImportError:
        raise SystemExit("The app needs Tk. On Debian or Ubuntu, install it with: sudo apt install python3-tk")

    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()  # otherwise blurry on scaled screens

    if args.self_test:
        self_test()
        return
    try:
        root = tk.Tk()
    except tk.TclError as e:
        raise SystemExit(f"Can't open a window: {e}")
    App(root, args.language or default_language(), args.folder)
    root.mainloop()


if __name__ == "__main__":
    main()
