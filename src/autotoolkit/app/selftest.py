"""Run every tool through the real window. Used to check the finished .exe."""

from __future__ import annotations

import http.server
import os
import tempfile
import threading
import time
import traceback
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..commands import auto_tidy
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


remarks: list = []  # what this computer could and could not test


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


def _new_tools(app: App, folder: Path) -> None:
    work = folder / "work"
    work.mkdir()
    Image.new("RGB", (300, 200), "white").save(work / "a.png")
    (work / "one.csv").write_text("Name,Phone\nMona,0100\n", encoding="utf-8")
    (work / "two.csv").write_text("Phone,Name\n0111,Omar\n", encoding="utf-8")
    app.set_folder(str(work))
    wait(app)

    app.show("convert")
    click(app, "go")
    _expect(app, app.page.made == ["a.jpg"], "convert images")
    app.page.target = "pdf"
    click(app, "go")
    _expect(app, app.page.made == ["images.pdf"], "images to PDF")

    app.show("watermark")
    app.page.logo = str(work / "a.png")
    (work / "b.jpg").write_bytes((Path(app.pages["convert"].output(), "a.jpg")).read_bytes())
    click(app, "go")
    _expect(app, app.page.made == ["b.jpg"], "logo and compress")

    app.show("tables")
    wait(app)
    click(app, "go")
    _expect(app, app.page.message[0] == "tables_done" and os.path.getsize(app.page.saved) > 0, "merge tables")

    app.show("find_text")
    app.page.words.set("mona")
    click(app, "go")
    # In one.csv and in the merged workbook.
    _expect(app, len(app.page.matches) == 2, "find in files")

    app.show("backup")
    with tempfile.TemporaryDirectory() as drive:
        app.page.set_destination(drive)
        click(app, "check")
        click(app, "go")
        _expect(app, Path(drive, "work", "one.csv").exists(), "backup")

    pdf = Path(app.pages["convert"].output(), "images.pdf")
    app.show("pdf")
    app.page.add([str(pdf), str(pdf)])
    wait(app)
    app.update()
    click(app, "go")
    _expect(app, app.page.saved is not None and app.page.saved.endswith("merged.pdf"), "merge PDFs")
    for job, pages in (("split", ""), ("pages", "1, 1"), ("rotate", "")):
        app.page.set_job(job)
        app.page.add([str(pdf.parent / "merged.pdf")])
        wait(app)
        app.update()
        app.page.pages.set(pages)
        click(app, "go")
        _expect(app, app.page.saved is not None, f"PDF: {job}")

    _read_text(app, work)
    if os.name == "nt":
        app.show("tidy")
        app.page.days.set("0")
        click(app, "go")
        _expect(app, app.page.message[0] == "tidy_on", "turn on auto-tidy")
        _run_schedule_now(work)
        click(app, "stop")
        _expect(app, app.page.message[0] == "tidy_off", "turn off auto-tidy")
        _expect(app, not any(s["folder"] == str(work) for s in auto_tidy.list_schedules()), "forget the schedule")


def _run_schedule_now(folder: Path) -> None:
    """Ask Windows to start the scheduled run, and see whether it tidies the folder."""
    waiting = folder / "one.csv"
    auto_tidy._check(auto_tidy._schtasks("/Run", "/TN", auto_tidy._task_name(str(folder))))
    deadline = time.monotonic() + 60
    while waiting.exists() and time.monotonic() < deadline:
        time.sleep(0.5)
    remarks.append(f"auto-tidy: Windows {'did not run' if waiting.exists() else 'ran'} the schedule")
    time.sleep(1)  # let it finish writing its undo history


def _read_text(app: App, folder: Path) -> None:
    picture = Image.new("RGB", (900, 200), "white")
    ImageDraw.Draw(picture).text((40, 50), "Invoice total 2750", fill="black", font=ImageFont.load_default(72))
    picture.save(folder / "scan.png")
    app.show("read_text")
    app.page.text_language = "en"
    app.page.set_source(str(folder / "scan.png"))
    click(app, "go")
    error = str(app.page.message[1].get("error", ""))
    if "Add English" in error or "Tesseract is needed" in error:
        remarks.append(f"text from images: not tested, {error}")
        return
    _expect(app, "2750" in app.page.found, f"text from images, found {app.page.found!r}")
    remarks.append(f"text from images: read {app.page.found!r}")


def _expect(app: App, condition: bool, step: str) -> None:
    if not condition or app.crashed:
        key, values = app.page.message
        raise SystemExit(f"self-test failed: {step} [{key} {values} {app.page.notes}]")


def run() -> None:
    """Run the test, and leave a report for builds, where nothing printed is seen."""
    report = "self-test passed"
    remarks.clear()
    try:
        _run()
        report = "\n".join([report, *remarks])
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
        _expect(app, True, "no unexpected errors")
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

    _new_tools(app, folder)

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
