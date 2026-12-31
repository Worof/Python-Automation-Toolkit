"""Tools for PDFs and spreadsheets."""

from __future__ import annotations

import os
import shutil
import tkinter as tk
from tkinter import filedialog
from typing import List, Optional

from ..._common import unused_path
from ..system import open_folder
from .base import Page


class PdfPage(Page):
    """Merge, split, reorder and rotate."""

    key = "pdf"
    uses_folder = False
    start_message = "blank"
    columns = (("file", 420), ("pages_count", 100))

    def setup(self) -> None:
        self.job = "merge"
        self.files: List[str] = []
        self.counts: List[str] = []
        self.pages = tk.StringVar(self.app, "")
        self.angle = "90"
        self.saved: Optional[str] = None

    def options(self, card) -> None:
        line = self.line(card)
        self.label(line, self.text("pdf_job")).pack(side=self.app.start)
        jobs = {job: self.text(f"pdf_{job}") for job in ("merge", "split", "pages", "rotate")}
        self.menu(line, jobs, self.job, self.set_job, 220)
        line = self.line(card)
        self.button(line, self.text("add_pdfs" if self.job == "merge" else "choose_pdf"), self.choose).pack(side=self.app.start)
        if self.files:
            self.button(line, self.text("clear"), self.clear).pack(side=self.app.start, padx=self.app.gap(8))
        if self.job in ("pages", "rotate"):
            line = self.line(card)
            self.field(line, "which_pages", self.pages, 150)
            if self.job == "rotate":
                angles = {angle: self.text(f"turn_{angle}") for angle in ("90", "270", "180")}
                self.menu(line, angles, self.angle, lambda value: setattr(self, "angle", value), 150)
            self.label(line, self.text(f"pages_help_{self.job}"), size=13).pack(side=self.app.start)

    def set_job(self, job: str) -> None:
        self.job, self.saved, self.message = job, None, ("blank", {})
        if job != "merge":
            self.files, self.counts = self.files[:1], self.counts[:1]
        self.rebuild()

    def choose(self) -> None:
        paths = filedialog.askopenfilenames(parent=self.app, filetypes=[("PDF", "*.pdf")])
        if paths:
            self.add(list(paths))

    def add(self, paths: List[str]) -> None:
        paths = [os.path.normpath(path) for path in paths]
        if self.job != "merge":
            self.files, self.counts, paths = [], [], paths[:1]

        def count_pages() -> List[str]:
            from ...commands.pdf_tools import open_pdf

            return [str(len(open_pdf(path).pages)) for path in paths]

        def finished(counts: List[str]) -> None:
            self.files += paths
            self.counts += counts
            self.saved, self.message = None, ("blank", {})
            self.app.after_idle(self.rebuild)  # the Clear button appears

        self.app.run(count_pages, finished)

    def clear(self) -> None:
        self.setup_files()
        self.rebuild()

    def setup_files(self) -> None:
        self.files, self.counts, self.saved, self.message = [], [], None, ("blank", {})

    def rows(self) -> list:
        return [((path, count), False) for path, count in zip(self.files, self.counts)]

    def move(self, step: int) -> None:
        """Move the selected PDF up or down the merge order."""
        chosen = self.table.selection()
        if not chosen:
            self.say("select_row")
            return
        old = self.table.index(chosen[0])
        new = old + step
        if 0 <= new < len(self.files):
            for items in (self.files, self.counts):
                items[old], items[new] = items[new], items[old]
            self.update()
            self.table.selection_set(self.table.get_children()[new])

    def actions(self) -> list:
        enough = len(self.files) >= (2 if self.job == "merge" else 1)
        actions = [("go", self.text(f"pdf_go_{self.job}"), self.go, "primary", enough)]
        if self.job == "merge":
            actions.append(("up", self.text("move_up"), lambda: self.move(-1), "plain", len(self.files) > 1))
            actions.append(("down", self.text("move_down"), lambda: self.move(1), "plain", len(self.files) > 1))
        actions.append(("open", self.text("open"), self.open_result, "plain", bool(self.saved)))
        return actions

    def open_result(self) -> None:
        open_folder(self.saved if os.path.isdir(self.saved) else os.path.dirname(self.saved))

    def go(self) -> None:
        from ...commands import pdf_tools

        files, pages, angle, job = list(self.files), self.pages.get(), int(self.angle), self.job
        if job == "pages" and not pages.strip():
            self.say("type_pages")
            return
        stem = os.path.splitext(files[0])[0]

        def work() -> str:
            if job == "merge":
                return pdf_tools.merge(files, unused_path(os.path.join(os.path.dirname(files[0]), "merged.pdf")))
            if job == "split":
                output = unused_path(f"{stem} pages")
                pdf_tools.split(files[0], output)
                return output
            if job == "pages":
                return pdf_tools.pick_pages(files[0], pages, unused_path(f"{stem} (pages).pdf"))
            return pdf_tools.rotate(files[0], angle, unused_path(f"{stem} (rotated).pdf"), pages)

        def finished(saved: str) -> None:
            self.saved = saved
            self.message = ("pdf_done", {"name": os.path.basename(saved)})

        self.app.run(work, finished)


class TablesPage(Page):
    key = "tables"
    columns = (("file", 600),)

    def setup(self) -> None:
        self.target = "xlsx"

    def reset(self) -> None:
        super().reset()
        self.found: List[str] = []
        self.saved: Optional[str] = None

    def options(self, card) -> None:
        line = self.line(card)
        self.label(line, self.text("save_as")).pack(side=self.app.start)
        formats = {"xlsx": "Excel (.xlsx)", "csv": "CSV (.csv)"}
        self.menu(line, formats, self.target, lambda value: setattr(self, "target", value))

    def opened(self) -> None:
        from ...commands.table_merger import list_tables

        if self.app.folder and not self.saved:
            self.found = list_tables(self.app.folder)
            self.message = ("tables_found", {"count": len(self.found)})
            self.update()

    def rows(self) -> list:
        return [((name,), False) for name in self.found]

    def actions(self) -> list:
        return [
            ("go", self.text("tables_go"), self.go, "primary", bool(self.found)),
            ("open", self.text("open"), lambda: open_folder(os.path.dirname(self.saved)), "plain", bool(self.saved)),
        ]

    def go(self) -> None:
        from ...commands.table_merger import merge_tables

        folder, target = self.app.folder, self.target
        # In a subfolder, so the result is never merged into the next result.
        output_dir = os.path.join(folder, self.text("tables_folder"))

        def work() -> tuple:
            os.makedirs(output_dir, exist_ok=True)
            output = unused_path(os.path.join(output_dir, f"merged.{target}"))
            return (output, *merge_tables(folder, output))

        def finished(result: tuple) -> None:
            self.saved, used, rows = result
            self.message = ("tables_done", {"rows": rows, "count": used, "name": os.path.basename(self.saved)})

        self.app.run(work, finished)


class AudioPage(Page):
    key = "audio"
    uses_folder = False
    start_message = "blank"
    columns = (("saved", 600),)

    def setup(self) -> None:
        self.pdf: Optional[str] = None
        self.saved: List[str] = []

    def options(self, card) -> None:
        self.picker(self.line(card), "choose_pdf", self.pdf, "no_pdf", self.choose)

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
        from ...commands.pdf_to_audio import convert

        # MP3 is smaller, but needs ffmpeg. WAV works on every computer.
        audio_format = "mp3" if shutil.which("ffmpeg") else "wav"
        pdf = self.pdf
        target = unused_path(f"{os.path.splitext(pdf)[0]}.{audio_format}")

        def finished(_result) -> None:
            self.saved.append(target)
            self.message = ("audio_done", {"name": os.path.basename(target)})

        self.app.run(lambda: convert(pdf, target, audio_format), finished)
