"""Run every tool through the real window. Used to check the finished .exe."""

from __future__ import annotations

import http.server
import os
import tempfile
import threading
import time
import traceback
from pathlib import Path

from PIL import Image

from .system import known_folder
from .window import App

# The smallest useful PDF: one page that says "Hello from Auto Toolkit".
PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 100]/Contents 4 0 R"
    b"/Resources<</Font<</F 5 0 R>>>>>>endobj\n"
    b"4 0 obj<</Length 56>>stream\nBT /F 18 Tf 20 40 Td (Hello from Auto Toolkit) Tj ET    \nendstream endobj\n"
    b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)


class _Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = b'{"hello": "world"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        pass


def wait(app: App, seconds: float = 120) -> None:
    """Keep the window alive until its current job is done."""
    deadline = time.monotonic() + seconds
    while True:
        app.update()
        if not app.busy:
            return
        if time.monotonic() > deadline:
            raise SystemExit("self-test timed out")
        time.sleep(0.01)


def click(app: App, name: str) -> None:
    app.page.buttons[name].invoke()
    wait(app)


def _expect(app: App, condition: bool, step: str) -> None:
    if not condition:
        key, values = app.page.message
        raise SystemExit(f"self-test failed: {step} [{key} {values} {app.page.notes}]")


def run() -> None:
    """Run the test, and leave a report for builds, where nothing printed is seen."""
    report = "self-test passed"
    try:
        _run()
    except BaseException:
        report = traceback.format_exc()
        raise
    finally:
        Path(tempfile.gettempdir(), "autotoolkit-self-test.txt").write_text(report, encoding="utf-8")


def _run() -> None:
    for language in ("en", "ar"):
        app = App(language)
        with tempfile.TemporaryDirectory() as folder:
            _files(app, Path(folder))
        app.destroy()
    if os.name == "nt" and not os.path.isdir(known_folder("Desktop")):
        raise SystemExit("self-test failed: find the Desktop")
    print("self-test passed")


def _files(app: App, folder: Path) -> None:
    note = folder / "note.txt"
    note.write_text("test", encoding="utf-8")
    app.set_folder(str(folder))
    wait(app)
    click(app, "go")
    _expect(app, not note.exists(), "organize")
    click(app, "undo")
    _expect(app, note.exists(), "undo organize")

    app.show("rename")
    wait(app)
    app.page.values["prefix"].set("my ")
    app.page.preview()
    wait(app)
    click(app, "go")
    _expect(app, (folder / "my note.txt").exists(), "rename")
    click(app, "undo")
    _expect(app, note.exists(), "undo rename")

    (folder / "same.txt").write_text("test", encoding="utf-8")
    app.show("duplicates")
    click(app, "go")
    _expect(app, "remove" in app.page.buttons, "find duplicates")

    app.show("disk")
    wait(app)
    _expect(app, len(app.page.largest) >= 2, "disk space")

    Image.new("RGB", (400, 200), "navy").save(folder / "photo.png")
    app.show("images")
    app.page.longest.set("100")
    click(app, "go")
    with Image.open(Path(app.page.output(), "photo.png")) as small:
        _expect(app, small.size == (100, 50), "resize images")

    pdf = folder / "hello.pdf"
    pdf.write_bytes(PDF)
    app.show("audio")
    app.page.set_pdf(str(pdf))
    click(app, "go")
    _expect(app, app.page.message[0] == "audio_done", "PDF to audio")
    _expect(app, os.path.getsize(app.page.saved[-1]) > 1000, "audio has sound in it")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        app.show("ports")
        app.page.host.set("127.0.0.1")
        app.page.first.set(str(port))
        app.page.last.set(str(port))
        click(app, "go")
        _expect(app, app.page.open_ports == [port], "port check")

        app.show("web")
        app.page.address.set(f"http://127.0.0.1:{port}/")
        click(app, "go")
        _expect(app, "world" in app.page.answer.get("1.0", "end"), "web request")
        app.page.save_in(str(folder))
        wait(app)
        _expect(app, (folder / "answer.json").exists(), "save the answer")
    finally:
        server.shutdown()
        server.server_close()
