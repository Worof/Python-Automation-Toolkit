"""Search for words inside documents: PDF, Word, PowerPoint, Excel and text files."""

from __future__ import annotations

import argparse
import os
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from typing import Iterator, List, Optional, Tuple
from xml.etree import ElementTree

from .._common import REPOSITORY_FOLDERS, is_off_limits, require_directory, warn, warn_unreadable

TEXT_FILES = (".txt", ".md", ".rtf", ".log", ".json", ".xml", ".html", ".htm", ".srt")
TABLES = (".csv", ".tsv", ".xlsx", ".xlsm")
SEARCHABLE = (".pdf", ".docx", ".pptx") + TABLES + TEXT_FILES
MAX_BYTES = 200 * 1024 * 1024

_ARABIC_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ـ": None})


@dataclass
class Match:
    path: str
    place: str  # "page 3", "sheet Sales", or ""
    snippet: str


def simplify(text: str) -> str:
    """Make different spellings of the same word equal.

    Ignores capitals, accents and Arabic vowel marks, and treats letters
    people type interchangeably, such as أ and ا, as one.
    """
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.translate(_ARABIC_LETTERS).casefold().split())


def read_parts(path: str) -> Iterator[Tuple[str, str]]:
    """Yield (place, text) for each page, slide or sheet of a document."""
    extension = os.path.splitext(path)[1].lower()
    if extension == ".pdf":
        yield from _read_pdf(path)
    elif extension == ".docx":
        with zipfile.ZipFile(path) as archive:
            for name in ("word/document.xml", "word/footnotes.xml"):
                if name in archive.namelist():
                    yield "", _office_text(archive, name)
    elif extension == ".pptx":
        with zipfile.ZipFile(path) as archive:
            slides = [re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name) for name in archive.namelist()]
            for slide in sorted((s for s in slides if s), key=lambda s: int(s[1])):
                yield f"slide {slide[1]}", _office_text(archive, slide[0])
    elif extension in TABLES:
        from .table_merger import read_tables

        for sheet, rows in read_tables(path):
            text = "\n".join("  ".join(str(value) for value in row if value not in (None, "")) for row in rows)
            yield f"sheet {sheet}" if sheet else "", text
    else:
        with open(path, "rb") as f:
            raw = f.read()
        try:
            yield "", raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
        except UnicodeDecodeError:
            yield "", raw.decode("cp1256", errors="replace")


def _read_pdf(path: str) -> Iterator[Tuple[str, str]]:
    import pypdfium2

    document = pypdfium2.PdfDocument(path)
    try:
        for number in range(len(document)):
            page = document[number]
            text_page = page.get_textpage()
            text = text_page.get_text_bounded()
            text_page.close()
            page.close()
            yield f"page {number + 1}", text
    finally:
        document.close()


def _office_text(archive: zipfile.ZipFile, name: str) -> str:
    """Word and PowerPoint files are zipped XML: join the text of each paragraph."""
    if archive.getinfo(name).file_size > MAX_BYTES:
        raise ValueError("too large to search")
    lines, line = [], []
    for _event, element in ElementTree.iterparse(archive.open(name)):
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "t":
            line.append(element.text or "")
        elif tag in ("tab", "br"):
            line.append(" ")
        elif tag == "p":
            lines.append("".join(line))
            line = []
    return "\n".join(lines + ["".join(line)])


def _snippet(text: str, wanted: str) -> Optional[str]:
    """Return the line holding the words, shortened around them, or None."""
    lines = text.splitlines()
    for number, line in enumerate(lines):
        if wanted in simplify(line):
            position = max(0, simplify(line).index(wanted) - 40)
            shown = " ".join(line.split())
            return ("…" if position else "") + shown[position : position + 140]
        # A phrase can continue on the next line, above all in PDFs.
        both = f"{line} {lines[number + 1]}" if number + 1 < len(lines) else line
        if wanted in simplify(both):
            return " ".join(both.split())[:140]
    return None


def search(folder: str, words: str) -> Tuple[List[Match], int]:
    """Search every document under folder. Returns (matches, documents read)."""
    wanted = simplify(words)
    if not wanted:
        raise ValueError("type a word to look for")
    matches, read = [], 0
    for current, subfolders, filenames in os.walk(folder, onerror=warn_unreadable):
        subfolders[:] = sorted(d for d in subfolders if d not in REPOSITORY_FOLDERS)
        for filename in sorted(filenames):
            path = os.path.join(current, filename)
            if is_off_limits(filename) or not filename.lower().endswith(SEARCHABLE):
                continue
            try:
                if os.path.getsize(path) > MAX_BYTES:
                    raise ValueError("too large to search")
                for place, text in read_parts(path):
                    snippet = _snippet(text, wanted)
                    if snippet:
                        matches.append(Match(path, place, snippet))
                read += 1
            except ModuleNotFoundError:
                raise
            except Exception as e:  # damaged and password-protected files fail in many ways
                warn(f"Skipping '{os.path.relpath(path, folder)}': {e or type(e).__name__}")
    return matches, read


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Search inside PDF, Word, PowerPoint, Excel and text files.")
    parser.add_argument("words", help="Word or phrase to look for")
    parser.add_argument("folder", nargs="?", default=".", help="Folder to search, with its subfolders (default: cwd)")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    require_directory(args.folder)
    try:
        matches, read = search(args.folder, args.words)
    except ModuleNotFoundError as e:
        raise SystemExit(f"find is missing '{e.name}'. Install what it needs with: pip install pypdfium2 openpyxl")
    except ValueError as e:
        raise SystemExit(f"Can't search: {e}")
    for match in matches:
        place = f" ({match.place})" if match.place else ""
        print(f"{match.path}{place}\n    {match.snippet}")
    print(f"\n{len(matches)} match(es) in {read} document(s).")


if __name__ == "__main__":
    main()
