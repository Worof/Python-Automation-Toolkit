# Changelog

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
