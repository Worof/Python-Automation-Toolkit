# auto-toolkit-cli

[![CI](https://github.com/Worof/Python-Automation-Toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/Worof/Python-Automation-Toolkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A small, dependency-light CLI toolkit for everyday automation: organizing
files, finding duplicates, bulk renaming, checking disk usage, scanning
ports, resizing images, converting PDFs to audio, and firing off ad-hoc
API requests — all from one command.

## Install

Needs Python 3.9 or newer.

```bash
pip install git+https://github.com/Worof/Python-Automation-Toolkit.git
```

Some commands need extra dependencies, installed as optional extras:

```bash
pip install "auto-toolkit-cli[images] @ git+https://github.com/Worof/Python-Automation-Toolkit.git"   # resize-images (Pillow)
pip install "auto-toolkit-cli[audio] @ git+https://github.com/Worof/Python-Automation-Toolkit.git"    # pdf2audio (pyttsx3, pdfplumber, pydub, tqdm)
pip install "auto-toolkit-cli[all] @ git+https://github.com/Worof/Python-Automation-Toolkit.git"      # everything
```

`organize`, `duplicates`, `rename`, `disk-usage`, `portscan`, and `api` work
with the base install — no extras required. `pdf2audio` also needs
[ffmpeg](https://ffmpeg.org/) for every output format except `.wav`, and on
Linux a speech engine (`espeak-ng`).

## Commands

| Command | What it does |
|---|---|
| `organize` | Sort files into type-based folders (Images, Documents, etc.), with dry-run, undo, and interactive conflict handling |
| `duplicates` | Find duplicate files by content hash, optionally delete all but one copy |
| `rename` | Batch-rename files with a regex pattern, prefix/suffix, or sequence numbering — with undo |
| `disk-usage` | Report the largest folders and files under a directory |
| `portscan` | Multi-threaded TCP port scanner with JSON/CSV export |
| `resize-images` | Batch-resize images to fit within a max dimension |
| `pdf2audio` | Convert a PDF's text into an MP3 (or other format) |
| `api` | Send a GET/POST/PUT/DELETE request and save the response to a file |

Run `autotoolkit --help` or `autotoolkit <command> --help` for full options.

### Examples

```bash
# Preview how Downloads would be organized, then actually do it
autotoolkit organize ~/Downloads --dry-run
autotoolkit organize ~/Downloads
autotoolkit organize ~/Downloads --undo   # revert the last run

# Find duplicate photos, then delete the extras (keeping one copy each)
autotoolkit duplicates ~/Pictures
autotoolkit duplicates ~/Pictures --delete --dry-run
autotoolkit duplicates ~/Pictures --delete

# Rename IMG_001.jpg, IMG_002.jpg -> vacation_001.jpg, vacation_002.jpg
autotoolkit rename ~/Photos --pattern "IMG_" --replace "vacation_"
autotoolkit rename ~/Photos --undo   # revert the last run

# What's eating disk space in this folder?
autotoolkit disk-usage ~/Videos --top 20

# Scan common ports on localhost
autotoolkit portscan localhost 1 1024 --verbose --output results.json --format json

# Resize a folder of images to fit within 1024px
autotoolkit resize-images --source ./photos --output ./photos_resized --size 1024

# Turn a PDF into an audiobook
autotoolkit pdf2audio book.pdf --output book.mp3

# Send a quick API request and save the response
autotoolkit api https://api.example.com/data --method get
```

## Using it as a library

Every command is also a plain importable module, so you can call the
underlying functions directly instead of shelling out:

```python
from autotoolkit.commands.duplicate_finder import find_duplicates
from autotoolkit.commands.file_organizer import organize
from autotoolkit.default_config import DEFAULT_EXTENSION_MAP

duplicates = find_duplicates("/path/to/folder")
organize("/path/to/folder", DEFAULT_EXTENSION_MAP, dry_run=True)
```

## Project structure

```
├── src/autotoolkit/
│   ├── cli.py              # the autotoolkit command; routes to a subcommand
│   ├── default_config.py   # default file types for organize
│   ├── _common.py          # shared helpers
│   └── commands/           # one module per subcommand
├── tests/                  # one test file per subcommand
├── .github/                # CI workflow, issue and PR templates
├── CHANGELOG.md
├── CONTRIBUTING.md
└── pyproject.toml
```

## Development

```bash
git clone https://github.com/Worof/Python-Automation-Toolkit.git
cd Python-Automation-Toolkit
pip install -e ".[dev,all]"
pytest --cov=autotoolkit
```

## Security notes

- `organize` and `rename` never overwrite an existing file. `organize
  --interactive` can, but only if you say so for that file.
- `organize` won't move files with sensitive extensions (`.key`, `.pem`,
  `.env`, etc.) unless you confirm each one with `--interactive`.
- `duplicates` ignores symlinks, hard links and empty files. `--delete` is
  permanent, so try it with `--dry-run` first.
- Undo covers the last run only. It is recorded in a hidden
  `.autotoolkit_*.json` file inside the folder.
- `api`'s `--data` argument is parsed as JSON, never evaluated as code.
- `portscan` is intended for hosts and networks you own or have permission
  to test.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).
