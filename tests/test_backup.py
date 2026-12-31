import os
import time

import pytest

from autotoolkit.cli import main

from .helpers import files


@pytest.fixture
def folders(tmp_path):
    (tmp_path / "Work" / "sub").mkdir(parents=True)
    (tmp_path / "usb").mkdir()
    (tmp_path / "Work" / "a.txt").write_text("one")
    (tmp_path / "Work" / "sub" / "b.txt").write_text("two")
    return tmp_path / "Work", tmp_path / "usb"


def run(folders, *extra):
    main(["backup", str(folders[0]), str(folders[1]), *extra])


def test_copies_everything_then_only_changes(folders, capsys):
    run(folders)
    assert files(folders[1]) == {"Work/a.txt": "one", "Work/sub/b.txt": "two"}
    run(folders)
    assert "0 new, 0 changed, 2 already" in capsys.readouterr().out


def test_changed_and_deleted_files_keep_their_old_backup(folders):
    run(folders)
    (folders[0] / "a.txt").write_text("damaged")
    later = time.time() + 60
    os.utime(folders[0] / "a.txt", (later, later))
    (folders[0] / "sub" / "b.txt").unlink()
    run(folders)
    saved = files(folders[1])
    assert saved["Work/a.txt"] == "damaged" and saved["Work/sub/b.txt"] == "two"
    assert [text for name, text in saved.items() if "Previous versions" in name] == ["one"]


def test_daylight_saving_on_usb_drives_is_not_a_change(folders, capsys):
    run(folders)
    copy = folders[1] / "Work" / "a.txt"
    shifted = copy.stat().st_mtime + 3601
    os.utime(copy, (shifted, shifted))
    run(folders)
    assert "0 changed" in capsys.readouterr().out.splitlines()[-2]


def test_failed_copy_keeps_the_good_backup(folders, monkeypatch):
    from autotoolkit.commands import backup

    run(folders)
    (folders[0] / "a.txt").write_text("newer text")

    def fail(*_args):
        raise OSError("drive unplugged")

    monkeypatch.setattr(backup.shutil, "copy2", fail)
    run(folders)
    assert files(folders[1])["Work/a.txt"] == "one"


def test_dry_run_and_nested_folders(folders):
    run(folders, "--dry-run")
    assert files(folders[1]) == {}
    for source, destination in ((folders[0], folders[0]), (folders[0], folders[0] / "sub")):
        with pytest.raises(SystemExit, match="outside"):
            main(["backup", str(source), str(destination)])


def test_not_enough_space(folders, monkeypatch):
    from autotoolkit.commands import backup

    monkeypatch.setattr(backup.shutil, "disk_usage", lambda _path: type("Usage", (), {"free": 1}))
    with pytest.raises(SystemExit, match="not enough space"):
        run(folders)
