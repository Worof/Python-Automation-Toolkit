import json
import os

import pytest

from autotoolkit.cli import main
from autotoolkit.commands.bulk_renamer import apply_renames, plan_renames, undo_renames

from .helpers import files


def test_plan_renames_with_pattern(tmp_path):
    (tmp_path / "IMG_001.jpg").write_text("x")
    (tmp_path / "IMG_002.jpg").write_text("x")

    plan = plan_renames(str(tmp_path), pattern="IMG_", replacement="vacation_")

    assert ("IMG_001.jpg", "vacation_001.jpg") in plan
    assert ("IMG_002.jpg", "vacation_002.jpg") in plan


def test_plan_renames_with_sequence(tmp_path):
    (tmp_path / "a.jpg").write_text("x")
    (tmp_path / "b.jpg").write_text("x")

    plan = plan_renames(str(tmp_path), sequence_start=1, sequence_digits=2)

    names = [new for _old, new in plan]
    assert names == ["a_01.jpg", "b_02.jpg"]


def test_apply_and_undo_renames(tmp_path):
    (tmp_path / "old.txt").write_text("content")
    log_file = tmp_path / "log.json"

    plan = plan_renames(str(tmp_path), pattern="old", replacement="new")
    apply_renames(str(tmp_path), plan, dry_run=False, log_file=str(log_file))

    assert (tmp_path / "new.txt").exists()
    assert not (tmp_path / "old.txt").exists()

    undo_renames(str(log_file))

    assert (tmp_path / "old.txt").exists()
    assert not (tmp_path / "new.txt").exists()


def test_apply_renames_skips_existing_target(tmp_path):
    (tmp_path / "old.txt").write_text("content")
    (tmp_path / "new.txt").write_text("existing")

    plan = [("old.txt", "new.txt")]
    performed = apply_renames(str(tmp_path), plan, dry_run=False)

    assert performed == []
    assert (tmp_path / "old.txt").exists()


def test_rename_into_names_being_freed(tmp_path):
    (tmp_path / "a1.txt").write_text("1")
    (tmp_path / "a11.txt").write_text("11")
    main(["rename", str(tmp_path), "--pattern", "^a1", "--replace", "a11"])
    assert files(tmp_path) == {"a11.txt": "1", "a111.txt": "11"}
    main(["rename", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"a1.txt": "1", "a11.txt": "11"}


def test_rename_handles_cycles(tmp_path):
    for name in "abcde":
        (tmp_path / name).write_text(name)
    apply_renames(str(tmp_path), [("a", "b"), ("b", "a"), ("c", "d"), ("d", "e"), ("e", "c")])
    assert files(tmp_path) == {"b": "a", "a": "b", "d": "c", "e": "d", "c": "e"}


def test_rename_failure_midway_keeps_every_file(tmp_path, monkeypatch):
    for name in "abc":
        (tmp_path / name).write_text(name)
    real_rename = os.rename

    def flaky(src, dst):
        if os.path.basename(src) == "b" and os.path.basename(dst) == "c":
            raise PermissionError("locked")
        real_rename(src, dst)

    monkeypatch.setattr(os, "rename", flaky)
    apply_renames(str(tmp_path), [("a", "b"), ("b", "c"), ("c", "a")])
    assert sorted(files(tmp_path).values()) == ["a", "b", "c"]
    assert not list(tmp_path.glob(".autotoolkit_tmp*"))


def test_rename_collision_keeps_both(tmp_path, capsys):
    (tmp_path / "x1.txt").write_text("1")
    (tmp_path / "x2.txt").write_text("2")
    main(["rename", str(tmp_path), "--pattern", r"\d", "--dry-run"])
    assert "Skipping 'x2.txt'" in capsys.readouterr().err
    main(["rename", str(tmp_path), "--pattern", r"\d"])
    assert files(tmp_path) == {"x.txt": "1", "x2.txt": "2"}


def test_rename_leaves_its_log_alone(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.txt").write_text("1")
    main(["rename", ".", "--prefix", "x_", "--log-file", "log.json"])
    main(["rename", ".", "--prefix", "y_", "--log-file", "log.json"])
    main(["rename", "--undo", "--log-file", "log.json"])
    assert (tmp_path / "x_a.txt").exists()
    main(["rename", "--undo", "--log-file", "log.json"])
    assert files(tmp_path) == {"a.txt": "1"}


def test_rename_invalid_name_does_not_lose_undo(tmp_path):
    (tmp_path / "a.txt").write_text("1")
    (tmp_path / "b.txt").write_text("2")
    main(["rename", str(tmp_path), "--pattern", "b", "--replace", "no/b", "--prefix", "z"])
    assert files(tmp_path) == {"za.txt": "1", "b.txt": "2"}
    main(["rename", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"a.txt": "1", "b.txt": "2"}


def test_rename_undo_never_overwrites(tmp_path):
    (tmp_path / "a.txt").write_text("original")
    main(["rename", str(tmp_path), "--prefix", "x"])
    (tmp_path / "a.txt").write_text("newer")
    with pytest.raises(SystemExit, match="could not be renamed back"):
        main(["rename", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"xa.txt": "original", "a.txt": "newer"}


def test_rename_case_only(tmp_path):
    (tmp_path / "IMG.jpg").write_text("1")
    main(["rename", str(tmp_path), "--pattern", "IMG", "--replace", "img"])
    assert os.listdir(tmp_path).count("img.jpg") == 1


def test_rename_bad_regex_is_a_clean_error(tmp_path):
    (tmp_path / "a.txt").write_text("1")
    with pytest.raises(SystemExit, match="Invalid --pattern"):
        main(["rename", str(tmp_path), "--pattern", "("])


def test_rename_undo_reads_logs_from_1_0_0(tmp_path):
    (tmp_path / "new.txt").write_text("1")
    log = tmp_path / "rename_log.json"
    log.write_text(json.dumps({"directory": str(tmp_path), "renames": [["old.txt", "new.txt"]]}))
    main(["rename", str(tmp_path), "--undo", "--log-file", str(log)])
    assert files(tmp_path) == {"old.txt": "1"}
