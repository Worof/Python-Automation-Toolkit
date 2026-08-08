"""Find duplicate files in a directory tree by content hash.

Two files are considered duplicates only if their sizes match AND their
full-content hash matches (size is checked first as a cheap filter so we
don't hash every file).
"""

from __future__ import annotations

import argparse
import hashlib
import os
from collections import defaultdict
from typing import Dict, List, Optional


def hash_file(path: str, chunk_size: int = 65536, algo: str = "sha256") -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def find_duplicates(root_dir: str, recursive: bool = True) -> Dict[str, List[str]]:
    """Return {hash: [file paths]} for every hash shared by 2+ files."""
    by_size: Dict[int, List[str]] = defaultdict(list)

    if recursive:
        walker = os.walk(root_dir)
    else:
        walker = [(root_dir, [], os.listdir(root_dir))]

    for dirpath, _dirnames, filenames in walker:
        for filename in filenames:
            path = os.path.join(dirpath, filename)
            if os.path.isfile(path):
                by_size[os.path.getsize(path)].append(path)

    duplicates: Dict[str, List[str]] = defaultdict(list)
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash: Dict[str, List[str]] = defaultdict(list)
        for path in paths:
            by_hash[hash_file(path)].append(path)
        for file_hash, group in by_hash.items():
            if len(group) > 1:
                duplicates[file_hash] = group

    return dict(duplicates)


def remove_duplicates(duplicates: Dict[str, List[str]], dry_run: bool = True, keep: str = "first") -> List[str]:
    """Delete all but one file from each duplicate group. Returns paths removed."""
    removed = []
    for group in duplicates.values():
        ordered = sorted(group)
        survivor_index = 0 if keep == "first" else len(ordered) - 1
        for i, path in enumerate(ordered):
            if i == survivor_index:
                continue
            if dry_run:
                print(f"[DRY RUN] Would remove: {path}")
            else:
                os.remove(path)
                print(f"Removed: {path}")
            removed.append(path)
    return removed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Find duplicate files by content hash.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to scan (default: cwd)")
    parser.add_argument("--no-recursive", action="store_true", help="Only scan the top-level directory")
    parser.add_argument("--delete", action="store_true", help="Delete duplicates, keeping one copy of each")
    parser.add_argument("--keep", choices=["first", "last"], default="first", help="Which copy to keep (by path, sorted)")
    parser.add_argument("--dry-run", action="store_true", help="Show what --delete would remove without deleting")
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    duplicates = find_duplicates(args.directory, recursive=not args.no_recursive)

    if not duplicates:
        print("No duplicates found.")
        return

    total_wasted = 0
    for file_hash, paths in duplicates.items():
        print(f"\nDuplicate group ({file_hash[:12]}...):")
        for path in paths:
            print(f"  {path}")
        total_wasted += os.path.getsize(paths[0]) * (len(paths) - 1)

    print(f"\n{len(duplicates)} duplicate group(s) found. ~{total_wasted / 1024:.1f} KB reclaimable.")

    if args.delete:
        remove_duplicates(duplicates, dry_run=args.dry_run, keep=args.keep)


if __name__ == "__main__":
    main()
