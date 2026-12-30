import os

from autotoolkit.cli import main
from autotoolkit.commands.duplicate_finder import find_duplicates, remove_duplicates

from .helpers import files, symlink


def test_find_duplicates_groups_identical_content(tmp_path):
    (tmp_path / "a.txt").write_text("same content")
    (tmp_path / "b.txt").write_text("same content")
    (tmp_path / "c.txt").write_text("different content")

    duplicates = find_duplicates(str(tmp_path))

    assert len(duplicates) == 1
    group = list(duplicates.values())[0]
    assert set(os_basenames(group)) == {"a.txt", "b.txt"}


def test_find_duplicates_ignores_same_size_different_content(tmp_path):
    (tmp_path / "a.txt").write_text("abc")
    (tmp_path / "b.txt").write_text("xyz")

    duplicates = find_duplicates(str(tmp_path))

    assert duplicates == {}


def test_remove_duplicates_dry_run_keeps_all_files(tmp_path):
    (tmp_path / "a.txt").write_text("same")
    (tmp_path / "b.txt").write_text("same")
    duplicates = find_duplicates(str(tmp_path))

    removed = remove_duplicates(duplicates, dry_run=True)

    assert (tmp_path / "a.txt").exists()
    assert (tmp_path / "b.txt").exists()
    assert len(removed) == 1


def test_remove_duplicates_keeps_one_copy(tmp_path):
    (tmp_path / "a.txt").write_text("same")
    (tmp_path / "b.txt").write_text("same")
    duplicates = find_duplicates(str(tmp_path))

    remove_duplicates(duplicates, dry_run=False, keep="first")

    remaining = list(tmp_path.iterdir())
    assert len(remaining) == 1


def os_basenames(paths):
    import os

    return [os.path.basename(p) for p in paths]


def test_duplicates_never_deletes_a_symlinks_target(tmp_path):
    (tmp_path / "z.txt").write_text("data")
    symlink(tmp_path / "a.txt", "z.txt")
    main(["duplicates", str(tmp_path), "--delete"])
    assert (tmp_path / "z.txt").read_text() == "data"


def test_duplicates_ignores_empty_files_and_hard_links(tmp_path):
    (tmp_path / "e1").touch()
    (tmp_path / "e2").touch()
    (tmp_path / "h1").write_text("data")
    os.link(tmp_path / "h1", tmp_path / "h2")
    main(["duplicates", str(tmp_path), "--delete"])
    assert len(files(tmp_path)) == 4


def test_duplicates_rechecks_before_deleting(tmp_path):
    for name in "ab":
        (tmp_path / name).write_text("same")
    found = find_duplicates(str(tmp_path))
    (tmp_path / "b").write_text("edited after the scan")
    assert remove_duplicates(found, dry_run=False) == []
    assert len(files(tmp_path)) == 2


def test_duplicates_leaves_git_folders_alone(tmp_path):
    (tmp_path / ".git").mkdir()
    for path in (tmp_path / ".git" / "a", tmp_path / ".git" / "b"):
        path.write_text("same")
    assert find_duplicates(str(tmp_path)) == {}
