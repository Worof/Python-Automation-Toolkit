"""Single entry point exposing every auto-toolkit utility as a subcommand.

Usage:
    autotoolkit app
    autotoolkit organize ~/Downloads --dry-run
    autotoolkit portscan localhost 1 1024 --verbose
    autotoolkit duplicates ~/Pictures --delete --dry-run
    autotoolkit rename ~/Photos --pattern "IMG_" --replace "vacation_"
    autotoolkit disk-usage ~/Videos --top 20
    autotoolkit resize-images --source . --output ./resized --size 1024
    autotoolkit pdf2audio book.pdf --output book.mp3
    autotoolkit api https://api.example.com/data --method get
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from . import __version__, app
from .commands import (
    api_client,
    auto_tidy,
    backup,
    bulk_renamer,
    disk_usage,
    duplicate_finder,
    file_organizer,
    image_converter,
    image_resizer,
    image_text,
    pdf_to_audio,
    pdf_tools,
    port_scanner,
    table_merger,
    text_search,
    watermark,
)

SUBCOMMANDS = {
    "app": (app, "Open the desktop app"),
    "organize": (file_organizer, "Sort files into folders by type"),
    "tidy": (auto_tidy, "Organize a folder automatically, daily or weekly"),
    "backup": (backup, "Copy new and changed files to a backup folder"),
    "find": (text_search, "Search inside PDF, Office and text files"),
    "convert-images": (image_converter, "Change image types, or join images into a PDF"),
    "watermark": (watermark, "Add a logo to images and compress them"),
    "read-text": (image_text, "Copy text out of an image or scanned PDF"),
    "pdf": (pdf_tools, "Merge, split, reorder or rotate PDFs"),
    "merge-tables": (table_merger, "Combine Excel and CSV files into one"),
    "portscan": (port_scanner, "Multi-threaded TCP port scanner"),
    "duplicates": (duplicate_finder, "Find/remove duplicate files by hash"),
    "rename": (bulk_renamer, "Pattern-based batch file renaming"),
    "disk-usage": (disk_usage, "Show largest folders/files in a tree"),
    "resize-images": (image_resizer, "Batch-resize images"),
    "pdf2audio": (pdf_to_audio, "Convert a PDF's text into audio"),
    "api": (api_client, "Send an HTTP request and save the response"),
}


def main(argv: Optional[List[str]] = None) -> None:
    argv = sys.argv[1:] if argv is None else argv

    # Windows consoles and pipes may not support every filename (Arabic, emoji).
    # Print a stand-in for those characters rather than crash halfway through.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")

    parser = argparse.ArgumentParser(prog="autotoolkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"auto-toolkit-cli {__version__}")
    subparsers = parser.add_subparsers(dest="command")
    for name, (_module, help_text) in SUBCOMMANDS.items():
        subparsers.add_parser(name, help=help_text, add_help=False)

    # Parse just enough to route to the right module; the rest of argv is
    # forwarded to that module's own argparse parser.
    if not argv or argv[0] in ("-h", "--help"):
        parser.print_help()
        return
    if argv[0] == "--version":
        parser.parse_args(argv)
        return

    command, rest = argv[0], argv[1:]
    if command not in SUBCOMMANDS:
        parser.error(f"Unknown command '{command}'. Run 'autotoolkit --help' to see available commands.")

    module, _help_text = SUBCOMMANDS[command]
    try:
        module.main(rest, prog=f"autotoolkit {command}")
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("\nCancelled.")
    except OSError as e:  # disk full, no permission, folder removed meanwhile...
        raise SystemExit(f"Error: {e}")


if __name__ == "__main__":
    main()
