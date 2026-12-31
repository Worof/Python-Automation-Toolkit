# Changelog

## 1.5.0 — 2026-12-31

### Added
- Eight tools, in the app and on the command line: auto-tidy, backup, find in
  files, convert images, logo and compress, text from images, PDF tools and merge
  tables
- The side menu groups tools into Files, Images, Documents and Advanced

### Changed
- Port check and Web request are under Advanced
- Uninstalling also turns off auto-tidy
- An unexpected error in the app is shown in the window instead of being hidden

### Fixed
- After switching pages, a leftover timer could now and then change an option by
  itself

## 1.4.0 — 2026-12-31

### Added
- Organize knows 252 file types, up from 55, with new folders for presentations,
  ebooks, design, 3D and CAD, fonts, data, and contacts and calendar
- More private file types stay put, such as password databases (`.kdbx`)
- Organize refuses the top folder of a coding project

### Changed
- Excel files go to Spreadsheets and PowerPoint files to Presentations. Both used
  to go to Documents

## 1.3.0 — 2026-12-31

### Added
- The desktop app now has every tool: organize, rename, duplicates, disk space,
  resize images, PDF to audio, port check and web request
- Windows installer with a desktop shortcut, Start menu entry and uninstaller. A
  newer setup updates the app in place. The single-file app is still available

### Changed
- New app design with a side menu, icons, and light and dark mode
- In the app, duplicates go to the Recycle Bin instead of being deleted
- The app needs extra packages when run with Python: install with `[app]` or `[all]`
- `pdf2audio` no longer needs pydub to make `.wav` files

### Fixed
- `pdf2audio` could save a silent file on Windows and still report success
- Arabic PDFs use an Arabic voice on Windows, or explain how to add one

## 1.2.0 — 2026-12-31

### Added
- Desktop app, in English and Arabic: preview, organize, undo. Open it with
  `autotoolkit app`, or use the Windows `.exe`, which needs no Python
- Undo history: `organize` and `rename` remember the last 50 runs. See them with
  `--history` and go back several with `--undo --steps N`
- `organize --older-than DAYS`, and config rules by name and age
- Workflow that builds and tests the Windows app

### More robust
- `organize` records a run before the first file moves, so even a power cut
  can be undone. Undo also removes the empty folders the run created
- Output files are written in full or not at all
- `organize` and `rename` refuse drive roots, system folders and the home
  folder, and leave system files and unfinished downloads alone
- `duplicates --delete` compares each file with the kept copy again right before
  deleting, and never looks inside `.git`
- `resize-images` and `pdf2audio` keep existing output unless given `--overwrite`
- Config rules can't point outside the folder, and mistakes in them are reported
- Unreadable folders are reported instead of silently skipped

### Fixed
- CI: Python 3.9 isn't available on GitHub's newest Linux image

### Changed
- `--undo` exits with an error if some files couldn't be put back

## 1.1.0 — 2026-12-31

### Fixed: could lose files
- `organize` overwrote files of the same name in the destination folder
- `organize --undo` and `rename --undo` overwrote newer files
- `duplicates --delete` could delete a real file and keep only a symlink to it,
  and deleted empty files such as `__init__.py`
- `resize-images` could overwrite the originals when output and source matched

### Fixed
- `organize --undo` reverted every run ever logged, not just the last, and
  failed on names containing an apostrophe
- `--undo` ignored the directory argument; undo logs now live in the folder
- `organize` moved sensitive files without asking, fell back to the default
  rules when `--config` was unusable, and crashed if a file had a folder's name
- `rename` skipped files whose new name was about to be freed, renamed its own
  undo log, blocked case-only renames on Windows, and lost the undo log if it
  failed partway
- `portscan` could hang forever, reported "no open ports" for unknown hosts,
  and ignored `--output` without `--format`; IPv6 addresses now work
- `resize-images` turned phone photos sideways, flattened animations, crashed
  on very thin images, and stopped at the first unreadable file
- `pdf2audio` failed on Python 3.13+, ignored the output file's extension, and
  didn't explain scanned PDFs or missing ffmpeg
- `api` had no timeout, corrupted binary responses, and crashed on invalid JSON
- `disk-usage` counted symlink targets and reported 0 B for missing folders
- Common mistakes print a short message instead of a traceback

### Added
- CI workflow (1.0.0 mentioned one, but it was never committed)
- Contributing guide, issue templates and pull request template
- `api --timeout`, `python -m autotoolkit`, `.tiff` support

### Changed
- Command modules moved to `autotoolkit.commands`, so library imports are now
  `from autotoolkit.commands.file_organizer import organize`. The CLI is the same
- Tests are grouped by command
- Undo logs from 1.0.0 (`file_organizer.log`) can't be read by this version.
  `rename_log.json` still works through `--log-file`

## 1.0.0 — 2026-08-08

Full rewrite and repackaging of the original toolkit.

### Added
- Unified `autotoolkit` CLI with subcommands for every utility
- New: `duplicates` (duplicate file finder by content hash)
- New: `rename` (pattern-based bulk renamer with undo)
- New: `disk-usage` (largest folders/files report)
- Test suite (pytest) covering every module, run in CI across Python 3.9–3.12
- GitHub Actions CI workflow
- Installable package (`pip install auto-toolkit-cli`) with optional extras

### Changed
- All scripts refactored from top-level, input()-driven scripts into
  importable, testable functions with `argparse` CLIs
- `port_scanner`: each thread now uses a fresh socket per connection
  attempt instead of reusing one socket across scans

### Fixed
- **Security:** `api` no longer uses `eval()` on user-supplied `--data`;
  it's parsed as JSON only
- **Security:** removed a hardcoded Pushbullet API key that was committed
  to the repository (the `water_reminder` script itself has been removed)

### Removed
- `water_reminder` script (dropped from this release)
