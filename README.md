# Auto Toolkit

[![CI](https://github.com/Worof/Python-Automation-Toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/Worof/Python-Automation-Toolkit/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/Worof/Python-Automation-Toolkit?include_prereleases)](https://github.com/Worof/Python-Automation-Toolkit/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Tidy a messy Desktop or Downloads folder in two clicks. Free, offline, and in
English and Arabic. You see every move before it happens, and you can undo it.

**[⬇ Download for Windows](https://github.com/Worof/Python-Automation-Toolkit/releases/download/v1.2.0/AutoToolkit.exe)** (no Python needed)

Prefer the command line? The same project includes [eight tools](#command-line)
for organizing, renaming, finding duplicates and more.

- [Use the app](#use-the-app)
- [Command line](#command-line)
- [Your own rules](#your-own-rules)
- [How it keeps files safe](#how-it-keeps-files-safe)
- [Architecture](#architecture)
- [Development](#development)

## Use the app

### Open it

1. Download `AutoToolkit.exe` with the link above and double-click it.
2. If Windows says it protected your PC, that's because the app isn't signed
   yet. Choose **More info**, then **Run anyway**.

On a Mac or Linux, [install the command-line version](#install) and run
`autotoolkit app`.

### Tidy a folder

1. Click **Desktop**, **Downloads** or **Other folder…**.
2. Check the list. It shows each file and the folder it will go to. Nothing has
   moved yet. Grey rows stay where they are, with the reason.
3. To leave recent files alone, tick **Only files not changed for** and set the
   number of days.
4. Click **Organize**.

Changed your mind? Click **Undo**. Click it again to go back another run, up to
the last 50, even after closing the app.

The button in the top corner switches between English and Arabic, including the
names of the folders it creates.

### Where files go

| Folder | File types |
|---|---|
| Images | png, jpg, jpeg, gif, tif, tiff, bmp, webp, svg |
| Videos | mp4, mov, wmv, flv, mkv, avi, webm |
| Documents | pdf, doc, docx, html, htm, odt, xls, xlsx, ods, ppt, pptx, txt, md |
| Archives | zip, rar, tar, 7z, gz |
| Code | py, js, ts, c, h, cpp, java, go, rs, sh |
| Music | mp3, wav, flac, ogg, m4a |
| Spreadsheets | csv, tsv |
| Applications | exe, msi, dmg, apk |

Anything else stays put, including shortcuts, existing folders and everything
inside them.

### If something doesn't work

| What you see | What to do |
|---|---|
| "Stays: already in Images" | That folder has a file with the same name. Rename one of them and choose the folder again |
| "Could not be moved" | Close the program using the file, then try again |
| "Could not be put back" | A newer file has the old name. Rename or move it, then click **Undo** again |
| "This folder can't be organized" | It's a system folder, a whole drive, or your home folder. Choose a folder inside it |

## Command line

### Install

You need Python 3.9 or newer.

```bash
pip install git+https://github.com/Worof/Python-Automation-Toolkit.git
```

To include what `resize-images` and `pdf2audio` need:

```bash
pip install "auto-toolkit-cli[all] @ git+https://github.com/Worof/Python-Automation-Toolkit.git"
```

`pdf2audio` also needs [ffmpeg](https://ffmpeg.org/) for every format except
`.wav`, and a speech engine on Linux (`espeak-ng`).

### Commands

| Command | What it does | Undo |
|---|---|---|
| `app` | Opens the desktop app | Yes |
| `organize` | Sorts files into folders by type, name or age | Yes |
| `rename` | Renames many files by pattern, prefix, suffix or number | Yes |
| `duplicates` | Finds identical files, and can delete the extras | **No** |
| `disk-usage` | Shows the largest folders and files | Changes nothing |
| `resize-images` | Makes smaller copies of images | Originals are kept |
| `pdf2audio` | Reads a PDF's text into an audio file | Original is kept |
| `portscan` | Lists open ports on a computer you're allowed to test | Changes nothing |
| `api` | Sends a web request and saves the response | No |

Only `api`, and `portscan` when it scans another device, use the network. Add
`--help` to any command to see all its options.

### Examples

**Organize a folder**

```bash
autotoolkit organize ~/Downloads --dry-run          # preview only
autotoolkit organize ~/Downloads                    # do it
autotoolkit organize ~/Downloads --older-than 30    # leave recent files alone
autotoolkit organize ~/Downloads --interactive      # ask about conflicts and private files
```

**Undo**, which works the same for `rename`

```bash
autotoolkit organize ~/Downloads --history          # list the runs you can undo
autotoolkit organize ~/Downloads --undo             # undo the last one
autotoolkit organize ~/Downloads --undo --steps 3   # undo the last three
```

**Rename files**

```bash
autotoolkit rename ~/Photos --pattern "IMG_" --replace "vacation_" --dry-run
autotoolkit rename ~/Photos --pattern "IMG_" --replace "vacation_"
autotoolkit rename ~/Photos --sequence-start 1      # beach.jpg -> beach_001.jpg
```

**Find duplicates**

```bash
autotoolkit duplicates ~/Pictures                      # list them
autotoolkit duplicates ~/Pictures --delete --dry-run   # show what would be deleted
autotoolkit duplicates ~/Pictures --delete             # permanent
```

**Everything else**

```bash
autotoolkit disk-usage ~/Videos --top 20
autotoolkit resize-images --source ./photos --output ./small --size 1024
autotoolkit pdf2audio book.pdf --output book.mp3
autotoolkit portscan localhost 1 1024 --output results.json
autotoolkit api https://api.example.com/data --method get
```

## Your own rules

Write a JSON file and pass it with `--config`:

```json
{
  "Archive/Screenshots": {
    "extensions": [".png"],
    "name_contains": ["screenshot"],
    "older_than_days": 7
  },
  "Finance": { "name_contains": ["invoice", "receipt"] },
  "Images": [".png", ".jpg"]
}
```

```bash
autotoolkit organize ~/Desktop --config rules.json --dry-run
```

- The first folder that matches wins, so put specific rules first.
- Every condition inside a rule must be true. For `extensions` and
  `name_contains`, matching any one item in the list is enough.
- `older_than_days` counts from when the file was last modified.
- Your rules replace the default ones. The app always uses the defaults.

## How it keeps files safe

- **Nothing is overwritten.** If the name is taken, the file is skipped. Only
  `organize --interactive` and `--overwrite` can replace a file, when you say so.
- **Every run is recorded before the first file moves** by `organize` and the
  app, so even a power cut can be undone.
- **Private files stay put.** Keys and secrets (`.key`, `.pem`, `.env`, `.pfx`,
  `.p12`) only move if you confirm each one with `--interactive`.
- **Important places are off limits.** `organize` and `rename` refuse system
  folders, whole drives and your home folder itself, and leave system files and
  unfinished downloads alone.
- **Duplicates are compared byte by byte** again right before deletion. Empty
  files, symlinks, hard links and `.git` folders are ignored.
- **No half-written files.** Images, audio and scan results only appear once
  complete.

The undo history is a hidden file in the folder itself
(`.autotoolkit_organize.json` or `.autotoolkit_rename.json`). Deleting it only
removes the ability to undo.

## Architecture

The app and the command line are two front doors to the same code. The logic for
moving files exists once, so both follow the same safety rules.

```mermaid
flowchart TD
    user([You]) --> app["Desktop app<br/>app.py"]
    user --> cli["Command line<br/>cli.py"]
    cli -->|autotoolkit app| app
    app --> organizer
    cli --> organizer["file_organizer.py"]
    cli --> renamer["bulk_renamer.py"]
    cli --> others["Six other commands"]
    organizer --> rules["rules.py<br/>where does a file belong?"]
    organizer --> history["history.py<br/>undo history"]
    renamer --> history
    rules --> config["default_config.py<br/>or your rules.json"]
```

### What happens when you organize

Planning and moving are separate steps. That is how the preview can show exactly
what will happen.

```mermaid
flowchart LR
    folder[Folder] --> plan["1. Plan<br/>match each file to a rule"]
    plan --> preview["2. Preview<br/>nothing has moved"]
    preview --> record["3. Record the run<br/>in the undo history"]
    record --> move["4. Move the files"]
    move --> correct["5. Keep only what<br/>really moved in the history"]
    correct -.->|Undo| folder
```

### The parts

| File or folder | Responsibility |
|---|---|
| `src/autotoolkit/app.py` | The window. Slow work runs on a second thread so it never freezes |
| `src/autotoolkit/app_texts.py` | Everything the app says, in English and Arabic |
| `src/autotoolkit/cli.py` | Sends `autotoolkit <command>` to the right module |
| `src/autotoolkit/commands/` | One module per command, usable from the command line or your own code |
| `src/autotoolkit/rules.py` | Checks rules and picks the folder for a file |
| `src/autotoolkit/history.py` | Saves, loads and validates undo history |
| `src/autotoolkit/_common.py` | Shared safety checks and complete-or-nothing file writing |
| `src/autotoolkit/default_config.py` | Default file types and private file types |
| `tests/` | One test file per module |
| `packaging/` | Turns the app into `AutoToolkit.exe` |
| `.github/workflows/` | Tests every push on Linux and Windows, and builds the app |

### Releases

Pushing a version tag such as `v1.2.0` makes GitHub build `AutoToolkit.exe`,
organize and undo a test folder with it, and attach it to the release only if
that worked. Update the download link at the top of this page at the same time.

## Use it in your own code

```python
from autotoolkit.commands.duplicate_finder import find_duplicates
from autotoolkit.commands.file_organizer import organize
from autotoolkit.default_config import DEFAULT_EXTENSION_MAP

duplicates = find_duplicates("/path/to/folder")
organize("/path/to/folder", DEFAULT_EXTENSION_MAP, dry_run=True)
```

`organize()` only records undo history if you pass `log_file`.

## Development

```bash
git clone https://github.com/Worof/Python-Automation-Toolkit.git
cd Python-Automation-Toolkit
pip install -e ".[dev,all]"
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) to add a command, and
[CHANGELOG.md](CHANGELOG.md) for what changed in each version.

## License

MIT. See [LICENSE](LICENSE).
