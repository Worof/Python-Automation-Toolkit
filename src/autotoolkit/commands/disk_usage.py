"""Report directory sizes and the largest files in a directory tree."""

from __future__ import annotations

import argparse
import os
from typing import List, Optional, Tuple

from .._common import require_directory, warn_unreadable


def human_readable(num_bytes: float) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} PB"


def scan_directory(root_dir: str) -> Tuple[int, List[Tuple[str, int]], dict]:
    """Walk root_dir once, returning (total_bytes, file_sizes, dir_sizes).

    file_sizes is a list of (path, size) for every file.
    dir_sizes maps each directory path to the total size of everything under it.
    """
    file_sizes: List[Tuple[str, int]] = []

    for dirpath, _dirnames, filenames in os.walk(root_dir, onerror=warn_unreadable):
        for filename in filenames:
            path = os.path.join(dirpath, filename)
            try:
                # lstat: count a symlink as itself, not as the file it points to
                size = os.lstat(path).st_size
            except OSError:
                continue
            file_sizes.append((path, size))

    dir_sizes = _aggregate(root_dir, file_sizes)
    total = sum(size for _, size in file_sizes)
    return total, file_sizes, dir_sizes


def _aggregate(root_dir: str, file_sizes: List[Tuple[str, int]]) -> dict:
    dir_sizes: dict = {}
    for path, size in file_sizes:
        d = os.path.dirname(path)
        while True:
            dir_sizes[d] = dir_sizes.get(d, 0) + size
            if os.path.abspath(d) == os.path.abspath(root_dir) or d in ("", os.sep):
                break
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
    return dir_sizes


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Show directory sizes and the largest files within a tree.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to analyze (default: cwd)")
    parser.add_argument("--top", type=int, default=10, help="Number of largest files/folders to show (default: 10)")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    if args.top < 1:
        raise SystemExit("--top must be at least 1.")
    require_directory(args.directory)

    total, file_sizes, dir_sizes = scan_directory(args.directory)

    print(f"Total size of '{args.directory}': {human_readable(total)}\n")

    print(f"Top {args.top} largest folders:")
    for path, size in sorted(dir_sizes.items(), key=lambda kv: kv[1], reverse=True)[: args.top]:
        print(f"  {human_readable(size):>10}  {path}")

    print(f"\nTop {args.top} largest files:")
    for path, size in sorted(file_sizes, key=lambda kv: kv[1], reverse=True)[: args.top]:
        print(f"  {human_readable(size):>10}  {path}")


if __name__ == "__main__":
    main()
