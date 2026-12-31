"""Copy the text out of images, screenshots and scanned PDFs.

Uses the text recognition built into Windows, or Tesseract elsewhere. Both
work offline.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
from typing import Iterator, List, Optional

from .._common import atomic_path
from .image_converter import open_upright, without_transparency

LANGUAGES = {"en": "eng", "ar": "ara"}
NAMES = {"en": "English", "ar": "Arabic"}


def read_text(path: str, language: str = "en") -> str:
    """Return the text in an image, or in every page of a PDF."""
    if language not in LANGUAGES:
        raise ValueError(f"choose one of: {', '.join(LANGUAGES)}")
    recognize = _recognize_on_windows if os.name == "nt" else _recognize_with_tesseract
    pages = [recognize(_enlarge(image), language).strip() for image in _pages(path)]
    return "\n\n".join(page for page in pages if page)


def _pages(path: str) -> Iterator[object]:
    if not path.lower().endswith(".pdf"):
        yield without_transparency(open_upright(path))
        return
    import pypdfium2

    document = pypdfium2.PdfDocument(path)
    try:
        for number in range(len(document)):
            page = document[number]
            image = page.render(scale=200 / 72).to_pil().convert("RGB")  # 200 dots per inch
            page.close()
            yield image
    finally:
        document.close()


def _enlarge(image):
    """Small screenshots are read far more accurately at twice the size."""
    from PIL import Image

    longest = max(image.size)
    if longest < 1500:
        return image.resize((image.width * 2, image.height * 2), Image.LANCZOS)
    if longest > 9000:  # Windows refuses images over 10,000 pixels
        image = image.copy()
        image.thumbnail((9000, 9000), Image.LANCZOS)
    return image


def _recognize_on_windows(image, language: str) -> str:
    import asyncio

    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    installed = [one for one in OcrEngine.available_recognizer_languages if one.language_tag.lower().startswith(language)]
    if not installed:
        raise RuntimeError(
            f"Windows can't read {NAMES[language]} text yet. Add {NAMES[language]} in "
            "Settings > Time & language > Language & region, then try again."
        )
    engine = OcrEngine.try_create_from_language(installed[0])
    writer = DataWriter()
    writer.write_bytes(image.convert("RGBA").tobytes("raw", "BGRA"))
    bitmap = SoftwareBitmap.create_copy_from_buffer(
        writer.detach_buffer(), BitmapPixelFormat.BGRA8, image.width, image.height
    )

    async def recognize():
        return await engine.recognize_async(bitmap)

    return "\n".join(line.text for line in asyncio.run(recognize()).lines)


def _recognize_with_tesseract(image, language: str) -> str:
    if not shutil.which("tesseract"):
        raise RuntimeError("Tesseract is needed to read text from images. Install it with your package manager.")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "page.png")
        image.save(path)
        result = subprocess.run(
            ["tesseract", path, "stdout", "-l", LANGUAGES[language]], capture_output=True, encoding="utf-8", errors="replace"
        )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "Tesseract failed")
    return result.stdout


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Copy the text out of an image or scanned PDF.")
    parser.add_argument("file", help="Image or PDF")
    parser.add_argument("--language", choices=list(LANGUAGES), default="en", help="Language of the text (default: en)")
    parser.add_argument("--output", help="Save to this text file instead of printing")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    if not os.path.isfile(args.file):
        raise SystemExit(f"The file {args.file} was not found.")
    if args.output and os.path.exists(args.output):
        raise SystemExit(f"{args.output} already exists. Choose another name with --output.")
    try:
        text = read_text(args.file, args.language)
    except ModuleNotFoundError as e:
        raise SystemExit(f"read-text is missing '{e.name}'. Install what it needs with: pip install Pillow pillow-heif pypdfium2")
    except Exception as e:  # images, PDFs and recognition each fail in their own way
        raise SystemExit(f"Can't read {args.file}: {e}")
    if not text:
        raise SystemExit("No text was found.")
    if args.output:
        with atomic_path(args.output) as temporary:
            with open(temporary, "w", encoding="utf-8") as f:
                f.write(text)
        print(f"Saved to {args.output}")
    else:
        print(text)


if __name__ == "__main__":
    main()
