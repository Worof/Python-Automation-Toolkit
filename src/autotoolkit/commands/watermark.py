"""Add a logo to a folder of images and make the files smaller."""

from __future__ import annotations

import argparse
import os
from typing import List, Optional

from .._common import atomic_path, require_directory, warn
from .image_converter import open_upright, without_transparency

IMAGES = (".png", ".jpg", ".jpeg", ".webp")
POSITIONS = ("bottom-right", "bottom-left", "top-right", "top-left", "center")


def add_logo(image, logo, position: str = "bottom-right", size: int = 20, opacity: int = 80):
    """Return a copy of image with the logo on it.

    size is the logo's width as a percentage of the image's.
    """
    from PIL import Image

    logo = logo.convert("RGBA")
    # Fit inside the image even when the logo is tall or the picture is a thin strip.
    scale = min(image.width * size / 100 / logo.width, image.height * 0.9 / logo.height)
    logo = logo.resize((max(1, round(logo.width * scale)), max(1, round(logo.height * scale))), Image.LANCZOS)
    logo.putalpha(logo.getchannel("A").point(lambda value: round(value * opacity / 100)))

    margin = round(min(image.size) * 0.03)
    right, bottom = image.width - logo.width - margin, image.height - logo.height - margin
    x, y = {
        "bottom-right": (right, bottom),
        "bottom-left": (margin, bottom),
        "top-right": (right, margin),
        "top-left": (margin, margin),
        "center": ((image.width - logo.width) // 2, (image.height - logo.height) // 2),
    }[position]
    result = image.convert("RGBA")
    result.alpha_composite(logo, (max(0, x), max(0, y)))
    return result


def watermark_directory(
    source_dir: str,
    output_dir: str,
    logo_path: Optional[str] = None,
    position: str = "bottom-right",
    size: int = 20,
    opacity: int = 80,
    quality: int = 80,
) -> List[str]:
    """Process every image into output_dir. Without a logo it only compresses."""
    from PIL import Image

    if os.path.realpath(source_dir) == os.path.realpath(output_dir):
        raise ValueError("output folder must differ from the source, or the originals would be overwritten")
    logo = None
    if logo_path:
        with Image.open(logo_path) as opened:
            logo = opened.convert("RGBA")

    saved = []
    for name in sorted(os.listdir(source_dir)):
        source = os.path.join(source_dir, name)
        if not name.lower().endswith(IMAGES) or (logo_path and os.path.abspath(source) == os.path.abspath(logo_path)):
            continue
        output = os.path.join(output_dir, name)
        if os.path.lexists(output):
            warn(f"Skipping '{name}': already in the output folder.")
            continue
        try:
            image = open_upright(source)
            profile = image.info.get("icc_profile")
            see_through = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
            if logo is not None:
                image = add_logo(image, logo, position, size, opacity)
            options = {"icc_profile": profile} if profile else {}
            if name.lower().endswith((".jpg", ".jpeg")):
                image = without_transparency(image)
                options.update(format="JPEG", quality=quality, optimize=True, progressive=True)
            elif name.lower().endswith(".webp"):
                options.update(format="WEBP", quality=quality)
            else:
                image = image if see_through or logo is None else image.convert("RGB")
                options.update(format="PNG", optimize=True)
            os.makedirs(output_dir, exist_ok=True)
            with atomic_path(output) as temporary:
                image.save(temporary, **options)
                # Some files are already as small as they get. Don't make them bigger.
                if logo is None and os.path.getsize(temporary) >= os.path.getsize(source):
                    with open(source, "rb") as original, open(temporary, "wb") as f:
                        f.write(original.read())
        except Exception as e:  # one bad image shouldn't stop the rest
            warn(f"Skipping '{name}': {e}")
            continue
        saved.append(name)
    return saved


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Add a logo to images and make the files smaller.")
    parser.add_argument("source", nargs="?", default=".", help="Folder of images (default: cwd)")
    parser.add_argument("--logo", help="Logo image, ideally a see-through PNG. Leave out to only compress")
    parser.add_argument("--position", choices=POSITIONS, default="bottom-right")
    parser.add_argument("--size", type=int, default=20, help="Logo width, as a percentage of the image (default: 20)")
    parser.add_argument("--opacity", type=int, default=80, help="1 to 100 (default: 80)")
    parser.add_argument("--quality", type=int, default=80, help="1 to 100, lower is smaller (default: 80)")
    parser.add_argument("--output", help="Folder for the results (default: 'Watermarked' inside the source)")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    require_directory(args.source)
    for option in ("size", "opacity", "quality"):
        if not 1 <= getattr(args, option) <= 100:
            raise SystemExit(f"--{option} must be from 1 to 100.")
    output = args.output or os.path.join(args.source, "Watermarked")
    try:
        saved = watermark_directory(args.source, output, args.logo, args.position, args.size, args.opacity, args.quality)
    except ModuleNotFoundError as e:
        raise SystemExit(f"watermark is missing '{e.name}'. Install it with: pip install Pillow")
    except (OSError, ValueError) as e:
        raise SystemExit(f"Can't do that: {e}")
    print(f"Done. {len(saved)} image(s) saved in '{output}'.")


if __name__ == "__main__":
    main()
