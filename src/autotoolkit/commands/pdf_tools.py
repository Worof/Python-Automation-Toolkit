"""Merge, split, reorder and rotate PDF pages. The originals are never changed."""

from __future__ import annotations

import argparse
import os
from typing import List, Optional, Sequence

from .._common import atomic_path, unused_path

ANGLES = (90, 180, 270)


def parse_pages(text: str, total: int) -> List[int]:
    """Turn "3, 1, 5-7" into zero-based page numbers, keeping the order given."""
    pages: List[int] = []
    for part in text.replace("،", ",").split(","):
        part = part.strip()
        if not part:
            continue
        first, dash, last = part.partition("-")
        if not first.strip().isdecimal() or (dash and not last.strip().isdecimal()):
            raise ValueError(f"'{part}' is not a page number or range, such as 3 or 5-7")
        start = int(first)
        end = int(last) if dash else start
        if not 1 <= start <= total or not 1 <= end <= total:
            raise ValueError(f"'{part}' is outside this PDF, which has {total} pages")
        step = 1 if end >= start else -1
        pages.extend(range(start - 1, end - 1 + step, step))
    if not pages:
        raise ValueError("no pages were given")
    return pages


def open_pdf(path: str):
    from pypdf import PdfReader

    reader = PdfReader(path)
    # Many PDFs are "locked" with an empty password that every viewer tries.
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError(f"{os.path.basename(path)} needs a password")
    return reader


def _save(writer, output: str) -> str:
    with atomic_path(output) as temporary:
        with open(temporary, "wb") as f:
            writer.write(f)
    return output


def merge(paths: Sequence[str], output: str) -> str:
    """Join PDFs, in the order given, into one file."""
    from pypdf import PdfWriter

    if len(paths) < 2:
        raise ValueError("choose at least two PDFs to merge")
    writer = PdfWriter()
    for path in paths:
        writer.append(open_pdf(path))
    return _save(writer, output)


def split(path: str, output_dir: str) -> List[str]:
    """Save every page as its own PDF. Returns the new files."""
    from pypdf import PdfWriter

    reader = open_pdf(path)
    os.makedirs(output_dir, exist_ok=True)
    digits = len(str(len(reader.pages)))
    saved = []
    for number, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)
        saved.append(_save(writer, unused_path(os.path.join(output_dir, f"page {number:0{digits}}.pdf"))))
    return saved


def pick_pages(path: str, pages: str, output: str) -> str:
    """Save only some pages, in the order given: extract, remove or reorder."""
    from pypdf import PdfWriter

    reader = open_pdf(path)
    writer = PdfWriter()
    for number in parse_pages(pages, len(reader.pages)):
        writer.add_page(reader.pages[number])
    return _save(writer, output)


def rotate(path: str, angle: int, output: str, pages: str = "") -> str:
    """Turn pages clockwise: all of them, or only those listed."""
    from pypdf import PdfWriter

    if angle not in ANGLES:
        raise ValueError("the angle must be 90, 180 or 270")
    reader = open_pdf(path)
    chosen = set(parse_pages(pages, len(reader.pages))) if pages.strip() else set(range(len(reader.pages)))
    writer = PdfWriter()
    writer.append(reader)
    for number in chosen:
        writer.pages[number].rotate(angle)
    return _save(writer, output)


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Merge, split, reorder or rotate PDFs.")
    actions = parser.add_subparsers(dest="action", required=True)

    command = actions.add_parser("merge", help="Join PDFs into one")
    command.add_argument("pdfs", nargs="+")
    command.add_argument("--output", default="merged.pdf")

    command = actions.add_parser("split", help="Save every page as its own PDF")
    command.add_argument("pdf")
    command.add_argument("--output", help="Folder for the pages (default: '<name> pages' next to the PDF)")

    command = actions.add_parser("pages", help="Keep or reorder pages")
    command.add_argument("pdf")
    command.add_argument("pages", help="Such as 3,1,5-7")
    command.add_argument("--output", default="pages.pdf")

    command = actions.add_parser("rotate", help="Turn pages clockwise")
    command.add_argument("pdf")
    command.add_argument("--angle", type=int, choices=ANGLES, default=90)
    command.add_argument("--pages", default="", help="Such as 1,4-6 (default: all)")
    command.add_argument("--output", default="rotated.pdf")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    if args.action != "split" and os.path.exists(args.output):
        raise SystemExit(f"{args.output} already exists. Choose another name with --output.")
    try:
        if args.action == "merge":
            result = merge(args.pdfs, args.output)
        elif args.action == "split":
            result = args.output or f"{os.path.splitext(args.pdf)[0]} pages"
            split(args.pdf, result)
        elif args.action == "pages":
            result = pick_pages(args.pdf, args.pages, args.output)
        else:
            result = rotate(args.pdf, args.angle, args.output, args.pages)
    except ModuleNotFoundError as e:
        raise SystemExit(f"pdf is missing '{e.name}'. Install it with: pip install pypdf")
    except Exception as e:  # damaged PDFs fail in many different ways
        raise SystemExit(f"Can't do that: {e}")
    print(f"Saved to {result}")


if __name__ == "__main__":
    main()
