# Auto Toolkit

[![CI](https://github.com/Worof/Python-Automation-Toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/Worof/Python-Automation-Toolkit/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/Worof/Python-Automation-Toolkit?include_prereleases)](https://github.com/Worof/Python-Automation-Toolkit/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Sixteen everyday tools in one desktop app: tidy folders, back up and search
files, convert images, work with PDFs, merge spreadsheets and more. Free, in
English and Arabic, and your files never leave your computer.

**[⬇ Download for Windows](https://github.com/Worof/Python-Automation-Toolkit/releases/latest/download/AutoToolkit-Setup.exe)** (no Python or administrator password needed)

![The Organize page, showing where each file on the desktop will go](docs/app.webp)

**Latest release: [v1.5.0](https://github.com/Worof/Python-Automation-Toolkit/releases/tag/v1.5.0), 31 December 2026.**
It doubled the app from 8 tools to 16, adding auto-tidy, backup, find in files,
convert images, logo and compress, text from images, PDF tools and merge tables.
See the [changelog](CHANGELOG.md) for every version.

Prefer typing commands? Every tool also works from the [command line](#command-line).

- [Use the app](#use-the-app)
- [Command line](#command-line)
- [Your own rules](#your-own-rules)
- [How it keeps files safe](#how-it-keeps-files-safe)
- [Architecture](#architecture)
- [Development](#development)

## Use the app

### Install it

1. Download `AutoToolkit-Setup.exe` with the link above and open it.
2. If Windows says it protected your PC, that's because the app isn't signed
   yet. Choose **More info**, then **Run anyway**.
3. Keep **Create a desktop shortcut** ticked and finish the setup.

Open Auto Toolkit from your desktop or the Start menu. To update, download the
newest setup and run it: it replaces the old version. To remove it, use
**Settings > Apps**, like any other app.

Don't want to install anything? Get `AutoToolkit.exe` from the
[Releases page](https://github.com/Worof/Python-Automation-Toolkit/releases) and
double-click it. On a Mac or Linux, [install the command-line version](#install)
and run `autotoolkit app`.

### The tools

| Tool | What it does | Can I go back? |
|---|---|---|
| **Files** | | |
| Organize | Sorts files into folders by type | Yes, **Undo** remembers the last 50 runs |
| Auto-tidy | Runs Organize every day or week, even when the app is closed | Yes, with **Undo** in Organize |
| Rename | Changes many names at once: replace text, add text, or number files | Yes, **Undo** remembers the last 50 runs |
| Duplicates | Finds identical files, also in subfolders, and removes the extras | Yes, from the Recycle Bin |
| Disk space | Lists the largest folders and files | Changes nothing |
| Backup | Copies new and changed files to a USB drive or another folder | Never deletes, and keeps older versions |
| Find in files | Searches inside PDF, Word, PowerPoint, Excel and text files | Changes nothing |
| **Images** | | |
| Convert images | Changes images to JPG, PNG or WebP, including iPhone HEIC, or joins them into one PDF | Originals are not changed |
| Resize images | Makes smaller copies in a new folder | Originals are not changed |
| Logo and compress | Adds your logo to every image and shrinks the files | Originals are not changed |
| Text from images | Copies the text out of photos, screenshots and scanned PDFs | Changes nothing |
| **Documents** | | |
| PDF tools | Merges, splits, reorders and rotates PDFs | Originals are not changed |
| Merge tables | Combines all Excel and CSV files in a folder into one table | Originals are not changed |
| PDF to audio | Reads a PDF's text into an audio file next to it | The PDF is not changed |
| **Advanced** | | |
| Port check | Lists open ports on a computer you own or may test | Changes nothing |
| Web request | Sends a request to a web address and shows the answer | No |

Only **Web request**, and **Port check** when it checks another computer, use a
network. Everything else works offline.

### Good to know

- **Auto-tidy** leaves files changed in the last 7 days alone unless you choose
  another number. If the computer is off at the set time, Windows runs it the
  next time it can. The no-install `AutoToolkit.exe` must stay where it is for
  this to work, so the installed app is the better choice.
- **Backup** checks first and shows what's new or changed. When a file has
  changed, the earlier copy moves to a "Previous versions" folder.
- **Text from images** uses the text recognition built into Windows. To read
  Arabic, add Arabic in **Settings > Time & language > Language & region**.
  Always check the result, above all for numbers.
- **Merge tables** matches columns by their headings, in any order, and adds a
  column that says which file each row came from. Old `.xls` files need saving as
  `.xlsx` first.
- **Find in files** ignores capitals and Arabic vowel marks, and treats أ and ا as
  the same letter. It can't see text inside scanned pages.

### Tidy a folder

1. In **Organize**, click **Desktop**, **Downloads** or **Choose folder…**.
2. Check the list. It shows where each file will go, and nothing has moved yet.
   Grey rows stay where they are, with the reason.
3. To leave recent files alone, tick **Only files not changed for** and set the
   number of days.
4. Click the blue **Organize** button. Changed your mind? Click **Undo**, and
   click it again to go back another run.

The other tools work the same way: choose a folder or file, set the options, and
click the blue button. The folder you choose stays selected when you switch tools.

The button at the bottom of the side menu switches between English and Arabic,
including the names of the folders the app creates.

### Where files go

| Folder | File types |
|---|---|
| Images | png, jpg, jpeg, jfif, gif, tif, tiff, bmp, webp, svg, heic, heif, avif, ico, jp2, jxl, tga, raw, cr2, cr3, nef, arw, dng, orf, rw2, raf |
| Videos | mp4, mov, wmv, flv, mkv, avi, webm, m4v, mpg, mpeg, 3gp, mts, m2ts, vob, ogv, srt, vtt, ass |
| Music | mp3, wav, flac, ogg, m4a, aac, wma, opus, aiff, aif, amr, mid, midi, m4b, m3u, m3u8 |
| Documents | pdf, doc, docx, docm, dot, dotx, html, htm, mhtml, odt, rtf, txt, md, pages, tex, xps, djvu, wpd, eml, msg |
| Spreadsheets | xls, xlsx, xlsm, xlsb, xltx, ods, csv, tsv, numbers |
| Presentations | ppt, pptx, pptm, pps, ppsx, potx, odp |
| Ebooks | epub, mobi, azw, azw3, fb2, cbz, cbr |
| Design | psd, psb, ai, eps, indd, idml, xd, fig, sketch, xcf, afdesign, afphoto, afpub, cdr, kra, prproj, aep, drp, mogrt |
| 3D and CAD | stl, obj, fbx, 3mf, gltf, glb, blend, dae, step, stp, iges, igs, dwg, dxf, skp, f3d, sldprt, sldasm, ipt, iam, rvt, ifc |
| Fonts | ttf, otf, ttc, woff, woff2 |
| Archives | zip, rar, tar, 7z, gz, tgz, bz2, tbz2, xz, txz, zst, cab, iso, img, vhd, vhdx |
| Code | py, pyw, ipynb, js, mjs, cjs, jsx, ts, tsx, css, scss, sass, less, vue, svelte, php, c, h, cpp, cc, cxx, hpp, cs, vb, java, kt, kts, scala, groovy, go, rs, rb, pl, lua, r, jl, swift, m, dart, ex, exs, erl, hs, clj, asm, sol, sh, bash, zsh, bat, cmd, ps1, vbs, ahk |
| Data | json, jsonl, xml, yaml, yml, toml, sql, db, sqlite, sqlite3, mdb, accdb, parquet, log, geojson, kml, kmz, gpx |
| Contacts and Calendar | vcf, ics |
| Applications | exe, msi, msix, appx, dmg, pkg, deb, rpm, appimage, apk, xapk, ipa, jar |

Anything else stays put, including shortcuts, existing folders and everything
inside them. The app won't sort the top folder of a coding project (one with a
`.git` folder), because its files need to stay together.

### If something doesn't work

| What you see | What to do |
|---|---|
| "Stays: already in Images" | That folder has a file with the same name. Rename one of them and choose the folder again |
| "Could not be moved" | Close the program using the file, then try again |
| "No text found" for a PDF | The PDF is probably a scan, which is a picture of text. It needs OCR first |
| "Windows has no Arabic voice" | Add one in **Settings > Time & language > Speech**, then restart the app |
| The audio is a large `.wav` file | Install [ffmpeg](https://ffmpeg.org/), and the app will make `.mp3` files instead |
| "Could not be put back" | A newer file has the old name. Rename or move it, then click **Undo** again |
| "This folder is protected" | It's a system folder, a whole drive, or your home folder. Choose a folder inside it |

## Command line

### Install

You need Python 3.9 or newer.

```bash
pip install git+https://github.com/Worof/Python-Automation-Toolkit.git
```

To include everything else (the app, images, PDFs, spreadsheets and audio):

```bash
pip install "auto-toolkit-cli[all] @ git+https://github.com/Worof/Python-Automation-Toolkit.git"
```

`pdf2audio` also needs [ffmpeg](https://ffmpeg.org/) for every format except
`.wav`, and a speech engine on Linux (`espeak-ng`). On Mac and Linux, `read-text`
needs [Tesseract](https://tesseract-ocr.github.io/), and `tidy` needs cron.

### Commands

| Command | What it does | Undo |
|---|---|---|
| `app` | Opens the desktop app | |
| `organize` | Sorts files into folders by type, name or age | Yes |
| `tidy` | Runs `organize` every day or week | Yes, with `organize --undo` |
| `backup` | Copies new and changed files to another folder | Keeps older versions |
| `find` | Searches inside documents | Changes nothing |
| `rename` | Renames many files by pattern, prefix, suffix or number | Yes |
| `duplicates` | Finds identical files, and can delete the extras | **No** |
| `disk-usage` | Shows the largest folders and files | Changes nothing |
| `convert-images` | Changes image types, or joins images into a PDF | Originals are kept |
| `watermark` | Adds a logo to images and compresses them | Originals are kept |
| `read-text` | Copies text out of an image or scanned PDF | Changes nothing |
| `pdf` | Merges, splits, reorders or rotates PDFs | Originals are kept |
| `merge-tables` | Combines Excel and CSV files | Originals are kept |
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

**PDFs, images and spreadsheets**

```bash
autotoolkit pdf merge cover.pdf report.pdf --output full.pdf
autotoolkit pdf pages full.pdf 3,1,5-7 --output short.pdf
autotoolkit pdf rotate full.pdf --angle 90 --pages 2
autotoolkit pdf split full.pdf
autotoolkit convert-images ~/Photos --to jpg
autotoolkit watermark ~/Photos --logo logo.png --position bottom-right
autotoolkit read-text receipt.jpg --language ar
autotoolkit merge-tables ~/Reports
```

**Backup, search and automatic runs**

```bash
autotoolkit backup ~/Documents /media/usb --dry-run
autotoolkit find "invoice 2750" ~/Documents
autotoolkit tidy ~/Downloads --every week --time 18:00
autotoolkit tidy --list
autotoolkit tidy ~/Downloads --stop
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
- **Private files stay put.** Keys and secrets (`.key`, `.pem`, `.env`, `.pfx`, `.p12`, `.ppk`, `.gpg`, `.pgp`, `.jks`, `.keystore`, `.kdbx`, `.ovpn`) only move if you confirm each one with `--interactive`.
- **Important places are off limits.** `organize` and `rename` refuse system
  folders, whole drives and your home folder itself, and leave system files and
  unfinished downloads alone.
- **Duplicates are compared byte by byte** again right before removal, and the app
  moves them to the Recycle Bin. The `duplicates --delete` command is permanent.
  Empty files, symlinks, hard links and `.git` folders are ignored.
- **No half-written files.** New files only appear once complete.
- **Automatic runs never delete.** Auto-tidy only moves files, and you can undo it.

The undo history is a hidden file in the folder itself
(`.autotoolkit_organize.json` or `.autotoolkit_rename.json`). Deleting it only
removes the ability to undo.

## Architecture

The app and the command line are two front doors to the same code. The logic for
each tool exists once, so both follow the same safety rules.

```mermaid
flowchart TD
    user([You]) --> app["Desktop app<br/>app/"]
    user --> cli["Command line<br/>cli.py"]
    cli -->|autotoolkit app| app
    app --> organizer
    app --> renamer
    app --> others
    cli --> organizer["file_organizer.py"]
    cli --> renamer["bulk_renamer.py"]
    cli --> others["The other commands"]
    scheduler(["Windows Task Scheduler"]) -->|Auto-tidy| organizer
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
| `src/autotoolkit/app/window.py` | The window: side menu, language, and running slow work on a second thread so it never freezes |
| `src/autotoolkit/app/pages/` | One page per tool, grouped as in the side menu. Each collects options, calls a command and shows the result |
| `src/autotoolkit/app/texts.py` | Everything the app says, in English and Arabic |
| `src/autotoolkit/app/icons.py` | Icons, drawn in code |
| `src/autotoolkit/app/selftest.py` | Uses every tool through the real window, to test the finished app |
| `src/autotoolkit/cli.py` | Sends `autotoolkit <command>` to the right module |
| `src/autotoolkit/commands/` | One module per command, usable from the command line or your own code |
| `src/autotoolkit/rules.py` | Checks rules and picks the folder for a file |
| `src/autotoolkit/history.py` | Saves, loads and validates undo history |
| `src/autotoolkit/_common.py` | Shared safety checks and complete-or-nothing file writing |
| `src/autotoolkit/default_config.py` | Default file types and private file types |
| `tests/` | One test file per module |
| `packaging/` | Turns the app into `AutoToolkit.exe` and its installer |
| `.github/workflows/` | Tests every push on Linux and Windows, and builds the app |

### Releases

To release a new version, raise the number in `pyproject.toml` and
`src/autotoolkit/__init__.py`, and merge that into `main`. GitHub then builds the
app and its installer, installs it, uses every tool, updates it and uninstalls
it. If all of that worked, it creates the release with both files attached.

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
