"""Convert a folder of images to another format, or join them into one PDF."""

from __future__ import annotations

import argparse
import os
from typing import List, Optional

from .._common import atomic_path, require_directory, unused_path, warn

FORMATS = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP", "pdf": "PDF"}
READABLE = (".png", ".jpg", ".jpeg", ".jfif", ".gif", ".tif", ".tiff", ".bmp", ".webp", ".heic", ".heif", ".avif", ".ico")


def open_upright(path: str):
    """Open an image fully, turned the way phones mean it to be seen."""
    from PIL import Image, ImageOps

    if path.lower().endswith((".heic", ".heif")):
        import pillow_heif

        pillow_heif.register_heif_opener()
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image)


def without_transparency(image):
    """JPEG and PDF can't be see-through, so put the picture on white."""
    from PIL import Image

    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        image = image.convert("RGBA")
        white = Image.new("RGBA", image.size, "white")
        white.alpha_composite(image)
        return white.convert("RGB")
    return image.convert("RGB")


def list_images(folder: str) -> List[str]:
    return [name for name in sorted(os.listdir(folder)) if name.lower().endswith(READABLE)]


def convert_images(source_dir: str, output_dir: str, target: str, quality: int = 90) -> List[str]:
    """Convert every image. Returns the names of the new files."""
    import PIL  # noqa: F401  (fail now rather than once per image)

    if target not in FORMATS:
        raise ValueError(f"choose one of: {', '.join(FORMATS)}")
    if target == "pdf":
        return _images_to_pdf(source_dir, output_dir)

    saved = []
    for name in list_images(source_dir):
        stem, extension = os.path.splitext(name)
        if {".jpeg": ".jpg", ".jfif": ".jpg"}.get(extension.lower(), extension.lower()) == f".{target}":
            continue  # already in that format
        try:
            image = open_upright(os.path.join(source_dir, name))
            if target == "jpg":
                image = without_transparency(image)
            elif image.mode not in ("RGB", "RGBA", "L", "LA"):
                image = image.convert("RGBA" if "transparency" in image.info else "RGB")
            os.makedirs(output_dir, exist_ok=True)
            output = unused_path(os.path.join(output_dir, f"{stem}.{target}"))
            options = {} if target == "png" else {"quality": quality}
            if image.info.get("icc_profile"):
                options["icc_profile"] = image.info["icc_profile"]
            with atomic_path(output) as temporary:
                image.save(temporary, format=FORMATS[target], **options)
        except Exception as e:  # one bad image shouldn't stop the rest
            warn(f"Skipping '{name}': {e}")
            continue
        saved.append(os.path.basename(output))
    return saved


def _images_to_pdf(source_dir: str, output_dir: str) -> List[str]:
    """One page per image, in name order."""
    import io

    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for name in list_images(source_dir):
        try:
            # Page by page, so a folder of large photos never has to fit in memory at once.
            page = io.BytesIO()
            without_transparency(open_upright(os.path.join(source_dir, name))).save(page, "PDF", resolution=150, quality=90)
            writer.append(PdfReader(page))
        except Exception as e:
            warn(f"Skipping '{name}': {e}")
    if not writer.pages:
        return []
    os.makedirs(output_dir, exist_ok=True)
    output = unused_path(os.path.join(output_dir, "images.pdf"))
    with atomic_path(output) as temporary:
        with open(temporary, "wb") as f:
            writer.write(f)
    return [os.path.basename(output)]


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Convert images to another format, or join them into a PDF.")
    parser.add_argument("source", nargs="?", default=".", help="Folder of images (default: cwd)")
    parser.add_argument("--to", choices=list(FORMATS), default="jpg", help="New format (default: jpg)")
    parser.add_argument("--output", help="Folder for the results (default: 'Converted' inside the source)")
    parser.add_argument("--quality", type=int, default=90, help="1 to 100, for jpg and webp (default: 90)")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    require_directory(args.source)
    if not 1 <= args.quality <= 100:
        raise SystemExit("--quality must be from 1 to 100.")
    output = args.output or os.path.join(args.source, "Converted")
    try:
        saved = convert_images(args.source, output, args.to, args.quality)
    except ModuleNotFoundError as e:
        raise SystemExit(f"convert-images is missing '{e.name}'. Install what it needs with: pip install Pillow pillow-heif pypdf")
    print(f"Done. {len(saved)} file(s) saved in '{output}'.")


if __name__ == "__main__":
    main()
