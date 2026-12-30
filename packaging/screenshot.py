"""Save pictures of the app in each language, using made-up sample files.

Usage: python packaging/screenshot.py OUTPUT_FOLDER
"""

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

from PIL import ImageGrab

from autotoolkit.app import App
from autotoolkit.app_texts import TEXTS

SAMPLES = ["CV 2026.pdf", "archive.zip", "brand logo.png", "budget.xlsx", "photo.jpg", "song.mp3", "قائمة المهام.docx"]

output = Path(sys.argv[1])
output.mkdir(parents=True, exist_ok=True)
for language in TEXTS:
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary, "Desktop")
        for already_there in ("Images", "صور"):
            (folder / already_there).mkdir(parents=True)
            (folder / already_there / "photo.jpg").touch()
        for name in SAMPLES:
            (folder / name).touch()

        root = tk.Tk()
        root.geometry("720x520+40+40")
        root.attributes("-topmost", True)
        app = App(root, language, str(folder))
        app_ready = time.monotonic() + 2
        while app.busy or time.monotonic() < app_ready:
            root.update()
            time.sleep(0.01)
        x, y = root.winfo_rootx(), root.winfo_rooty()
        ImageGrab.grab((x, y, x + root.winfo_width(), y + root.winfo_height())).save(output / f"app-{language}.png")
        root.destroy()
