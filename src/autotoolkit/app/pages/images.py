"""Tools for pictures."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog
from typing import List, Optional

import customtkinter as ctk

from .. import window as ui
from ..system import open_folder
from .base import Page, whole_number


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
        from ...commands.image_resizer import resize_directory

        size = whole_number(self.longest.get())
        if not size:
            self.message = ("number", {})
            self.update()
            return
        folder, output = self.app.folder, self.output()

        def finished(made: List[str]) -> None:
            self.made = made
            self.message = ("images_done", {"count": len(made)}) if made else ("images_none", {})

        self.app.run(lambda: resize_directory(folder, output, size), finished)


class ConvertPage(Page):
    key = "convert"
    columns = (("saved", 600),)

    def setup(self) -> None:
        self.target = "jpg"

    def reset(self) -> None:
        super().reset()
        self.made: List[str] = []

    def options(self, card) -> None:
        line = self.line(card)
        self.label(line, self.text("convert_to")).pack(side=self.app.start)
        formats = {"jpg": "JPG", "png": "PNG", "webp": "WebP", "pdf": self.text("one_pdf")}
        self.menu(line, formats, self.target, lambda value: setattr(self, "target", value))

    def output(self) -> str:
        return os.path.join(self.app.folder or "", self.text("convert_folder"))

    def opened(self) -> None:
        if self.app.folder and not self.made:
            self.say("saved_in", folder=self.output())

    def rows(self) -> list:
        return [((name,), False) for name in self.made]

    def actions(self) -> list:
        return [
            ("go", self.text("convert_go"), self.go, "primary", bool(self.app.folder)),
            ("open", self.text("open"), lambda: open_folder(self.output()), "plain", bool(self.made)),
        ]

    def go(self) -> None:
        from ...commands.image_converter import convert_images

        folder, output, target = self.app.folder, self.output(), self.target

        def finished(made: List[str]) -> None:
            self.made = made
            self.message = ("convert_done", {"count": len(made)}) if made else ("convert_none", {})

        self.app.run(lambda: convert_images(folder, output, target), finished)


class WatermarkPage(Page):
    key = "watermark"
    columns = (("saved", 600),)

    def setup(self) -> None:
        self.logo: Optional[str] = None
        self.position = "bottom-right"
        self.numbers = {
            "logo_size": tk.StringVar(self.app, "20"),
            "opacity": tk.StringVar(self.app, "80"),
            "quality": tk.StringVar(self.app, "80"),
        }

    def reset(self) -> None:
        super().reset()
        self.made: List[str] = []

    def options(self, card) -> None:
        self.picker(self.line(card), "choose_logo", self.logo, "no_logo", self.choose_logo)
        line = self.line(card)
        self.label(line, self.text("position")).pack(side=self.app.start)
        places = ("bottom-right", "bottom-left", "top-right", "top-left", "center")
        self.menu(line, {place: self.text(place) for place in places}, self.position, self.set_position, 150)
        line = self.line(card)
        for key, variable in self.numbers.items():
            self.field(line, key, variable, 56)

    def set_position(self, value: str) -> None:
        self.position = value

    def choose_logo(self) -> None:
        path = filedialog.askopenfilename(parent=self.app, filetypes=[("PNG, JPG, WebP", "*.png *.jpg *.jpeg *.webp")])
        if path:
            self.logo = os.path.normpath(path)
            self.rebuild()

    def output(self) -> str:
        return os.path.join(self.app.folder or "", self.text("watermark_folder"))

    def opened(self) -> None:
        if self.app.folder and not self.made:
            self.say("saved_in", folder=self.output())

    def rows(self) -> list:
        return [((name,), False) for name in self.made]

    def actions(self) -> list:
        return [
            ("go", self.text("watermark_go" if self.logo else "compress_go"), self.go, "primary", bool(self.app.folder)),
            ("open", self.text("open"), lambda: open_folder(self.output()), "plain", bool(self.made)),
        ]

    def go(self) -> None:
        from ...commands.watermark import watermark_directory

        values = [whole_number(variable.get()) for variable in self.numbers.values()]
        if not all(value and value <= 100 for value in values):
            self.say("percent")
            return
        size, opacity, quality = values
        folder, output, logo, position = self.app.folder, self.output(), self.logo, self.position

        def finished(made: List[str]) -> None:
            self.made = made
            self.message = ("watermark_done", {"count": len(made)}) if made else ("images_none", {})

        self.app.run(lambda: watermark_directory(folder, output, logo, position, size, opacity, quality), finished)


class TextPage(Page):
    """Text from images."""

    key = "read_text"
    uses_folder = False
    start_message = "blank"

    def setup(self) -> None:
        self.source: Optional[str] = None
        self.found = ""
        self.text_language = self.app.language

    def options(self, card) -> None:
        self.picker(self.line(card), "choose_image", self.source, "no_image", self.choose)
        line = self.line(card)
        self.label(line, self.text("text_language")).pack(side=self.app.start)
        languages = {"en": self.text("english"), "ar": self.text("arabic")}
        self.menu(line, languages, self.text_language, lambda value: setattr(self, "text_language", value), 130)

    def choose(self) -> None:
        kinds = "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.heic *.pdf"
        path = filedialog.askopenfilename(parent=self.app, filetypes=[(self.text("images_or_pdf"), kinds)])
        if path:
            self.set_source(path)

    def set_source(self, path: str) -> None:
        self.source, self.found, self.message = os.path.normpath(path), "", ("blank", {})
        self.rebuild()

    def results(self, parent) -> None:
        self.table = None
        self.answer = ctk.CTkTextbox(
            parent,
            corner_radius=12,
            border_width=1,
            border_color=ui.BORDER,
            fg_color=ui.CARD,
            text_color=ui.INK,
            font=self.app.font(14),
            wrap="word",
        )
        self.answer.pack(fill="both", expand=True, pady=(14, 0))

    def update(self) -> None:
        super().update()
        self.answer.delete("1.0", "end")
        self.answer.insert("1.0", self.found)
        self.answer.tag_config("side", justify="right" if self.text_language == "ar" else "left")
        self.answer.tag_add("side", "1.0", "end")

    def actions(self) -> list:
        return [
            ("go", self.text("read_text_go"), self.go, "primary", bool(self.source)),
            ("copy", self.text("copy_text"), self.copy, "plain", bool(self.found)),
        ]

    def copy(self) -> None:
        # Take it from the box, so corrections typed there are included.
        text = self.answer.get("1.0", "end").strip()
        self.app.clipboard_clear()
        self.app.clipboard_append(text)
        self.status.configure(text=self.text("copied"))

    def go(self) -> None:
        from ...commands.image_text import read_text

        source, language = self.source, self.text_language

        def finished(text: str) -> None:
            self.found = text
            self.message = ("read_text_done" if text else "read_text_none", {})

        self.app.run(lambda: read_text(source, language), finished)
