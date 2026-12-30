"""The frame around every page: sidebar, language, shared folder, background work."""

from __future__ import annotations

import gc
import os
import queue
import re
import threading
from tkinter import ttk
from typing import Callable, Optional

import customtkinter as ctk
from PIL import ImageTk

from .._common import collect_warnings, require_safe_directory
from .icons import draw_icon, draw_logo
from .texts import TEXTS

# (light, dark)
BACKGROUND = ("#F3F5F9", "#12161F")
CARD = ("#FFFFFF", "#1B212D")
BORDER = ("#DDE2EB", "#2C3444")
INK = ("#182033", "#EEF1F7")
MUTED = ("#59637A", "#9BA6BC")
ACCENT = ("#2457D6", "#3D6FEB")
ACCENT_HOVER = ("#1C46B0", "#5583F2")
DANGER = ("#B3261E", "#C93A31")
DANGER_HOVER = ("#8F1D17", "#DB5048")
SIDEBAR = ("#172341", "#0C1019")
SIDEBAR_ACTIVE = ("#2B3C68", "#222B3F")
SIDEBAR_TEXT = "#D5DCEC"

GROUPS = [
    ("group_files", ["organize", "rename", "duplicates", "disk"]),
    ("group_convert", ["images", "audio"]),
    ("group_network", ["ports", "web"]),
]


class App(ctk.CTk):
    def __init__(self, language: str = "en", folder: Optional[str] = None) -> None:
        super().__init__(fg_color=BACKGROUND)
        from .pages import PAGES

        self.language = language
        self.folder: Optional[str] = None
        self.busy = False
        # Python frees unused objects on whichever thread is running. If that is the
        # worker, freeing old widgets makes it wait for the window, a second at a
        # time. So switch that off and do it on this thread instead (see tidy).
        gc.disable()
        self.results: queue.Queue = queue.Queue()
        self.title("Auto Toolkit")
        self.geometry("1040x700")
        self.minsize(900, 600)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.logo = ImageTk.PhotoImage(draw_logo(64), master=self)
        # CustomTkinter sets its own icon shortly after start-up; ours goes last.
        self.after(300, lambda: self.iconphoto(True, self.logo))

        self.pages = {key: page(self) for key, page in PAGES.items()}
        self.page = self.pages["organize"]
        self.build()
        if folder:
            self.set_folder(folder)

    # Language and style

    @property
    def rtl(self) -> bool:
        return self.language == "ar"

    @property
    def start(self) -> str:
        return "right" if self.rtl else "left"

    @property
    def end(self) -> str:
        return "left" if self.rtl else "right"

    @property
    def anchor(self) -> str:
        return "e" if self.rtl else "w"

    def gap(self, before: int = 0, after: int = 0) -> tuple:
        """Horizontal padding in reading direction."""
        return (after, before) if self.rtl else (before, after)

    def text(self, key: str, **values) -> str:
        text = TEXTS[self.language][key].format(**values)
        if self.language == "en" and values.get("count") == 1:
            text = re.sub(r"\b1 ((?:extra |smaller |open )?)(file|port)s\b", r"1 \1\2", text)
            text = re.sub(r"\b1 ((?:extra |smaller )?)copies\b( are)?", lambda m: f"1 {m[1]}copy" + (" is" if m[2] else ""), text)
        return text

    def font(self, size: int = 14, weight: str = "normal") -> ctk.CTkFont:
        return ctk.CTkFont("Segoe UI" if os.name == "nt" else None, size, weight)

    def pick(self, color: tuple) -> str:
        """The light or dark variant, for widgets CustomTkinter doesn't style."""
        return color[1] if ctk.get_appearance_mode() == "Dark" else color[0]

    def style_table(self) -> None:
        style = ttk.Style(self)
        style.theme_use("default")
        font = (self.font().cget("family"), 11)
        style.configure(
            "Tool.Treeview",
            background=self.pick(CARD),
            fieldbackground=self.pick(CARD),
            foreground=self.pick(INK),
            borderwidth=0,
            rowheight=round(30 * self._get_window_scaling()),
            font=font,
        )
        style.configure(
            "Tool.Treeview.Heading",
            background=self.pick(BACKGROUND),
            foreground=self.pick(MUTED),
            relief="flat",
            padding=(4, 7),
            font=(*font, "bold"),
        )
        style.map("Tool.Treeview.Heading", background=[("active", self.pick(BACKGROUND))])
        style.map("Tool.Treeview", background=[("selected", self.pick(ACCENT))], foreground=[("selected", "#FFFFFF")])
        style.layout("Tool.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    # Layout

    def build(self) -> None:
        """Create every widget. Called again to switch language and direction."""
        for child in self.winfo_children():
            child.destroy()
        self.style_table()

        sidebar = ctk.CTkFrame(self, width=216, corner_radius=0, fg_color=SIDEBAR)
        sidebar.pack(side=self.start, fill="y")
        sidebar.pack_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=18, pady=(20, 8))
        logo = draw_logo(64)
        ctk.CTkLabel(brand, text="", image=ctk.CTkImage(logo, size=(30, 30))).pack(side=self.start)
        ctk.CTkLabel(brand, text="Auto Toolkit", font=self.font(17, "bold"), text_color="#FFFFFF").pack(
            side=self.start, padx=10
        )

        self.nav = {}
        for group, keys in GROUPS:
            ctk.CTkLabel(
                sidebar, text=self.text(group), font=self.font(12), text_color="#93A0BD", anchor=self.anchor, height=20
            ).pack(fill="x", padx=22, pady=(12, 2))
            for key in keys:
                image = ctk.CTkImage(draw_icon(key, 80, SIDEBAR_TEXT), size=(20, 20))
                button = ctk.CTkButton(
                    sidebar,
                    text=self.text(key),
                    image=image,
                    compound=self.start,
                    anchor=self.anchor,
                    height=38,
                    corner_radius=8,
                    font=self.font(14),
                    text_color=SIDEBAR_TEXT,
                    text_color_disabled=SIDEBAR_TEXT,
                    fg_color="transparent",
                    hover_color=SIDEBAR_ACTIVE,
                    command=lambda key=key: self.show(key),
                )
                button.pack(fill="x", padx=12, pady=1)
                self.nav[key] = button

        self.switch_button = ctk.CTkButton(
            sidebar,
            text=self.text("switch"),
            height=34,
            corner_radius=8,
            font=self.font(13),
            text_color=SIDEBAR_TEXT,
            text_color_disabled=SIDEBAR_TEXT,
            fg_color="transparent",
            hover_color=SIDEBAR_ACTIVE,
            border_width=1,
            border_color="#3A4B75",
            command=self.switch_language,
        )
        self.switch_button.pack(side="bottom", fill="x", padx=16, pady=16)

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(side=self.start, fill="both", expand=True, padx=28, pady=22)
        self.show(self.page.key)

    def tidy(self) -> None:
        """Free old widgets. Runs on the window's thread, just before each background job."""
        gc.collect()

    def show(self, key: str) -> None:
        if self.busy:
            return
        self.page = self.pages[key]
        for name, button in self.nav.items():
            button.configure(fg_color=SIDEBAR_ACTIVE if name == key else "transparent")
        for child in self.content.winfo_children():
            child.destroy()
        self.page.build(self.content)
        self.page.opened()

    def switch_language(self) -> None:
        self.language = "en" if self.rtl else "ar"
        self.build()

    # The folder every file tool works on

    def set_folder(self, folder: str) -> None:
        for page in self.pages.values():
            page.reset()
        try:
            require_safe_directory(folder)
            self.folder = os.path.normpath(os.path.abspath(folder))
        except SystemExit:
            self.folder = None
            self.page.message = ("unsafe", {})
        self.page.update()
        if self.folder:
            self.page.opened()

    # Background work

    def run(self, work: Callable, finished: Callable) -> None:
        """Do work on another thread, then call finished(result) on this one."""
        if self.busy:
            return
        self.busy = True
        self.page.update()
        self.tidy()

        def worker() -> None:
            with collect_warnings() as notes:
                try:
                    self.results.put((finished, work(), None, notes))
                except (Exception, SystemExit) as e:  # shown in the window instead
                    self.results.put((finished, None, e, notes))

        threading.Thread(target=worker).start()
        self.after(20, self._check_results)

    def _check_results(self) -> None:
        try:
            finished, result, error, notes = self.results.get_nowait()
        except queue.Empty:
            self.after(50, self._check_results)
            return
        self.busy = False
        self.page.notes = list(notes)
        if error is None:
            finished(result)
        else:
            self.page.message = ("error", {"error": str(error) or type(error).__name__})
        self.page.update()

    def destroy(self) -> None:
        super().destroy()
        gc.enable()

    def close(self) -> None:
        if not self.busy:  # never quit halfway through moving files
            self.destroy()


