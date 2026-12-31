"""Tools for technical users: open ports and web requests."""

from __future__ import annotations

import os
import socket
import tkinter as tk
from tkinter import filedialog
from typing import Dict, List

import customtkinter as ctk

from .. import window as ui
from .base import Page, readable_size, whole_number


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
        from ...commands.port_scanner import port_scanner

        first, last = whole_number(self.first.get()), whole_number(self.last.get())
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
        from ...commands.api_client import parse_data, parse_headers, send_request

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
        from ...commands.api_client import save_response

        response = self.response

        def finished(path: str) -> None:
            self.message = ("web_saved", {"name": os.path.basename(path)})

        self.app.run(lambda: save_response(response, os.path.join(folder, "answer")), finished)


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
        return f"{content_type}  ·  {readable_size(len(response.content))}"
    return response.text[:200_000]
