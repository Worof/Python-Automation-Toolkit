
import json
import os
import re
import time
from pathlib import Path

import pytest

from autotoolkit.cli import main
from autotoolkit.commands.file_organizer import (
    is_sensitive_file,
    load_configuration,
    organize,
)
from autotoolkit.default_config import DEFAULT_EXTENSION_MAP, SENSITIVE_EXTENSIONS

from .helpers import files


def test_is_sensitive_file():
    assert is_sensitive_file("id_rsa.pem")
    assert is_sensitive_file(".env")
    assert not is_sensitive_file("photo.jpg")


def test_load_configuration_missing_file_falls_back_to_default(tmp_path):
    config = load_configuration(str(tmp_path / "nope.json"))
    assert config == DEFAULT_EXTENSION_MAP


def test_organize_moves_files_by_type(tmp_path):
    (tmp_path / "photo.jpg").write_text("fake image")
    (tmp_path / "notes.txt").write_text("fake doc")
    (tmp_path / "unknown.xyz").write_text("no mapping")

    moves = organize(str(tmp_path), DEFAULT_EXTENSION_MAP, dry_run=False)

    assert (tmp_path / "Images" / "photo.jpg").exists()
    assert (tmp_path / "Documents" / "notes.txt").exists()
    assert (tmp_path / "unknown.xyz").exists()  # unmapped extension stays put
    assert len(moves) == 2


def test_organize_dry_run_does_not_move_files(tmp_path):
    (tmp_path / "photo.png").write_text("fake image")

    moves = organize(str(tmp_path), DEFAULT_EXTENSION_MAP, dry_run=True)

    assert (tmp_path / "photo.png").exists()
    assert not (tmp_path / "Images").exists()
    assert moves == []


def test_organize_never_overwrites(tmp_path):
    (tmp_path / "Images").mkdir()
    (tmp_path / "Images" / "p.jpg").write_text("old")
    (tmp_path / "p.jpg").write_text("new")
    main(["organize", str(tmp_path)])
    assert files(tmp_path) == {"Images/p.jpg": "old", "p.jpg": "new"}


def test_organize_undo_reverts_only_last_run(tmp_path):
    (tmp_path / "a.txt").write_text("1")
    main(["organize", str(tmp_path)])
    (tmp_path / "it's.txt").write_text("2")
    main(["organize", str(tmp_path)])
    main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"Documents/a.txt": "1", "it's.txt": "2"}
    main(["organize", str(tmp_path), "--undo"])  # one run further back
    assert files(tmp_path) == {"a.txt": "1", "it's.txt": "2"}
    assert not (tmp_path / "Documents").exists()
    main(["organize", str(tmp_path), "--undo"])  # nothing left to undo
    assert files(tmp_path) == {"a.txt": "1", "it's.txt": "2"}


def test_organize_undo_never_overwrites_and_can_be_retried(tmp_path):
    (tmp_path / "a.txt").write_text("original")
    main(["organize", str(tmp_path)])
    (tmp_path / "a.txt").write_text("newer")
    with pytest.raises(SystemExit, match="could not be restored"):
        main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"Documents/a.txt": "original", "a.txt": "newer"}
    (tmp_path / "a.txt").unlink()
    main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"a.txt": "original"}


def test_organize_continues_when_folder_name_is_a_file(tmp_path):
    (tmp_path / "Documents").write_text("a file")
    (tmp_path / "a.txt").write_text("1")
    (tmp_path / "p.jpg").write_text("2")
    main(["organize", str(tmp_path)])
    assert files(tmp_path) == {"Documents": "a file", "a.txt": "1", "Images/p.jpg": "2"}


@pytest.mark.parametrize("content", [None, "not json", '{"Docs": ".txt"}'])
def test_organize_stops_on_bad_config(tmp_path, content):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "a.txt").write_text("1")
    config = tmp_path / "config.json"
    if content is not None:
        config.write_text(content)
    with pytest.raises(SystemExit):
        main(["organize", str(folder), "--config", str(config)])
    assert files(folder) == {"a.txt": "1"}


def test_organize_reads_arabic_config(tmp_path):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "a.txt").write_text("1")
    config = tmp_path / "config.json"
    config.write_text('{"مستندات": [".TXT"]}', encoding="utf-8")
    main(["organize", str(folder), "--config", str(config)])
    assert files(folder) == {"مستندات/a.txt": "1"}


@pytest.mark.parametrize("answer, moved", [(None, False), ("n", False), ("y", True)])
def test_organize_asks_before_moving_sensitive_files(tmp_path, monkeypatch, answer, moved):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "s.pem").write_text("k")
    config = tmp_path / "config.json"
    config.write_text('{"Keys": [".pem"]}')
    monkeypatch.setattr("builtins.input", lambda _prompt: answer)
    main(["organize", str(folder), "--config", str(config)] + (["--interactive"] if answer else []))
    assert (folder / "Keys" / "s.pem").exists() is moved


def test_undo_steps_and_history(tmp_path, capsys):
    for name in ("a.txt", "b.jpg", "c.mp3"):
        (tmp_path / name).write_text(name)
        main(["organize", str(tmp_path)])
    main(["organize", str(tmp_path), "--history"])
    assert capsys.readouterr().out.count("1 file(s)\n") == 3
    main(["organize", str(tmp_path), "--undo", "--steps", "2"])
    assert set(files(tmp_path)) == {"Documents/a.txt", "b.jpg", "c.mp3"}


def test_undo_works_after_the_folder_moved(tmp_path):
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / "a.txt").write_text("1")
    main(["organize", str(tmp_path / "old")])
    (tmp_path / "old").rename(tmp_path / "new")
    main(["organize", str(tmp_path / "new"), "--undo"])
    assert files(tmp_path) == {"new/a.txt": "1"}


def test_undo_after_a_crash_midway(tmp_path, monkeypatch):
    """A power cut skips all cleanup, so the history must already be on disk."""
    from autotoolkit import history
    from autotoolkit.commands import file_organizer

    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_text(name)
    real_save, real_move, saves = history.save_runs, file_organizer.shutil.move, []

    def save_once(path, runs):
        if not saves:
            real_save(path, runs)
        saves.append(path)

    def move_then_die(src, dst):
        real_move(src, dst)
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(history, "save_runs", save_once)
        patch.setattr(file_organizer.shutil, "move", move_then_die)
        with pytest.raises(SystemExit):
            main(["organize", str(tmp_path)])
    assert set(files(tmp_path)) == {"Documents/a.txt", "b.txt"}
    main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"a.txt": "a.txt", "b.txt": "b.txt"}


def test_undo_skips_files_deleted_since(tmp_path):
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_text(name)
    main(["organize", str(tmp_path)])
    (tmp_path / "Documents" / "a.txt").unlink()
    main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"b.txt": "b.txt"}


@pytest.mark.parametrize(
    "content",
    [
        "{broken",
        "[]",
        '{"runs": [{"directory": "x", "time": "", "changes": [["../../stolen", "Documents/a.txt"]]}]}',
    ],
)
def test_damaged_or_hostile_history_stops_before_moving(tmp_path, content):
    (tmp_path / "a.txt").write_text("1")
    (tmp_path / ".autotoolkit_organize.json").write_text(content)
    for extra in ([], ["--undo"]):
        with pytest.raises(SystemExit, match="damaged"):
            main(["organize", str(tmp_path)] + extra)
    assert files(tmp_path) == {"a.txt": "1"}


def make_old(path, days):
    then = time.time() - days * 86400
    os.utime(path, (then, then))


def test_older_than_only_moves_old_files(tmp_path):
    for name in ("new.txt", "old.txt"):
        (tmp_path / name).write_text("1")
    make_old(tmp_path / "old.txt", 10)
    main(["organize", str(tmp_path), "--older-than", "7"])
    assert set(files(tmp_path)) == {"new.txt", "Documents/old.txt"}


def test_rules_by_name_and_age(tmp_path):
    folder = tmp_path / "d"
    folder.mkdir()
    for name in ("Screenshot 1.png", "Screenshot 2.png", "cat.png", "Invoice.pdf", "other.pdf"):
        (folder / name).write_text("1")
    make_old(folder / "Screenshot 1.png", 10)
    config = tmp_path / "rules.json"
    config.write_text(
        json.dumps(
            {
                "Archive/Screenshots": {"extensions": ["png"], "name_contains": ["screenshot"], "older_than_days": 7},
                "Finance": {"name_contains": ["invoice"]},
                "Images": [".png"],
            }
        )
    )
    main(["organize", str(folder), "--config", str(config)])
    assert set(files(folder)) == {
        "Archive/Screenshots/Screenshot 1.png",
        "Images/Screenshot 2.png",
        "Images/cat.png",
        "Finance/Invoice.pdf",
        "other.pdf",
    }
    main(["organize", str(folder), "--undo"])
    assert not [path for path in folder.iterdir() if path.is_dir()]


@pytest.mark.parametrize(
    "config",
    [
        {"../outside": [".txt"]},
        {"/etc": [".txt"]},
        {"C:\\Windows": [".txt"]},
        {"Everything": {}},
        {"Old": {"older_than_days": "7"}},
        {"Typo": {"extension": [".txt"]}},
    ],
)
def test_unsafe_or_mistyped_rules_are_rejected(tmp_path, config):
    from autotoolkit.rules import parse_config

    with pytest.raises(ValueError):
        parse_config(config)


def test_system_files_and_unfinished_downloads_stay(tmp_path):
    from autotoolkit.commands.file_organizer import plan_moves

    for name in ("desktop.ini", "film.mp4.crdownload", "~$report.docx", "report.docx"):
        (tmp_path / name).write_text("1")
    rules = {"All": {"older_than_days": 0}}
    make_old(tmp_path / "report.docx", 1)
    assert [move.filename for move in plan_moves(str(tmp_path), rules)] == ["report.docx"]


def test_refuses_home_and_system_folders(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    system = os.environ["SystemRoot"] if os.name == "nt" else "/usr/bin"
    for folder in (str(tmp_path), os.path.abspath(os.sep), system):
        for command in ("organize", "rename"):
            with pytest.raises(SystemExit, match="Refusing"):
                main([command, folder])


def test_every_type_has_one_folder_and_a_clean_name():
    every = [extension for extensions in DEFAULT_EXTENSION_MAP.values() for extension in extensions]
    assert len(every) == len(set(every))
    assert all(re.fullmatch(r"\.[a-z0-9]+", extension) for extension in every)
    assert not set(every) & set(SENSITIVE_EXTENSIONS)
    # Moving these breaks shortcuts, programs or Outlook.
    assert not set(every) & {".lnk", ".url", ".dll", ".sys", ".ini", ".pst", ".ost"}


def test_readme_lists_the_real_file_types():
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    for folder, extensions in DEFAULT_EXTENSION_MAP.items():
        assert f"| {folder} | {', '.join(e[1:] for e in extensions)} |" in readme


@pytest.mark.parametrize(
    "name, folder",
    [
        ("script.py", "Code"),
        ("notebook.IPYNB", "Code"),
        ("budget.xlsx", "Spreadsheets"),
        ("pitch.pptx", "Presentations"),
        ("logo.psd", "Design"),
        ("part.step", "3D and CAD"),
        ("IMG_1.HEIC", "Images"),
        ("backup.tar.gz", "Archives"),
    ],
)
def test_common_files_from_different_jobs(tmp_path, name, folder):
    (tmp_path / name).write_text("1")
    main(["organize", str(tmp_path)])
    assert files(tmp_path) == {f"{folder}/{name}": "1"}


def test_coding_projects_are_refused_but_can_still_be_undone(tmp_path):
    (tmp_path / "app.py").write_text("1")
    main(["organize", str(tmp_path)])
    (tmp_path / ".git").mkdir()
    main(["organize", str(tmp_path), "--undo"])
    with pytest.raises(SystemExit, match="coding project"):
        main(["organize", str(tmp_path)])
    assert files(tmp_path) == {"app.py": "1"}
