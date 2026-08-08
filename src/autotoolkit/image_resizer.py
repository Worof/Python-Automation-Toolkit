"""Batch-resize images in a directory, preserving aspect ratio."""

from __future__ import annotations

import argparse
import os
from typing import List, Optional

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".tif", ".bmp", ".webp")


def resize_image(image, max_dimension: int):
    """Return a resized copy of a PIL Image, longest side == max_dimension."""
    width, height = image.size
    if width <= max_dimension and height <= max_dimension:
        return image
    if width > height:
        height = int((max_dimension / width) * height)
        width = max_dimension
    else:
        width = int((max_dimension / height) * width)
        height = max_dimension
    return image.resize((width, height))


def resize_directory(source_dir: str, output_dir: str, max_dimension: int) -> List[str]:
    """Resize every image in source_dir into output_dir. Returns filenames processed."""
    from PIL import Image  # imported lazily so the rest of the package works without Pillow installed

    os.makedirs(output_dir, exist_ok=True)
    processed = []
    for filename in sorted(os.listdir(source_dir)):
        if not filename.lower().endswith(IMAGE_EXTENSIONS):
            continue
        src_path = os.path.join(source_dir, filename)
        with Image.open(src_path) as image:
            resized = resize_image(image, max_dimension)
            resized.save(os.path.join(output_dir, filename))
        processed.append(filename)
        print(f"resized: {filename}")
    return processed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Batch-resize images to fit within a max dimension.")
    parser.add_argument("--size", type=int, help="Max width/height in pixels (prompted if omitted)")
    parser.add_argument("--source", default=".", help="Directory of images to resize (default: cwd)")
    parser.add_argument("--output", help="Output directory (prompted if omitted)")
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    size = args.size or int(input("Enter the max image dimension in pixels: "))
    output_dir = args.output or input("Enter the output folder path: ")

    processed = resize_directory(args.source, output_dir, size)
    print("----------------------------------------------")
    print(f"Done. Resized {len(processed)} image(s) into '{output_dir}'.")


if __name__ == "__main__":
    main()
