"""What every page has in common, and the pieces pages are built from."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

from ... import history
from .. import window as ui
from ..system import known_folder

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

    def open_row(self, number: int) -> None:
        """A row was double-clicked."""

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

    def menu(self, parent, options: Dict[str, str], chosen: str, picked: Callable, width: int = 170) -> ctk.CTkOptionMenu:
        """A drop-down. options maps each value to its wording; picked gets the value."""
        values = {text: value for value, text in options.items()}
        box = ctk.CTkOptionMenu(
            parent,
            values=list(values),
            command=lambda text: picked(values[text]),
            width=width,
            height=34,
            corner_radius=8,
            fg_color=ui.BACKGROUND,
            button_color=ui.BORDER,
            button_hover_color=ui.BORDER,
            text_color=ui.INK,
            dropdown_fg_color=ui.CARD,
            dropdown_text_color=ui.INK,
            font=self.app.font(14),
            anchor=self.app.anchor,
        )
        box.set(options[chosen])
        box.pack(side=self.app.start, padx=self.app.gap(8, 14))
        return box

    def picker(self, parent, text_key: str, chosen: Optional[str], empty_key: str, command: Callable) -> None:
        """A button that chooses a file or folder, with the choice shown beside it."""
        self.button(parent, self.text(text_key), command).pack(side=self.app.start)
        self.label(parent, shorten(chosen) or self.text(empty_key), ui.MUTED, size=13).pack(
            side=self.app.start, padx=self.app.gap(12)
        )

    def say(self, key: str, **values) -> None:
        """Show a message straight away."""
        self.message = (key, values)
        self.update()

    def rebuild(self) -> None:
        """Redraw the options too, after a choice that changes them."""
        self.app.show(self.key)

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
        self.table.bind("<Double-1>", self._double_clicked)

    def _double_clicked(self, event) -> None:
        row = self.table.identify_row(event.y)
        if row and not self.app.busy:
            self.open_row(self.table.index(row))

    def update(self) -> None:
        """Bring everything on screen in line with the page's state."""
        busy = self.app.busy
        if self.folder_label:
            self.folder_label.configure(text=shorten(self.app.folder) or self.text("no_folder"))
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


def whole_number(text: str) -> Optional[int]:
    text = text.strip()
    return int(text) if text.isdecimal() else None


def readable_size(number: int) -> str:
    from ...commands.disk_usage import human_readable

    return human_readable(number)


def shorten(path: Optional[str], length: int = 60) -> str:
    """Keep the end of a long path: that's the part people recognize."""
    if not path or len(path) <= length:
        return path or ""
    return "…" + path[-length:]
