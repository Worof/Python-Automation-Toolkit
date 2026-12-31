"""One page per tool. The real work is done by autotoolkit.commands."""

from __future__ import annotations

import os
import re
import shutil
import socket
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Dict, List, Optional, Tuple, Type

import customtkinter as ctk

from .. import history
from .._common import ORGANIZE_LOG, RENAME_LOG
from ..default_config import DEFAULT_EXTENSION_MAP
from . import window as ui
from .system import known_folder, open_folder, unused_path
from .texts import ARABIC_FOLDERS

MAX_ROWS = 2000  # a table longer than this is slow and nobody reads it


class Page:
    """Header, optional folder bar, options, results table, then buttons.

    Widgets are rebuilt when the page opens or the language changes, so
    everything worth keeping lives on the page object instead.
    """

    key = ""
    uses_folder = True
    start_message = "pick_folder"
    columns: Tuple[Tuple[str, int], ...] = ()  # (text key, relative width)

    def __init__(self, app: "ui.App") -> None:
        self.app = app
        self.notes: List[str] = []
        self.buttons: Dict[str, ctk.CTkButton] = {}
        self.table: Optional[ttk.Treeview] = None
        self.setup()
        self.reset()

    # For each tool to fill in

    def setup(self) -> None:
        """Create the variables behind the options. Runs once."""

    def options(self, card: ctk.CTkFrame) -> None:
        """Add this tool's settings to the card."""

    def rows(self) -> List[Tuple[tuple, bool]]:
        """Table rows as (values, greyed out)."""
        return []

    def actions(self) -> List[Tuple[str, str, Callable, str, bool]]:
        """Buttons as (name, text, command, style, enabled)."""
        return []

    def reset(self) -> None:
        """Forget results, because the folder changed."""
        self.message = (self.start_message, {})
        self.notes = []

    def opened(self) -> None:
        """The page is showing: refresh a preview, for instance."""

    # Building blocks

    def text(self, key: str, **values) -> str:
        return self.app.text(key, **values)

    def button(self, parent, text: str, command: Callable, style: str = "plain") -> ctk.CTkButton:
        colors = {
            "primary": dict(fg_color=ui.ACCENT, hover_color=ui.ACCENT_HOVER, text_color="#FFFFFF"),
            "danger": dict(fg_color=ui.DANGER, hover_color=ui.DANGER_HOVER, text_color="#FFFFFF"),
            "plain": dict(
                fg_color=ui.CARD, hover_color=ui.BORDER, text_color=ui.INK, border_width=1, border_color=ui.BORDER
            ),
        }[style]
        return ctk.CTkButton(
            parent, text=text, command=command, height=38, width=0, corner_radius=8, border_spacing=9, font=self.app.font(14), **colors
        )

    def label(self, parent, text: str, color=ui.INK, size: int = 14, **options) -> ctk.CTkLabel:
        return ctk.CTkLabel(parent, text=text, text_color=color, font=self.app.font(size), anchor=self.app.anchor, **options)

    def line(self, card) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(card, fg_color="transparent")
        frame.pack(fill="x", padx=16, pady=(14 if len(card.pack_slaves()) == 0 else 0, 14))
        return frame

    def entry(self, parent, variable: tk.StringVar, width: int = 80, expand: bool = False) -> ctk.CTkEntry:
        box = ctk.CTkEntry(
            parent,
            textvariable=variable,
            width=width,
            height=34,
            corner_radius=8,
            border_width=1,
            border_color=ui.BORDER,
            fg_color=ui.BACKGROUND,
            text_color=ui.INK,
            font=self.app.font(14),
            justify="right" if self.app.rtl else "left",
        )
        box.pack(side=self.app.start, padx=self.app.gap(8, 14), fill="x" if expand else None, expand=expand)
        return box

    def field(self, parent, key: str, variable: tk.StringVar, width: int = 80, expand: bool = False) -> ctk.CTkEntry:
        self.label(parent, self.text(key)).pack(side=self.app.start)
        return self.entry(parent, variable, width, expand)

    def check(self, parent, key: str, variable: tk.BooleanVar, command: Callable) -> ctk.CTkCheckBox:
        # The label is separate because CTkCheckBox can't put its box on the right.
        box = ctk.CTkCheckBox(
            parent,
            text="",
            width=24,
            checkbox_width=22,
            checkbox_height=22,
            corner_radius=6,
            border_width=2,
            fg_color=ui.ACCENT,
            hover_color=ui.ACCENT_HOVER,
            border_color=ui.MUTED,
            variable=variable,
            command=command,
        )
        box.pack(side=self.app.start)
        label = self.label(parent, self.text(key))
        label.pack(side=self.app.start, padx=self.app.gap(6))
        label.bind("<Button-1>", lambda _event: box.toggle())
        return box

    # Layout

    def build(self, parent) -> None:
        self.label(parent, self.text(self.key), size=24).pack(fill="x")
        hint = self.label(parent, self.text(f"{self.key}_hint"), ui.MUTED, wraplength=720)
        hint.configure(justify=self.app.start)
        hint.pack(fill="x", pady=(2, 14))

        card = ctk.CTkFrame(parent, fg_color=ui.CARD, corner_radius=12, border_width=1, border_color=ui.BORDER)
        card.pack(fill="x")
        self.folder_label = None
        if self.uses_folder:
            bar = self.line(card)
            self.folder_buttons = [
                self.button(bar, self.text("desktop"), lambda: self.app.set_folder(known_folder("Desktop"))),
                self.button(bar, self.text("downloads"), lambda: self.app.set_folder(known_folder("Downloads"))),
                self.button(bar, self.text("choose"), self.choose_folder),
            ]
            for button in self.folder_buttons:
                button.pack(side=self.app.start, padx=self.app.gap(0, 8))
            self.folder_label = self.label(bar, "", ui.MUTED, size=13)
            self.folder_label.pack(side=self.app.start, fill="x", expand=True, padx=self.app.gap(8))
        self.options(card)

        # Packed from the bottom so the buttons stay visible in a small window.
        self.action_bar = ctk.CTkFrame(parent, fg_color="transparent", height=40)
        self.action_bar.pack(side="bottom", fill="x", pady=(12, 0))
        self.notes_box = ctk.CTkTextbox(
            parent, height=76, corner_radius=8, fg_color=ui.CARD, text_color=ui.MUTED, font=self.app.font(12), wrap="word"
        )
        self.status = self.label(parent, "", wraplength=720)
        self.status.configure(justify=self.app.start)
        self.status.pack(side="bottom", fill="x", pady=(10, 0))
        self.progress = ctk.CTkProgressBar(parent, mode="indeterminate", height=4, progress_color=ui.ACCENT)
        self.results(parent)
        self.update()

    def results(self, parent) -> None:
        frame = ctk.CTkFrame(parent, fg_color=ui.CARD, corner_radius=12, border_width=1, border_color=ui.BORDER)
        frame.pack(fill="both", expand=True, pady=(14, 0))
        columns = self.columns[::-1] if self.app.rtl else self.columns
        self.table = ttk.Treeview(
            frame, columns=[key for key, _ in columns], show="headings", height=4, style="Tool.Treeview", selectmode="browse"
        )
        for key, width in columns:
            self.table.heading(key, text=self.text(key), anchor=self.app.anchor)
            self.table.column(key, width=width, anchor=self.app.anchor)
        self.table.tag_configure("grey", foreground=self.app.pick(ui.MUTED))
        bar = ctk.CTkScrollbar(frame, command=self.table.yview)
        self.table.pack(side=self.app.start, fill="both", expand=True, padx=10, pady=8)

        # Changing the layout from inside this callback would call it again, and
        # could go round in circles. So act only on a change, once drawing is done.
        needed = False

        def show_bar() -> None:
            if not bar.winfo_exists():
                return
            if needed:
                bar.pack(side=self.app.end, fill="y", padx=4, pady=8, before=self.table)
            else:
                bar.pack_forget()

        def scrolled(first: str, last: str) -> None:
            nonlocal needed
            bar.set(first, last)
            overflows = float(first) > 0 or float(last) < 1
            if overflows != needed:
                needed = overflows
                self.app.after_idle(show_bar)

        self.table.configure(yscrollcommand=scrolled)

    def update(self) -> None:
        """Bring everything on screen in line with the page's state."""
        busy = self.app.busy
        if self.folder_label:
            self.folder_label.configure(text=_shorten(self.app.folder) or self.text("no_folder"))
            for button in self.folder_buttons:
                button.configure(state="disabled" if busy else "normal")

        if self.table and self.table.winfo_exists():
            self.table.delete(*self.table.get_children())
            for values, grey in self.rows()[:MAX_ROWS]:
                shown = values[::-1] if self.app.rtl else values
                self.table.insert("", "end", values=shown, tags=("grey",) if grey else ())

        key, values = self.message
        self.status.configure(text=self.text("working") if busy else self.text(key, **values))

        self.notes_box.pack_forget()
        if self.notes and not busy:
            self.notes_box.configure(state="normal")
            self.notes_box.delete("1.0", "end")
            self.notes_box.insert("1.0", "\n".join(self.notes[:200]))
            self.notes_box.configure(state="disabled")
            self.notes_box.pack(side="bottom", fill="x", pady=(8, 0), before=self.status)

        if busy:
            self.progress.pack(side="bottom", fill="x", pady=(8, 0), before=self.status)
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.pack_forget()

        for child in self.action_bar.winfo_children():
            child.destroy()
        self.buttons = {}
        for name, text, command, style, enabled in self.actions():
            button = self.button(self.action_bar, text, command, style)
            button.pack(side=self.app.start, padx=self.app.gap(0, 10))
            if busy or not enabled:
                button.configure(state="disabled", fg_color=ui.BORDER, text_color=ui.MUTED, text_color_disabled=ui.MUTED)
            self.buttons[name] = button

    def choose_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self.app, mustexist=True)
        if folder:
            self.app.set_folder(folder)

    # Undo, shared by Organize and Rename

    def log_file(self, name: str) -> str:
        return os.path.join(self.app.folder or "", name)

    def undo_action(self, log_name: str, command: Callable) -> Tuple[str, str, Callable, str, bool]:
        runs = []
        if self.app.folder:
            try:
                runs = history.load_runs(self.log_file(log_name))
            except (SystemExit, OSError):
                pass
        if not runs:
            return ("undo", self.text("undo"), command, "plain", False)
        text = self.text("undo_run", time=runs[-1]["time"][:16], count=len(runs[-1]["changes"]))
        return ("undo", text, command, "plain", True)


class OrganizePage(Page):
    key = "organize"
    columns = (("file", 380), ("goes_to", 300))

    def setup(self) -> None:
        self.use_age = tk.BooleanVar(self.app, False)
        self.days = tk.StringVar(self.app, "30")

    def reset(self) -> None:
        super().reset()
        self.plan: list = []

    def options(self, card) -> None:
        line = self.line(card)
        self.age_check = self.check(line, "older", self.use_age, self.preview)
        box = self.entry(line, self.days, 64)
        box.bind("<Return>", lambda _event: self.preview())
        box.bind("<FocusOut>", lambda _event: self.use_age.get() and self.preview())
        self.label(line, self.text("days")).pack(side=self.app.start)

    def opened(self) -> None:
        self.preview()

    def rows(self) -> list:
        from ..commands.file_organizer import EXISTS

        rows = []
        for move in self.plan:
            note = move.folder
            if move.skip:
                note = self.text("exists", folder=move.folder) if move.skip == EXISTS else self.text("sensitive")
            rows.append(((move.filename, note), bool(move.skip)))
        return rows

    def actions(self) -> list:
        count = sum(move.skip is None for move in self.plan)
        return [
            ("go", self.text("organize_go", count=count) if count else self.text("organize"), self.go, "primary", count > 0),
            self.undo_action(ORGANIZE_LOG, self.undo),
        ]

    def config(self) -> dict:
        if not self.app.rtl:
            return dict(DEFAULT_EXTENSION_MAP)
        return {ARABIC_FOLDERS[name]: extensions for name, extensions in DEFAULT_EXTENSION_MAP.items()}

    def preview(self, message: Optional[tuple] = None, notes: Optional[List[str]] = None) -> None:
        """List what would move. message replaces the usual summary."""
        from ..commands.file_organizer import is_project, plan_moves

        if not self.app.folder or self.app.busy:
            return
        if is_project(self.app.folder):
            self.plan, self.message = [], message or ("organize_project", {})
            self.update()
            return
        days = None
        if self.use_age.get():
            days = _whole_number(self.days.get())
            if days is None:
                self.plan, self.message = [], ("number", {})
                self.update()
                return
        folder, config, log_file = self.app.folder, self.config(), self.log_file(ORGANIZE_LOG)

        def finished(plan: list) -> None:
            self.plan = plan
            self.notes = (notes or []) + self.notes
            ready = sum(move.skip is None for move in plan)
            summary = ("organize_ready", {"count": ready, "skipped": len(plan) - ready})
            self.message = message or (summary if plan else ("organize_none", {}))

        self.app.run(lambda: plan_moves(folder, config, days, log_file), finished)

    def go(self) -> None:
        from ..commands.file_organizer import apply_moves

        folder, plan, log_file = self.app.folder, self.plan, self.log_file(ORGANIZE_LOG)
        wanted = sum(move.skip is None for move in plan)

        def finished(moves: list) -> None:
            failed = wanted - len(moves)
            key = "organize_partly" if failed else "organize_done"
            self.preview((key, {"count": len(moves), "failed": failed}), self.notes)

        self.app.run(lambda: apply_moves(folder, plan, log_file), finished)

    def undo(self) -> None:
        from ..commands.file_organizer import undo_last_operation

        folder, log_file = self.app.folder, self.log_file(ORGANIZE_LOG)

        def finished(result) -> None:
            key = "undo_failed" if result.failed else "undone"
            self.preview((key, {"count": result.reverted, "failed": result.failed}), self.notes)

        self.app.run(lambda: undo_last_operation(log_file, folder), finished)


class RenamePage(Page):
    key = "rename"
    columns = (("file", 340), ("new_name", 340))

    def setup(self) -> None:
        self.values = {name: tk.StringVar(self.app) for name in ("find", "replace", "prefix", "suffix")}
        self.use_numbers = tk.BooleanVar(self.app, False)
        self.first = tk.StringVar(self.app, "1")
        self.timer: Optional[str] = None
        for variable in (*self.values.values(), self.first):
            variable.trace_add("write", self.typed)

    def reset(self) -> None:
        super().reset()
        self.plan: list = []

    def options(self, card) -> None:
        for pair in (("find", "replace"), ("prefix", "suffix")):
            line = self.line(card)
            for name in pair:
                self.field(line, name, self.values[name], expand=True)
        line = self.line(card)
        self.check(line, "numbering", self.use_numbers, self.preview)
        self.entry(line, self.first, 64)

    def typed(self, *_args) -> None:
        """Preview once typing pauses, rather than on every letter."""
        if self.timer:
            self.app.after_cancel(self.timer)
        self.timer = self.app.after(300, self.preview)

    def opened(self) -> None:
        self.preview()

    def rows(self) -> list:
        return [(pair, False) for pair in self.plan]

    def actions(self) -> list:
        count = len(self.plan)
        return [
            ("go", self.text("rename_go", count=count) if count else self.text("rename"), self.go, "primary", count > 0),
            self.undo_action(RENAME_LOG, self.undo),
        ]

    def preview(self, message: Optional[tuple] = None, notes: Optional[List[str]] = None) -> None:
        from ..commands.bulk_renamer import plan_renames, resolve_conflicts

        self.timer = None
        if self.app.page is not self or not self.app.folder:
            return
        if self.app.busy:
            self.typed()
            return
        first = _whole_number(self.first.get()) if self.use_numbers.get() else None
        if self.use_numbers.get() and first is None:
            self.plan, self.message = [], ("number", {})
            self.update()
            return
        folder = self.app.folder
        find, replace, prefix, suffix = (self.values[name].get() for name in ("find", "replace", "prefix", "suffix"))

        def work() -> list:
            plan = plan_renames(
                folder,
                # People type plain text here, not regular expressions.
                pattern=re.escape(find) if find else None,
                replacement=replace.replace("\\", "\\\\"),
                prefix=prefix,
                suffix=suffix,
                sequence_start=first,
            )
            return resolve_conflicts(folder, plan)

        def finished(plan: list) -> None:
            self.plan = plan
            self.notes = (notes or []) + self.notes
            self.message = message or (("rename_ready", {"count": len(plan)}) if plan else ("rename_none", {}))

        self.app.run(work, finished)

    def go(self) -> None:
        from ..commands.bulk_renamer import apply_renames

        folder, plan, log_file = self.app.folder, self.plan, self.log_file(RENAME_LOG)

        def finished(renamed: list) -> None:
            # Clear the form, or the same change would be offered again on the new names.
            for variable in self.values.values():
                variable.set("")
            self.use_numbers.set(False)
            if self.timer:
                self.app.after_cancel(self.timer)
            self.preview(("rename_done", {"count": len(renamed)}), self.notes)

        self.app.run(lambda: apply_renames(folder, plan, log_file=log_file), finished)

    def undo(self) -> None:
        from ..commands.bulk_renamer import undo_renames

        folder, log_file = self.app.folder, self.log_file(RENAME_LOG)
        before = len(history.load_runs(log_file)[-1]["changes"])

        def work() -> Tuple[int, int]:
            if undo_renames(log_file, folder):
                return before, 0
            failed = len(history.load_runs(log_file)[-1]["changes"])
            return before - failed, failed

        def finished(result: Tuple[int, int]) -> None:
            count, failed = result
            self.preview(("undo_failed" if failed else "undone", {"count": count, "failed": failed}), self.notes)

        self.app.run(work, finished)


class DuplicatesPage(Page):
    key = "duplicates"
    columns = (("file", 460), ("size", 90), ("copy", 130))

    def reset(self) -> None:
        super().reset()
        self.groups: Dict[str, List[str]] = {}
        self.sizes: Dict[str, int] = {}

    def opened(self) -> None:
        if self.app.folder and self.message[0] == "pick_folder":
            self.message = ("blank", {})
            self.update()

    def rows(self) -> list:
        rows = []
        for paths in self.groups.values():
            for number, path in enumerate(sorted(paths)):
                status = self.text("extra" if number else "keep")
                rows.append(((os.path.relpath(path, self.app.folder), _size(self.sizes[path]), status), number == 0))
        return rows

    def actions(self) -> list:
        extra = sum(len(paths) - 1 for paths in self.groups.values())
        actions = [("go", self.text("duplicates_go"), self.go, "plain" if extra else "primary", bool(self.app.folder))]
        if extra:
            actions.append(("remove", self.text("duplicates_remove", count=extra), self.remove, "danger", True))
        return actions

    def go(self) -> None:
        from ..commands.duplicate_finder import find_duplicates

        folder = self.app.folder

        def work() -> tuple:
            groups = find_duplicates(folder)
            return groups, {path: os.path.getsize(path) for paths in groups.values() for path in paths}

        def finished(result: tuple) -> None:
            self.groups, self.sizes = result
            extra = [path for paths in self.groups.values() for path in sorted(paths)[1:]]
            size = _size(sum(self.sizes[path] for path in extra))
            self.message = ("duplicates_found", {"count": len(extra), "size": size}) if extra else ("duplicates_none", {})

        self.app.run(work, finished)

    def remove(self) -> None:
        from send2trash import send2trash

        from ..commands.duplicate_finder import remove_duplicates

        groups = self.groups
        extra = sum(len(paths) - 1 for paths in groups.values())
        if not messagebox.askyesno("Auto Toolkit", self.text("duplicates_ask", count=extra), parent=self.app):
            return

        def finished(removed: List[str]) -> None:
            self.groups = {}
            self.message = ("duplicates_done", {"count": len(removed)})

        self.app.run(lambda: remove_duplicates(groups, dry_run=False, remove=send2trash), finished)


class DiskPage(Page):
    key = "disk"
    columns = (("file", 460), ("kind", 90), ("size", 110))

    def reset(self) -> None:
        super().reset()
        self.largest: list = []

    def opened(self) -> None:
        if self.app.folder and self.message[0] == "pick_folder":
            self.go()

    def rows(self) -> list:
        return [((path, self.text(kind), _size(size)), False) for path, kind, size in self.largest]

    def actions(self) -> list:
        return [("go", self.text("disk_go"), self.go, "primary", bool(self.app.folder))]

    def go(self) -> None:
        from ..commands.disk_usage import scan_directory

        folder = self.app.folder

        def work() -> tuple:
            total, files, folders = scan_directory(folder)
            items = [(os.path.relpath(path, folder), "is_file", size) for path, size in files]
            items += [(os.path.relpath(path, folder), "is_folder", size) for path, size in folders.items()]
            items = sorted((item for item in items if item[0] != "."), key=lambda item: -item[2])
            return total, len(files), items[:100]

        def finished(result: tuple) -> None:
            total, count, self.largest = result
            self.message = ("disk_done", {"size": _size(total), "count": count})

        self.app.run(work, finished)


class ImagesPage(Page):
    key = "images"
    columns = (("saved", 600),)

    def setup(self) -> None:
        self.longest = tk.StringVar(self.app, "1600")

    def reset(self) -> None:
        super().reset()
        self.made: List[str] = []

    def options(self, card) -> None:
        line = self.line(card)
        self.field(line, "longest", self.longest, 80)
        self.label(line, self.text("pixels")).pack(side=self.app.start)

    def output(self) -> str:
        return os.path.join(self.app.folder or "", self.text("images_folder"))

    def opened(self) -> None:
        if self.app.folder and not self.made:
            self.message = ("saved_in", {"folder": self.output()})
            self.update()

    def rows(self) -> list:
        return [((name,), False) for name in self.made]

    def actions(self) -> list:
        return [
            ("go", self.text("images_go"), self.go, "primary", bool(self.app.folder)),
            ("open", self.text("open"), lambda: open_folder(self.output()), "plain", bool(self.made)),
        ]

    def go(self) -> None:
        from ..commands.image_resizer import resize_directory

        size = _whole_number(self.longest.get())
        if not size:
            self.message = ("number", {})
            self.update()
            return
        folder, output = self.app.folder, self.output()

        def finished(made: List[str]) -> None:
            self.made = made
            self.message = ("images_done", {"count": len(made)}) if made else ("images_none", {})

        self.app.run(lambda: resize_directory(folder, output, size), finished)


class AudioPage(Page):
    key = "audio"
    uses_folder = False
    start_message = "blank"
    columns = (("saved", 600),)

    def setup(self) -> None:
        self.pdf: Optional[str] = None
        self.saved: List[str] = []

    def options(self, card) -> None:
        line = self.line(card)
        self.button(line, self.text("choose_pdf"), self.choose).pack(side=self.app.start)
        self.label(line, _shorten(self.pdf) or self.text("no_pdf"), ui.MUTED, size=13).pack(
            side=self.app.start, padx=self.app.gap(12)
        )

    def rows(self) -> list:
        return [((path,), False) for path in self.saved]

    def actions(self) -> list:
        return [
            ("go", self.text("audio_go"), self.go, "primary", bool(self.pdf)),
            ("open", self.text("open"), lambda: open_folder(os.path.dirname(self.saved[-1])), "plain", bool(self.saved)),
        ]

    def choose(self) -> None:
        path = filedialog.askopenfilename(parent=self.app, filetypes=[("PDF", "*.pdf")])
        if path:
            self.set_pdf(path)

    def set_pdf(self, path: str) -> None:
        self.pdf = os.path.normpath(path)
        self.message = ("blank", {})
        self.app.show(self.key)

    def go(self) -> None:
        from ..commands.pdf_to_audio import convert

        # MP3 is smaller, but needs ffmpeg. WAV works on every computer.
        audio_format = "mp3" if shutil.which("ffmpeg") else "wav"
        pdf = self.pdf
        target = unused_path(f"{os.path.splitext(pdf)[0]}.{audio_format}")

        def finished(_result) -> None:
            self.saved.append(target)
            self.message = ("audio_done", {"name": os.path.basename(target)})

        self.app.run(lambda: convert(pdf, target, audio_format), finished)


class PortsPage(Page):
    key = "ports"
    uses_folder = False
    start_message = "blank"
    columns = (("port", 140), ("service", 460))

    def setup(self) -> None:
        self.host = tk.StringVar(self.app, "localhost")
        self.first = tk.StringVar(self.app, "1")
        self.last = tk.StringVar(self.app, "1024")
        self.open_ports: List[int] = []

    def options(self, card) -> None:
        line = self.line(card)
        self.field(line, "host", self.host, expand=True)
        self.field(line, "from", self.first, 74)
        self.field(line, "to", self.last, 74)

    def rows(self) -> list:
        return [((port, _service(port)), False) for port in self.open_ports]

    def actions(self) -> list:
        return [("go", self.text("ports_go"), self.go, "primary", True)]

    def go(self) -> None:
        from ..commands.port_scanner import port_scanner

        first, last = _whole_number(self.first.get()), _whole_number(self.last.get())
        if first is None or last is None or not 1 <= first <= last <= 65535:
            self.message = ("ports_range", {})
            self.update()
            return
        host = self.host.get().strip() or "localhost"

        def finished(ports: List[int]) -> None:
            self.open_ports = ports
            self.message = ("ports_done", {"count": len(ports)})

        self.app.run(lambda: port_scanner(host, first, last, timeout=0.5, max_threads=200), finished)


class WebPage(Page):
    key = "web"
    uses_folder = False
    start_message = "blank"

    def setup(self) -> None:
        self.address = tk.StringVar(self.app, "https://")
        self.method = tk.StringVar(self.app, "GET")
        self.typed = {"headers": "", "body": ""}
        self.boxes: Dict[str, ctk.CTkTextbox] = {}
        self.response = None

    def options(self, card) -> None:
        line = self.line(card)
        ctk.CTkOptionMenu(
            line,
            values=["GET", "POST", "PUT", "DELETE"],
            variable=self.method,
            width=100,
            height=34,
            corner_radius=8,
            fg_color=ui.BACKGROUND,
            button_color=ui.BORDER,
            button_hover_color=ui.BORDER,
            text_color=ui.INK,
            font=self.app.font(14),
        ).pack(side=self.app.start, padx=self.app.gap(0, 8))
        self.entry(line, self.address, expand=True)
        line = self.line(card)
        for name in ("headers", "body"):
            column = ctk.CTkFrame(line, fg_color="transparent")
            column.pack(side=self.app.start, fill="both", expand=True, padx=self.app.gap(0, 10))
            self.label(column, self.text(name), ui.MUTED, size=13).pack(fill="x")
            box = ctk.CTkTextbox(
                column, height=62, corner_radius=8, border_width=1, border_color=ui.BORDER, fg_color=ui.BACKGROUND, wrap="none"
            )
            box.insert("1.0", self.typed[name])
            box.pack(fill="x")
            box.bind("<KeyRelease>", lambda _event: self.remember())
            self.boxes[name] = box

    def remember(self) -> None:
        for name, box in self.boxes.items():
            self.typed[name] = box.get("1.0", "end").strip()

    def results(self, parent) -> None:
        self.table = None
        self.answer = ctk.CTkTextbox(
            parent, corner_radius=12, border_width=1, border_color=ui.BORDER, fg_color=ui.CARD, text_color=ui.INK, wrap="word"
        )
        self.answer.pack(fill="both", expand=True, pady=(14, 0))

    def update(self) -> None:
        super().update()
        self.answer.configure(state="normal")
        self.answer.delete("1.0", "end")
        if self.response is not None:
            self.answer.insert("1.0", _readable(self.response))
        self.answer.configure(state="disabled")

    def actions(self) -> list:
        return [
            ("go", self.text("web_go"), self.go, "primary", True),
            ("save", self.text("web_save"), self.save, "plain", self.response is not None),
        ]

    def go(self) -> None:
        from ..commands.api_client import parse_data, parse_headers, send_request

        self.remember()
        url, method = self.address.get().strip(), self.method.get().lower()
        headers, body = self.typed["headers"].splitlines(), self.typed["body"]
        self.response = None

        def finished(response) -> None:
            self.response = response
            self.message = ("web_done", {"status": response.status_code})

        def work():
            lines = [line for line in headers if line.strip()]
            return send_request(url, method, parse_data(body), parse_headers(lines))

        self.app.run(work, finished)

    def save(self) -> None:
        folder = filedialog.askdirectory(parent=self.app, mustexist=True)
        if folder:
            self.save_in(folder)

    def save_in(self, folder: str) -> None:
        from ..commands.api_client import save_response

        response = self.response

        def finished(path: str) -> None:
            self.message = ("web_saved", {"name": os.path.basename(path)})

        self.app.run(lambda: save_response(response, os.path.join(folder, "answer")), finished)


PAGES: Dict[str, Type[Page]] = {
    page.key: page
    for page in (OrganizePage, RenamePage, DuplicatesPage, DiskPage, ImagesPage, AudioPage, PortsPage, WebPage)
}


def _whole_number(text: str) -> Optional[int]:
    text = text.strip()
    return int(text) if text.isdecimal() else None


def _size(number: int) -> str:
    from ..commands.disk_usage import human_readable

    return human_readable(number)


def _shorten(path: Optional[str], length: int = 60) -> str:
    """Keep the end of a long path: that's the part people recognize."""
    if not path or len(path) <= length:
        return path or ""
    return "…" + path[-length:]


def _service(port: int) -> str:
    try:
        return socket.getservbyport(port, "tcp")
    except OSError:
        return ""


def _readable(response) -> str:
    import json

    content_type = response.headers.get("Content-Type", "").lower()
    if "json" in content_type:
        try:
            return json.dumps(response.json(), indent=2, ensure_ascii=False)[:200_000]
        except ValueError:
            pass
    if content_type and not content_type.startswith("text/") and "json" not in content_type and "xml" not in content_type:
        return f"{content_type}  ·  {_size(len(response.content))}"
    return response.text[:200_000]
