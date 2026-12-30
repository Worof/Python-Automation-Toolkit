"""Batch-resize images in a directory, preserving aspect ratio."""

from __future__ import annotations

import argparse
import os
import shutil
from typing import List, Optional

from .._common import atomic_path, require_directory, warn

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".webp")


def resize_image(image, max_dimension: int):
    """Return a resized copy of a PIL Image, longest side == max_dimension."""
    width, height = image.size
    if width <= max_dimension and height <= max_dimension:
        return image
    if width > height:
        height = max(1, round(max_dimension * height / width))
        width = max_dimension
    else:
        width = max(1, round(max_dimension * width / height))
        height = max_dimension
    # Palette and 1-bit images can only be resized blockily; convert them first.
    if image.mode == "P":
        image = image.convert("RGBA")
    elif image.mode == "1":
        image = image.convert("L")
    return image.resize((width, height))


def _resize_file(src_path: str, dst_path: str, max_dimension: int) -> None:
    from PIL import Image, ImageOps, ImageSequence

    with Image.open(src_path) as image:
        if max(image.size) <= max_dimension:
            # Already small enough: copy it rather than lose quality re-encoding.
            shutil.copyfile(src_path, dst_path)
            return

        # Some phone JPEGs identify as MPO, which holds extra preview pictures.
        image_format = "JPEG" if image.format == "MPO" else image.format
        options = {"format": image_format}
        if image.info.get("icc_profile"):
            options["icc_profile"] = image.info["icc_profile"]
        if image_format == "JPEG":
            options["quality"] = 90

        if image_format in ("GIF", "WEBP", "PNG") and getattr(image, "is_animated", False):
            frames, durations = [], []
            for frame in ImageSequence.Iterator(image):
                frames.append(resize_image(frame.convert("RGBA"), max_dimension))
                durations.append(frame.info.get("duration", 100))
            options.update(save_all=True, append_images=frames[1:], duration=durations)
            if "loop" in image.info:
                options["loop"] = image.info["loop"]
            if image_format == "GIF":
                options["disposal"] = 2
            frames[0].save(dst_path, **options)
            return

        # Phones store portrait photos sideways plus a rotation tag, and saving
        # drops the tag, so apply the rotation to the pixels first.
        upright = ImageOps.exif_transpose(image)
        resize_image(upright, max_dimension).save(dst_path, **options)


def resize_directory(source_dir: str, output_dir: str, max_dimension: int, overwrite: bool = False) -> List[str]:
    """Resize every image in source_dir into output_dir. Returns filenames processed."""
    import PIL  # noqa: F401  (lazy, so the rest of the package works without Pillow)

    if max_dimension < 1:
        raise ValueError("max_dimension must be at least 1")
    if os.path.realpath(source_dir) == os.path.realpath(output_dir):
        raise ValueError("output folder must differ from the source, or the originals would be overwritten")

    os.makedirs(output_dir, exist_ok=True)
    processed = []
    for filename in sorted(os.listdir(source_dir)):
        if not filename.lower().endswith(IMAGE_EXTENSIONS):
            continue
        src_path = os.path.join(source_dir, filename)
        dst_path = os.path.join(output_dir, filename)
        if os.path.lexists(dst_path) and not overwrite:
            warn(f"Skipping '{filename}': already in the output folder (use --overwrite to replace it).")
            continue
        try:
            with atomic_path(dst_path) as temporary:
                _resize_file(src_path, temporary, max_dimension)
        except Exception as e:  # Pillow raises many types; one bad file shouldn't stop the batch
            warn(f"Skipping '{filename}': {e}")
            continue
        processed.append(filename)
        print(f"resized: {filename}")
    return processed


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Batch-resize images to fit within a max dimension.")
    parser.add_argument("--size", type=int, help="Max width/height in pixels (prompted if omitted)")
    parser.add_argument("--source", default=".", help="Directory of images to resize (default: cwd)")
    parser.add_argument("--output", help="Output directory (prompted if omitted)")
    parser.add_argument("--overwrite", action="store_true", help="Replace images already in the output folder")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    require_directory(args.source)
    try:
        size = args.size if args.size is not None else int(input("Enter the max image dimension in pixels: "))
    except ValueError:
        raise SystemExit("The image size must be a whole number.")
    output_dir = args.output or input("Enter the output folder path: ")

    try:
        processed = resize_directory(args.source, output_dir, size, args.overwrite)
    except ImportError:
        raise SystemExit('resize-images needs Pillow. Install it with: pip install Pillow')
    except (OSError, ValueError) as e:
        raise SystemExit(f"Can't resize images: {e}")
    print("----------------------------------------------")
    print(f"Done. Resized {len(processed)} image(s) into '{output_dir}'.")


if __name__ == "__main__":
    main()
