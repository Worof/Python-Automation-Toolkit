
import pytest

from autotoolkit.cli import main
from autotoolkit.commands.file_organizer import (
    is_sensitive_file,
    load_configuration,
    organize,
)
from autotoolkit.default_config import DEFAULT_EXTENSION_MAP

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
    main(["organize", str(tmp_path), "--undo"])  # nothing left to undo
    assert files(tmp_path) == {"Documents/a.txt": "1", "it's.txt": "2"}


def test_organize_undo_never_overwrites_and_can_be_retried(tmp_path):
    (tmp_path / "a.txt").write_text("original")
    main(["organize", str(tmp_path)])
    (tmp_path / "a.txt").write_text("newer")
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
