"""Find duplicate files in a directory tree by content hash.

Two files are considered duplicates only if their sizes match AND their
full-content hash matches (size is checked first as a cheap filter so we
don't hash every file).

Symlinks, extra hard links to the same file, and empty files are ignored:
none of them waste space, and deleting them (or what they point at) can lose
data or break projects that rely on empty files such as __init__.py.
"""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import os
from collections import defaultdict
from typing import Callable, Dict, List, Optional

from .._common import REPOSITORY_FOLDERS, require_directory, require_safe_directory, warn, warn_unreadable


def hash_file(path: str, chunk_size: int = 65536, algo: str = "sha256") -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def find_duplicates(root_dir: str, recursive: bool = True) -> Dict[str, List[str]]:
    """Return {hash: [file paths]} for every hash shared by 2+ files."""
    by_size: Dict[int, List[str]] = defaultdict(list)
    seen_inodes = set()

    if recursive:
        walker = os.walk(root_dir, onerror=warn_unreadable)
    else:
        walker = [(root_dir, [], os.listdir(root_dir))]

    for dirpath, dirnames, filenames in walker:
        dirnames[:] = [d for d in dirnames if d not in REPOSITORY_FOLDERS]
        for filename in sorted(filenames):
            path = os.path.join(dirpath, filename)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            try:
                info = os.stat(path)
            except OSError as e:
                warn(f"Skipping '{path}': {e}")
                continue
            if info.st_size == 0:
                continue
            if info.st_ino:  # 0 on filesystems without inode numbers
                inode = (info.st_dev, info.st_ino)
                if inode in seen_inodes:
                    continue
                seen_inodes.add(inode)
            by_size[info.st_size].append(path)

    duplicates: Dict[str, List[str]] = defaultdict(list)
    for paths in by_size.values():
        if len(paths) < 2:
            continue
        by_hash: Dict[str, List[str]] = defaultdict(list)
        for path in paths:
            try:
                by_hash[hash_file(path)].append(path)
            except OSError as e:
                warn(f"Skipping '{path}': {e}")
        for file_hash, group in by_hash.items():
            if len(group) > 1:
                duplicates[file_hash] = group

    return dict(duplicates)


def remove_duplicates(
    duplicates: Dict[str, List[str]],
    dry_run: bool = True,
    keep: str = "first",
    remove: Callable[[str], None] = os.remove,
) -> List[str]:
    """Delete all but one file from each duplicate group. Returns paths removed.

    remove is what gets rid of a file; the app passes one that uses the Recycle Bin.
    """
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
                try:
                    # The scan may be minutes old: make sure the copy we keep is
                    # still there and still identical before deleting this one.
                    if not filecmp.cmp(path, ordered[survivor_index], shallow=False):
                        warn(f"Keeping '{path}': it changed since the scan.")
                        continue
                    remove(path)
                except OSError as e:
                    warn(f"Failed to remove '{path}': {e}")
                    continue
                print(f"Removed: {path}")
            removed.append(path)
    return removed


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Find duplicate files by content hash.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to scan (default: cwd)")
    parser.add_argument("--no-recursive", action="store_true", help="Only scan the top-level directory")
    parser.add_argument("--delete", action="store_true", help="Delete duplicates, keeping one copy of each")
    parser.add_argument("--keep", choices=["first", "last"], default="first", help="Which copy to keep (by path, sorted)")
    parser.add_argument("--dry-run", action="store_true", help="Show what --delete would remove without deleting")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    if args.delete:
        require_safe_directory(args.directory, allow_home=True)
    else:
        require_directory(args.directory)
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
