"""Save pictures of every page in both languages, using made-up sample files.

Usage: python packaging/screenshot.py OUTPUT_FOLDER
"""

import sys
import tempfile
import time
from pathlib import Path

import customtkinter
from PIL import Image, ImageGrab

from autotoolkit.app.texts import TEXTS
from autotoolkit.app.window import App

SAMPLES = ["CV 2026.pdf", "archive.zip", "brand logo.png", "budget.xlsx", "song.mp3", "قائمة المهام.docx"]

output = Path(sys.argv[1])
output.mkdir(parents=True, exist_ok=True)
customtkinter.set_appearance_mode("light")


def settle(app: App, seconds: float) -> None:
    until = time.monotonic() + seconds
    while app.busy or time.monotonic() < until:
        app.update()
        time.sleep(0.01)


for language in TEXTS:
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary, "Desktop")
        for name in ("Images", "صور"):
            (folder / name).mkdir(parents=True)
            (folder / name / "photo.jpg").touch()
        for number, name in enumerate(SAMPLES, start=1):
            (folder / name).write_bytes(bytes([number]) * number * 40_000)
        (folder / "budget copy.xlsx").write_bytes((folder / "budget.xlsx").read_bytes())
        Image.new("RGB", (3000, 2000), "teal").save(folder / "photo.jpg")

        app = App(language, str(folder))
        app.geometry("1080x740+20+20")
        app.attributes("-topmost", True)
        settle(app, 2)
        for key in app.pages:
            app.show(key)
            settle(app, 0.3)
            if key == "rename":
                app.page.values["prefix"].set("2026 ")
            if key in ("duplicates", "images", "convert", "watermark"):
                app.page.go()
            settle(app, 0.7)
            x, y = app.winfo_rootx(), app.winfo_rooty()
            ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(output / f"{language}-{key}.png")
        app.destroy()
